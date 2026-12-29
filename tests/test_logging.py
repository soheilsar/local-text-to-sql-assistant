import json
from types import SimpleNamespace

import pytest

import assistant_log
import sql_assistant as s
from db.base import Blocked, QueryError

QUESTION = "how much did Zahra sell?"


@pytest.fixture
def log_file(tmp_path):
    path = tmp_path / "test.log"
    assistant_log.setup(SimpleNamespace(log_level="INFO", log_file=str(path)))
    yield path
    assistant_log.setup(SimpleNamespace(log_level="OFF", log_file="stderr"))


def ask(monkeypatch, sql, run=lambda sql: (["secret_column"], [("secret_value",)])):
    reply = json.dumps({"answerable": True, "sql": sql})
    response = SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"message": {"content": reply}})
    monkeypatch.setattr(s.requests, "post", lambda *args, **kwargs: response)
    monkeypatch.setattr(s, "run_query", run)
    return s.generate_and_run(QUESTION)


def events(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_a_successful_question_is_traced_without_private_data(monkeypatch, log_file):
    sql = "SELECT amount FROM employee_sales WHERE employee_name = 'Zahra' -- " + QUESTION
    result = ask(monkeypatch, sql)
    assert result == (sql, (["secret_column"], [("secret_value",)]), None)   # behavior unchanged
    logged = events(log_file)
    assert [e["event"] for e in logged] == ["model_call", "sql_generated", "query_result"]
    assert logged[2]["rows"] == 1
    assert logged[0]["request_id"] and len({e["request_id"] for e in logged}) == 1
    text = log_file.read_text(encoding="utf-8")
    assert not any(private in text for private in ("Zahra", "secret_value", "secret_column", "how much"))


def raising(error):
    def run(sql):
        raise error
    return run


@pytest.mark.parametrize("sql, run, event, layer", [
    ("DELETE FROM sales", None, "safety_rejected", "keyword_filter"),
    ("SELECT 1", raising(Blocked("no")), "safety_rejected", "database"),
    ("SELECT 1", raising(QueryError("bad value 'Zahra'")), "execution_error", None),
])
def test_failures_are_logged(monkeypatch, log_file, sql, run, event, layer):
    ask(monkeypatch, sql, run)
    last = events(log_file)[-1]
    assert (last["event"], last.get("layer")) == (event, layer)
    assert "Zahra" not in log_file.read_text(encoding="utf-8")


@pytest.mark.parametrize("text, expected", [
    ("WHERE a = 'O''Brien' AND b = 1", "WHERE a = ? AND b = 1"),
    ('WHERE a = "Ali"', "WHERE a = ?"),
    ("WHERE a = $$Ali$$", "WHERE a = ?"),
    ("WHERE a = 'unclosed name", "WHERE a = ?"),
    ("SELECT 1 /* about Ali */", "SELECT 1"),
])
def test_redact(text, expected):
    assert assistant_log.redact(text) == expected