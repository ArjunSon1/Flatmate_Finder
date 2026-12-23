from collections.abc import Iterator
from enum import StrEnum
from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, Enum, MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session

from app.core.settings import get_settings


class Base(DeclarativeBase):
    # Fixed constraint names, so migrations can change them later.
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(column_0_label)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


def text_enum(enum_type: type[StrEnum]) -> Enum:
    """Stores the enum's value as text. Adding a value later then needs no database type change."""
    return Enum(
        enum_type,
        native_enum=False,
        length=30,
        values_callable=lambda members: [member.value for member in members],
    )


@lru_cache
def get_engine() -> Engine:
    # pre_ping: the free database sleeps, which drops pooled connections.
    return create_engine(
        get_settings().database_url, pool_pre_ping=True, pool_size=5, max_overflow=0
    )


def get_session() -> Iterator[Session]:
    with Session(get_engine(), expire_on_commit=False) as session:
        yield session


DbSession = Annotated[Session, Depends(get_session)]
