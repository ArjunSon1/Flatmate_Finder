"""What every form with a photo does with it."""

import logging
from collections.abc import Iterable
from typing import Annotated

from fastapi import BackgroundTasks, Depends

from app.core.forms import FormError
from app.core.images import InvalidImage, clean_image
from app.integrations.image_store import ImageStore, ImageStoreDep, ImageStoreError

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


class PhotoCleanup:
    """Deletes files after the page is sent, because one call per photo adds up to seconds."""

    def __init__(self, store: ImageStoreDep, tasks: BackgroundTasks) -> None:
        self._store = store
        self._tasks = tasks

    def delete_later(self, keys: Iterable[str]) -> None:
        for key in keys:
            self._tasks.add_task(delete_photo_quietly, self._store, key)


PhotoCleanupDep = Annotated[PhotoCleanup, Depends()]
