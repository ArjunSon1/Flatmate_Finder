from fastapi import Request, Response

from app.core.settings import get_settings


def read_cookie(request: Request, name: str) -> str | None:
    return request.cookies.get(_full_name(name))


def set_private_cookie(response: Response, name: str, value: str, max_age: int) -> None:
    response.set_cookie(
        _full_name(name),
        value,
        max_age=max_age,
        path="/",
        secure=get_settings().is_production,
        httponly=True,
        samesite="lax",
    )


def delete_cookie(response: Response, name: str) -> None:
    response.delete_cookie(
        _full_name(name), path="/", secure=get_settings().is_production, httponly=True
    )


def _full_name(name: str) -> str:
    # Browsers accept a __Host- cookie only from this exact site and only over HTTPS.
    return f"__Host-{name}" if get_settings().is_production else name
