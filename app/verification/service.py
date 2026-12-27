import logging
from datetime import timedelta

from sqlalchemy.orm import Session

from app.auth.models import User, VerificationStatus
from app.auth.repository import lock_user
from app.core.forms import FormError, Submission, validate_form
from app.core.images import InvalidImage, clean_image
from app.core.rate_limits import RateLimit, count_attempt
from app.core.settings import IdStoreProvider, get_settings
from app.integrations.id_store import IdStore, IdStoreError
from app.verification.forms import IdUploadForm
from app.verification.models import IdType, IdVerification

logger = logging.getLogger(__name__)

UPLOADS_PER_DAY = RateLimit("id_upload", max_attempts=5, window=timedelta(days=1))
STATUSES_THAT_ALLOW_UPLOAD = (VerificationStatus.UNVERIFIED, VerificationStatus.REJECTED)


class UploadNotAllowed(Exception):
    """An ID is already approved or waiting for a decision."""


def is_upload_open() -> bool:
    return get_settings().id_store is not IdStoreProvider.DISABLED


def list_accepted_id_types() -> list[IdType]:
    return [IdType.PAN, IdType.AADHAAR] if get_settings().is_aadhaar_accepted else [IdType.PAN]


def submit_id(session: Session, store: IdStore, user: User, submission: Submission) -> None:
    form = validate_form(IdUploadForm, submission.fields)
    if form.id_type not in list_accepted_id_types():
        raise FormError({"id_type": "We do not accept this ID type."})
    if submission.image is None:
        raise FormError({"image": "Choose a photo of the sample ID."})
    count_attempt(session, UPLOADS_PER_DAY, str(user.id))
    lock_user(session, user)
    if user.verification_status not in STATUSES_THAT_ALLOW_UPLOAD:
        raise UploadNotAllowed
    file_key = _save_file(store, submission.image)
    session.add(IdVerification(user_id=user.id, id_type=form.id_type, file_key=file_key))
    user.verification_status = VerificationStatus.PENDING
    session.commit()


def _save_file(store: IdStore, image: bytes) -> str:
    try:
        return store.save(clean_image(image))
    except InvalidImage as error:
        raise FormError({"image": str(error)}) from error
    except IdStoreError as error:
        logger.warning("Could not save an ID file: %s", error)
        raise FormError({"image": "ID upload is not working. Try again later."}) from error
