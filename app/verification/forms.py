from typing import Annotated

from pydantic import Field

from app.core.forms import TrimmedForm
from app.verification.models import IdType


class IdUploadForm(TrimmedForm):
    id_type: IdType


class RejectionForm(TrimmedForm):
    reason: Annotated[str, Field(min_length=1, max_length=300)]
