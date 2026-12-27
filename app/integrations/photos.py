"""What every form with a photo does with it."""

import logging

from app.core.forms import FormError
from app.core.images import InvalidImage, clean_image
from app.integrations.image_store import ImageStore, ImageStoreError

logger = logging.getLogger(__name__)


def save_photo(store: ImageStore, image: bytes) -> str:
    """Cleans and stores a photo, and turns problems into a message for the photo field."""
    try:
        return store.save(clean_image(image))
    except InvalidImage as error:
        raise FormError({"image": str(error)}) from error
    except ImageStoreError as error:
        logger.warning("Could not save a photo: %s", error)
        raise FormError({"image": "We could not save the photo. Try again later."}) from error


def delete_photo_quietly(store: ImageStore, key: str) -> None:
    """For photos that nothing shows any more. A leftover file is not the visitor's problem."""
    try:
        store.delete(key)
    except ImageStoreError as error:
        logger.warning("Could not delete photo %s: %s", key, error)
