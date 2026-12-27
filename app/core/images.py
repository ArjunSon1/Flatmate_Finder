"""Turns an uploaded picture into a small JPEG that carries no hidden data."""

from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
ACCEPTED_FORMATS = ("JPEG", "PNG", "WEBP")
MAX_SIDE_PIXELS = 1600
# Free hosting has 512 MB of memory, and an opened picture needs up to 4 bytes per pixel.
MAX_DECODED_PIXELS = 25_000_000
JPEG_QUALITY = 82
TOO_MANY_PIXELS = "This photo has too many pixels. Choose a smaller one."


class InvalidImage(Exception):
    """The message is written for the user."""


def clean_image(content: bytes) -> bytes:
    if len(content) > MAX_UPLOAD_BYTES:
        raise InvalidImage("This photo is larger than 5 MB. Choose a smaller one.")
    try:
        return _encode(_shrink(_open(content)))
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as error:
        raise InvalidImage("Choose a JPEG, PNG or WebP photo.") from error


def _open(content: bytes) -> Image.Image:
    try:
        image = Image.open(BytesIO(content), formats=ACCEPTED_FORMATS)
    except Image.DecompressionBombError as error:
        # Pillow has its own, higher limit and checks it first.
        raise InvalidImage(TOO_MANY_PIXELS) from error
    # JPEG files can be read at a reduced size, which keeps big phone photos cheap.
    image.draft("RGB", (MAX_SIDE_PIXELS, MAX_SIDE_PIXELS))
    if image.width * image.height > MAX_DECODED_PIXELS:
        raise InvalidImage(TOO_MANY_PIXELS)
    return image


def _shrink(image: Image.Image) -> Image.Image:
    # Phones store the rotation as hidden data, so apply it before that data is dropped.
    upright = ImageOps.exif_transpose(image)
    upright.thumbnail((MAX_SIDE_PIXELS, MAX_SIDE_PIXELS))
    return upright


def _encode(image: Image.Image) -> bytes:
    """Copies only the pixels to a new picture, so GPS position and comments stay behind."""
    with_transparency = image.convert("RGBA")
    clean = Image.new("RGB", image.size, "white")
    clean.paste(with_transparency, mask=with_transparency)
    output = BytesIO()
    clean.save(output, "JPEG", quality=JPEG_QUALITY)
    return output.getvalue()
