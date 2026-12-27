"""Keeps ID files in private storage until an admin decides. They never get a public link."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Protocol
from uuid import uuid4

import httpx
from fastapi import Depends

from app.core.paths import LOCAL_IDS_DIR
from app.core.settings import IdStoreProvider, Settings, get_settings

TIMEOUT_SECONDS = 20


class IdStoreError(Exception):
    pass


class IdStore(Protocol):
    """Every method raises IdStoreError on failure."""

    def save(self, image: bytes) -> str:
        """Returns a key for the other methods."""

    def read(self, key: str) -> bytes: ...

    def delete(self, key: str) -> None:
        """Succeeds when the file is already gone."""


class DisabledIdStore:
    def save(self, image: bytes) -> str:
        raise IdStoreError("ID_STORE is disabled")

    def read(self, key: str) -> bytes:
        raise IdStoreError("ID_STORE is disabled")

    def delete(self, key: str) -> None:
        raise IdStoreError("ID_STORE is disabled")


class LocalIdStore:
    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def save(self, image: bytes) -> str:
        key = f"{uuid4().hex}.jpg"
        self._folder.mkdir(parents=True, exist_ok=True)
        (self._folder / key).write_bytes(image)
        return key

    def read(self, key: str) -> bytes:
        try:
            return (self._folder / key).read_bytes()
        except OSError as error:
            raise IdStoreError(f"Could not read the file: {error}") from error

    def delete(self, key: str) -> None:
        (self._folder / key).unlink(missing_ok=True)


class SupabaseIdStore:
    def __init__(self, settings: Settings, http: httpx.Client) -> None:
        key = settings.supabase_secret_key.get_secret_value()
        self._objects_url = f"{settings.supabase_url.rstrip('/')}/storage/v1/object"
        self._bucket = settings.supabase_id_bucket
        self._headers = {"apikey": key, "Authorization": f"Bearer {key}"}
        self._http = http

    def save(self, image: bytes) -> str:
        key = f"{uuid4().hex}.jpg"
        headers = {"Content-Type": "image/jpeg"}
        self._require_success(self._call("POST", f"{self._bucket}/{key}", headers, image))
        return key

    def read(self, key: str) -> bytes:
        response = self._call("GET", f"authenticated/{self._bucket}/{key}")
        return self._require_success(response).content

    def delete(self, key: str) -> None:
        response = self._call("DELETE", f"{self._bucket}/{key}")
        if not _is_missing(response):
            self._require_success(response)

    def _call(
        self,
        method: str,
        path: str,
        headers: dict[str, str] | None = None,
        content: bytes | None = None,
    ) -> httpx.Response:
        try:
            return self._http.request(
                method,
                f"{self._objects_url}/{path}",
                headers={**self._headers, **(headers or {})},
                content=content,
            )
        except httpx.HTTPError as error:
            raise IdStoreError(f"Supabase did not answer: {error}") from error

    def _require_success(self, response: httpx.Response) -> httpx.Response:
        if not response.is_success:
            raise IdStoreError(f"Supabase refused with status {response.status_code}")
        return response


def _is_missing(response: httpx.Response) -> bool:
    # Supabase reports a missing file as 400, with the real status inside the answer.
    return response.status_code == httpx.codes.NOT_FOUND or (
        response.status_code == httpx.codes.BAD_REQUEST and "not_found" in response.text
    )


def create_id_store(settings: Settings, http: httpx.Client) -> IdStore:
    match settings.id_store:
        case IdStoreProvider.SUPABASE:
            return SupabaseIdStore(settings, http)
        case IdStoreProvider.LOCAL:
            return LocalIdStore(LOCAL_IDS_DIR)
        case IdStoreProvider.DISABLED:
            return DisabledIdStore()


@lru_cache
def get_id_store() -> IdStore:
    return create_id_store(get_settings(), httpx.Client(timeout=TIMEOUT_SECONDS))


IdStoreDep = Annotated[IdStore, Depends(get_id_store)]
