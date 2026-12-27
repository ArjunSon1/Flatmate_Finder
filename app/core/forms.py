from collections.abc import Mapping
from typing import Annotated

from fastapi import Depends, Request
from pydantic import BaseModel, ValidationError


class FormError(Exception):
    """A form cannot be accepted. Maps each field name to a message for the user."""

    def __init__(self, messages: Mapping[str, str]) -> None:
        super().__init__(f"Invalid fields: {', '.join(messages)}")
        self.messages = dict(messages)


async def read_text_fields(request: Request) -> dict[str, str]:
    form = await request.form()
    return {name: value for name, value in form.items() if isinstance(value, str)}


TextFields = Annotated[dict[str, str], Depends(read_text_fields)]


def validate_form[Form: BaseModel](form_type: type[Form], fields: Mapping[str, str]) -> Form:
    submitted = {name: fields.get(name, "") for name in form_type.model_fields}
    try:
        return form_type.model_validate(submitted)
    except ValidationError as error:
        raise FormError(_messages_by_field(error)) from error


def _messages_by_field(error: ValidationError) -> dict[str, str]:
    # Pydantic puts "Value error, " before messages that our own validators raise.
    return {
        str(detail["loc"][0]): detail["msg"].removeprefix("Value error, ")
        for detail in error.errors()
    }
