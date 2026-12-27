from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

# OWASP's 19 MB setting. The library's 64 MB default could exhaust free hosting's 512 MB.
_hasher = PasswordHasher(memory_cost=19_456, time_cost=2, parallelism=1)
_HASH_OF_NO_PASSWORD = _hasher.hash("placeholder that no account uses")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def is_correct_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def spend_time_of_a_password_check(password: str) -> None:
    """Without this, a fast answer would reveal that an email has no account."""
    is_correct_password(_HASH_OF_NO_PASSWORD, password)
