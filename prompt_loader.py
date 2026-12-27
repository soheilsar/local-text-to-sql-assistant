"""Loads a versioned prompt from prompt_versions/<id>.yaml and fills in the dialect."""
from pathlib import Path

import yaml

FOLDER = Path(__file__).resolve().parent / "prompt_versions"


def prompt_ids():
    return sorted(p.stem for p in FOLDER.glob("*.yaml"))


def load_prompt(prompt_id, dialect):
    """Returns (system_prompt, examples), examples as (question, sql) pairs."""
    data = yaml.safe_load((FOLDER / f"{prompt_id}.yaml").read_text(encoding="utf-8"))
    if data["id"] != prompt_id:
        raise ValueError(f"{prompt_id}.yaml declares id {data['id']!r}")

    values = {"{dialect_name}": dialect.name, "{limit_word}": dialect.limit_word,
              "{month_expr}": dialect.month_expr("sale_date")}

    def fill(text):     # not str.format: a prompt may contain other braces (JSON)
        for key, value in values.items():
            text = text.replace(key, value)
        return text

    return fill(data["system"]), [(e["question"], fill(e["sql"])) for e in data["examples"]]