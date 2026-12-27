from io import BytesIO

import pytest
from PIL import Image

from app.core.images import InvalidImage, clean_image
from tests.helpers import make_photo

GPS_TAG = 0x8825
ORIENTATION_TAG = 0x0112


def _open(content: bytes) -> Image.Image:
    return Image.open(BytesIO(content))


def test_gps_position_and_comments_are_removed() -> None:
    exif = Image.Exif()
    exif[GPS_TAG] = {1: "N", 2: (26.0, 54.0, 0.0)}
    original = make_photo(exif=exif, comment=b"flat 12")
    assert _open(original).getexif().get_ifd(GPS_TAG)

    cleaned = clean_image(original)

    assert not _open(cleaned).getexif()
    assert b"flat 12" not in cleaned


def test_rotated_phone_photo_is_turned_upright() -> None:
    exif = Image.Exif()
    exif[ORIENTATION_TAG] = 6
    assert _open(clean_image(make_photo((40, 30), exif=exif))).size == (30, 40)


def test_big_photo_is_shrunk() -> None:
    assert _open(clean_image(make_photo((4000, 2000)))).size == (1600, 800)


@pytest.mark.parametrize("file_format", ["PNG", "WEBP"])
def test_other_formats_become_jpeg(file_format: str) -> None:
    assert _open(clean_image(make_photo(format=file_format))).format == "JPEG"


@pytest.mark.parametrize(
    "content", [b"", b"<script>", make_photo(format="GIF"), make_photo()[:200]]
)
def test_anything_but_a_photo_is_rejected(content: bytes) -> None:
    with pytest.raises(InvalidImage, match="Choose a JPEG"):
        clean_image(content)


def test_file_above_five_megabytes_is_rejected() -> None:
    with pytest.raises(InvalidImage, match="larger than 5 MB"):
        clean_image(b"x" * (5 * 1024 * 1024 + 1))


# Pillow itself refuses the second size, before our own check runs.
@pytest.mark.parametrize("size", [(6000, 5000), (20_000, 10_000)])
def test_small_file_with_huge_dimensions_is_rejected(size: tuple[int, int]) -> None:
    content = BytesIO()
    Image.new("1", size).save(content, "PNG")
    with pytest.raises(InvalidImage, match="too many pixels"):
        clean_image(content.getvalue())
