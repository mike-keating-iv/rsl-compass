"""Declarative base shared by every model, plus helpers for the fixed value lists."""

from enum import StrEnum

from sqlalchemy import Enum, MetaData
from sqlalchemy.orm import DeclarativeBase

# Every constraint gets a predictable name. Without this, Postgres invents names
# like "rsl_limit_check1", and later Alembic migrations can't refer to them.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def text_enum(enum_cls: type[StrEnum], name: str) -> Enum:
    """Store a StrEnum as plain text plus a CHECK constraint, not a Postgres ENUM type.

    Decided 2026-12-05 (docs/decisions.md): adding a value later is a one-line
    change to the CHECK, while a native ENUM needs a hand-written ALTER TYPE.
    `values_callable` stores the lower-case value ("afirm"), not the member name ("AFIRM").
    """
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda e: [member.value for member in e],
    )
