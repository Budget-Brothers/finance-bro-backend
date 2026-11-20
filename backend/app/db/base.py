import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


def new_id():
    return str(uuid.uuid4())


def utc_now():
    return datetime.now(UTC)


def as_utc(dt):
    # sqlite gives datetimes back without a timezone even though we saved them as UTC
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
