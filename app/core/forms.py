from collections.abc import Mapping
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import Depends, Request
from pydantic import BaseModel, ConfigDict, ValidationError
from starlette.datastructures import UploadFile

IMAGE_FIELD = "image"

# Pydantic's own messages are written for developers.
MESSAGES_BY_ERROR_TYPE = {
    "enum": "Choose an option.",
    "int_parsing": "Enter a whole number.",
    "date_parsing": "Enter a date.",
    "date_from_datetime_parsing": "Enter a date.",
    "greater_than_equal": "Enter {ge} or more.",
    "less_than_equal": "Enter {le} or less.",
    "string_too_short": "Fill in this field.",
    "string_too_long": "Use at most {max_length} characters.",
    "too_short": "Choose at least one.",
}


class FormError(Exception):
    """A form cannot be accepted. Maps each field name to a message for the user."""

    def __init__(self, messages: Mapping[str, str]) -> None:
        super().__init__(f"Invalid fields: {', '.join(messages)}")
        self.messages = dict(messages)


class TrimmedForm(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


async def read_text_fields(request: Request) -> dict[str, str]:
    form = await request.form()
    return {name: _clean(value) for name, value in form.items() if isinstance(value, str)}


TextFields = Annotated[dict[str, str], Depends(read_text_fields)]


@dataclass(frozen=True)
class Submission:
    """A form that also has checkbox groups or a picture."""

    fields: dict[str, str]
    choices: dict[str, list[str]]
    image: bytes | None

    def fields_with_choices(self, *names: str) -> dict[str, Any]:
        return {**self.fields, **{name: self.choices.get(name, []) for name in names}}


async def read_submission(request: Request, fields: TextFields) -> Submission:
    form = await request.form()
    choices = {
        name: [_clean(value) for value in form.getlist(name) if isinstance(value, str)]
        for name in form
    }
    return Submission(fields, choices, await _read_image(form.get(IMAGE_FIELD)))


SubmittedForm = Annotated[Submission, Depends(read_submission)]


async def _read_image(upload: UploadFile | str | None) -> bytes | None:
    # Browsers send an unused file field as a file without a name.
    if isinstance(upload, UploadFile) and upload.filename:
        return await upload.read()
    return None


def _clean(value: str) -> str:
    # PostgreSQL text cannot hold the first one. Browsers send line ends as two characters but
    # count them as one, so a text at the length limit would look too long.
    return value.replace("\x00", "").replace("\r\n", "\n")


def validate_form[Form: BaseModel](form_type: type[Form], fields: Mapping[str, Any]) -> Form:
    submitted = {name: fields.get(name, "") for name in form_type.model_fields}
    try:
        return form_type.model_validate(submitted)
    except ValidationError as error:
        raise FormError(_messages_by_field(error)) from error


def _messages_by_field(error: ValidationError) -> dict[str, str]:
    messages: dict[str, str] = {}
    for detail in error.errors():
        # Pydantic puts "Value error, " before messages that our own validators raise.
        own_message = detail["msg"].removeprefix("Value error, ")
        template = MESSAGES_BY_ERROR_TYPE.get(detail["type"])
        message = template.format(**detail.get("ctx", {})) if template else own_message
        messages[str(detail["loc"][0])] = message
    return messages
