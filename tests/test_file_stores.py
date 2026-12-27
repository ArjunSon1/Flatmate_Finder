import hashlib
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest

from app.core.settings import get_settings
from app.integrations.id_store import IdStoreError, LocalIdStore, SupabaseIdStore
from app.integrations.image_store import CloudinaryImageStore, ImageStoreError, LocalImageStore


class FakeServer:
    def __init__(self, status_code: int = 200, text: str = "{}") -> None:
        self.requests: list[httpx.Request] = []
        self._answer = (status_code, text)
        self.http = httpx.Client(transport=httpx.MockTransport(self._respond))

    def _respond(self, request: httpx.Request) -> httpx.Response:
        request.read()
        self.requests.append(request)
        return httpx.Response(self._answer[0], text=self._answer[1])


def test_cloudinary_delete_is_signed_as_documented() -> None:
    server = FakeServer()
    CloudinaryImageStore(get_settings(), server.http).delete("abc")
    form = {
        name: values[0] for name, values in parse_qs(server.requests[0].content.decode()).items()
    }
    text = f"invalidate=true&public_id=abc&timestamp={form['timestamp']}test-secret"
    assert form["signature"] == hashlib.sha1(text.encode()).hexdigest()  # noqa: S324
    assert server.requests[0].url.path == "/v1_1/test-cloud/image/destroy"


def test_cloudinary_upload_never_sends_the_secret() -> None:
    server = FakeServer()
    key = CloudinaryImageStore(get_settings(), server.http).save(b"picture")
    assert b"picture" in server.requests[0].content
    assert key.encode() in server.requests[0].content
    assert b"test-secret" not in server.requests[0].content


def test_cloudinary_failure_is_our_own_error() -> None:
    with pytest.raises(ImageStoreError):
        CloudinaryImageStore(get_settings(), FakeServer(500).http).save(b"picture")


def test_supabase_reads_through_the_private_path() -> None:
    server = FakeServer(text="picture")
    assert SupabaseIdStore(get_settings(), server.http).read("a.jpg") == b"picture"
    path = "/storage/v1/object/authenticated/id-files/a.jpg"
    assert server.requests[0].url.path == path
    assert server.requests[0].headers["apikey"] == "test-secret"


def test_supabase_counts_a_missing_file_as_deleted() -> None:
    answer = '{"statusCode":"404","error":"not_found","message":"Object not found"}'
    SupabaseIdStore(get_settings(), FakeServer(400, answer).http).delete("a.jpg")


@pytest.mark.parametrize("status_code", [400, 403, 500])
def test_supabase_failure_is_our_own_error(status_code: int) -> None:
    store = SupabaseIdStore(get_settings(), FakeServer(status_code).http)
    with pytest.raises(IdStoreError):
        store.save(b"picture")
    with pytest.raises(IdStoreError):
        store.delete("a.jpg")


def test_local_stores_keep_and_delete_files(tmp_path: Path) -> None:
    ids, photos = LocalIdStore(tmp_path), LocalImageStore(tmp_path)
    id_key, photo_key = ids.save(b"id"), photos.save(b"photo")
    assert ids.read(id_key) == b"id"
    ids.delete(id_key)
    photos.delete(photo_key)
    assert list(tmp_path.iterdir()) == []
