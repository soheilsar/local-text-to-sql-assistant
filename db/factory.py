"""Picks the backend from DB_BACKEND. A new backend is a new db/<name>.py with create_adapter()."""
import importlib
from settings import settings


def create_adapter(name=None):
    name = (name or settings.db_backend).strip().lower()
    try:
        module = importlib.import_module(f"db.{name}")
    except ModuleNotFoundError as e:
        if e.name != f"db.{name}":
            raise               # a missing driver, not an unknown backend
        raise ValueError(f"unknown DB_BACKEND: {name!r}") from e
    return module.create_adapter()