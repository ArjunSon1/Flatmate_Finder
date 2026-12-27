import re
from typing import Annotated

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, BaseModel, field_validator

INDIAN_MOBILE = re.compile(r"[6-9]\d{9}", re.ASCII)
MAX_NAME_LENGTH = 100
MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128


def normalize_email(value: str) -> str:
    return value.strip().lower()


def clean_full_name(value: str) -> str:
    name = " ".join(value.split())
    if not name:
        raise ValueError("Enter your full name.")
    if len(name) > MAX_NAME_LENGTH:
        raise ValueError(f"Use at most {MAX_NAME_LENGTH} characters.")
    return name


def check_new_password(value: str) -> str:
    if len(value) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Use at least {MIN_PASSWORD_LENGTH} characters.")
    if len(value) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"Use at most {MAX_PASSWORD_LENGTH} characters.")
    return value


def check_existing_password(value: str) -> str:
    if not value or len(value) > MAX_PASSWORD_LENGTH:
        raise ValueError("Enter your password.")
    return value


FullName = Annotated[str, AfterValidator(clean_full_name)]
NewPassword = Annotated[str, AfterValidator(check_new_password)]
ExistingPassword = Annotated[str, AfterValidator(check_existing_password)]


class SignupForm(BaseModel):
    full_name: FullName
    email: str
    phone: str
    password: NewPassword
    invite_code: str

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        email = normalize_email(value)
        try:
            validate_email(email, check_deliverability=False)
        except EmailNotValidError as error:
            raise ValueError("Enter a valid email address.") from error
        return email

    @field_validator("phone")
    @classmethod
    def check_phone(cls, value: str) -> str:
        phone = re.sub(r"[\s-]", "", value).removeprefix("+91")
        if not INDIAN_MOBILE.fullmatch(phone):
            raise ValueError("Enter a 10-digit Indian mobile number.")
        return phone

    @field_validator("invite_code")
    @classmethod
    def trim_invite_code(cls, value: str) -> str:
        return value.strip()


class LoginForm(BaseModel):
    email: str
    password: ExistingPassword

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        email = normalize_email(value)
        if not email or len(email) > 320:
            raise ValueError("Enter your email address.")
        return email


class ChangePasswordForm(BaseModel):
    current_password: ExistingPassword
    new_password: NewPassword
