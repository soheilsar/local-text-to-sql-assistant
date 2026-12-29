import os
import subprocess
import sys

import pytest
from pydantic import ValidationError

from settings import ROOT, Settings

NAMES = ("SQLA_MODEL", "SQLA_OLLAMA_URL", "SQLA_MAX_ROWS", "SQLA_SQLITE_PATH",
         "DB_BACKEND", "PGHOST", "PGPORT", "PGDATABASE")


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in NAMES:
        monkeypatch.delenv(name, raising=False)


def load(env_file=None):
    return Settings(_env_file=env_file)


def test_defaults_match_the_previous_hard_coded_values():
    s = load()
    assert (s.model, s.max_rows, s.db_backend) == ("qwen3:1.7b", 50, "sqlite")
    assert s.ollama_url == "http://localhost:11434/api/chat"
    assert s.sqlite_path == ROOT / "company.db"
    assert (s.pg_host, s.pg_port, s.pg_database) == ("localhost", 5432, "company")


def test_env_file_is_read_and_the_environment_wins(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("SQLA_MODEL=from-file\nDB_BACKEND=postgres\n", encoding="utf-8-sig")
    assert (load(env_file).model, load(env_file).db_backend) == ("from-file", "postgres")
    monkeypatch.setenv("SQLA_MODEL", "from-environment")
    assert load(env_file).model == "from-environment"


def test_relative_database_path_is_resolved_from_the_project_folder(monkeypatch):
    monkeypatch.setenv("SQLA_SQLITE_PATH", "other.db")
    assert load().sqlite_path == ROOT / "other.db"


@pytest.mark.parametrize("name, value", [
    ("SQLA_MAX_ROWS", "0"), ("SQLA_MAX_ROWS", "many"), ("SQLA_OLLAMA_URL", "http://localhost:11434")])
def test_bad_values_fail_at_startup(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError):
        load()


def test_evaluation_ignores_the_row_limit_setting():
    out = subprocess.run(
        [sys.executable, "-c", "import evaluate; print(evaluate.s.MAX_ROWS)"],
        cwd=ROOT, env={**os.environ, "SQLA_MAX_ROWS": "5", "DB_BACKEND": "sqlite"},
        capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "50"