"""Keeps photos that everyone with the link may see. ID files go to id_store instead."""

import hashlib
import time
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Protocol
from uuid import uuid4

import httpx
from fastapi import Depends

from app.core.paths import LOCAL_IMAGES_DIR
from app.core.settings import ImageStoreProvider, Settings, get_settings

TIMEOUT_SECONDS = 20
LOCAL_IMAGES_URL = "/media"


class ImageStoreError(Exception):
    pass


class ImageStore(Protocol):
    def save(self, image: bytes) -> str:
        """Returns a key for the other methods. Raises ImageStoreError on failure."""

    def delete(self, key: str) -> None:
        """Raises ImageStoreError on failure."""

    def url_for(self, key: str) -> str: ...


class DisabledImageStore:
    def save(self, image: bytes) -> str:
        raise ImageStoreError("IMAGE_STORE is not set up")

    def delete(self, key: str) -> None:
        raise ImageStoreError("IMAGE_STORE is not set up")

    def url_for(self, key: str) -> str:
        return ""


class LocalImageStore:
    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def save(self, image: bytes) -> str:
        key = uuid4().hex
        self._folder.mkdir(parents=True, exist_ok=True)
        self._path(key).write_bytes(image)
        return key

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def url_for(self, key: str) -> str:
        return f"{LOCAL_IMAGES_URL}/{key}.jpg"

    def _path(self, key: str) -> Path:
        return self._folder / f"{key}.jpg"


class CloudinaryImageStore:
    def __init__(self, settings: Settings, http: httpx.Client) -> None:
        self._settings = settings
        self._http = http
        self._cloud_name = settings.cloudinary_cloud_name

    def save(self, image: bytes) -> str:
        key = uuid4().hex
        files = {"file": ("photo.jpg", image, "image/jpeg")}
        self._call("upload", {"public_id": key}, files)
        return key

    def delete(self, key: str) -> None:
        # Invalidate also removes the copies that Cloudinary's delivery network keeps.
        self._call("destroy", {"public_id": key, "invalidate": "true"})

    def url_for(self, key: str) -> str:
        return f"https://res.cloudinary.com/{self._cloud_name}/image/upload/{key}.jpg"

    def _call(
        self,
        action: str,
        parameters: dict[str, str],
        files: dict[str, tuple[str, bytes, str]] | None = None,
    ) -> None:
        url = f"https://api.cloudinary.com/v1_1/{self._cloud_name}/image/{action}"
        try:
            self._http.post(url, data=self._sign(parameters), files=files).raise_for_status()
        except httpx.HTTPError as error:
            raise ImageStoreError(f"Cloudinary {action} failed: {error}") from error

    def _sign(self, parameters: dict[str, str]) -> dict[str, str]:
        signed = {**parameters, "timestamp": str(int(time.time()))}
        text = "&".join(f"{name}={signed[name]}" for name in sorted(signed))
        secret = self._settings.cloudinary_api_secret.get_secret_value()
        # Cloudinary's API defines this signature as SHA-1.
        signature = hashlib.sha1(f"{text}{secret}".encode()).hexdigest()  # noqa: S324
        return {**signed, "api_key": self._settings.cloudinary_api_key, "signature": signature}


def create_image_store(settings: Settings, http: httpx.Client) -> ImageStore:
    match settings.image_store:
        case ImageStoreProvider.CLOUDINARY:
            return CloudinaryImageStore(settings, http)
        case ImageStoreProvider.LOCAL:
            return LocalImageStore(LOCAL_IMAGES_DIR)
        case ImageStoreProvider.DISABLED:
            return DisabledImageStore()


@lru_cache
def get_image_store() -> ImageStore:
    return create_image_store(get_settings(), httpx.Client(timeout=TIMEOUT_SECONDS))


def image_url(key: str) -> str:
    return get_image_store().url_for(key)


ImageStoreDep = Annotated[ImageStore, Depends(get_image_store)]
