"""Structured logging: one JSON object per line. Nothing is written until setup() is called."""
import json
import logging
import re
from contextvars import ContextVar
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler

from settings import ROOT, settings

request_id = ContextVar("request_id", default=None)   # one value per question, per thread
logger = logging.getLogger("sqla")
logger.addHandler(logging.NullHandler())
logger.propagate = False      # events go only to the destination chosen in setup()

# Quoted values and comments can repeat the user's words. An unclosed one hides the rest of the text.
_PRIVATE = re.compile(
    r"""(?P<comment>--[^\n]*|/\*.*?(?:\*/|\Z))"""
    r"""|'(?:[^']|'')*'|"(?:[^"]|"")*"|\$(?P<tag>\w*)\$.*?\$(?P=tag)\$|['"].*""", re.DOTALL)


def redact(text):
    return _PRIVATE.sub(lambda m: " " if m.group("comment") else "?", text).strip()


class JsonFormatter(logging.Formatter):
    def format(self, record):
        entry = {"time": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
                 "level": record.levelname, "event": record.getMessage(),
                 "request_id": request_id.get(), **getattr(record, "fields", {})}
        return json.dumps(entry, ensure_ascii=False, default=str)


def log(event, level=logging.INFO, **fields):
    logger.log(level, event, extra={"fields": fields})


def setup(config=settings):
    """Called by the programs a person runs (CLI, web page), not on import."""
    for handler in logger.handlers[:]:
        if not isinstance(handler, logging.NullHandler):
            logger.removeHandler(handler)
            handler.close()
    if config.log_level == "OFF":
        logger.setLevel(logging.CRITICAL + 1)
        return
    if config.log_file == "stderr":
        handler = logging.StreamHandler()
    else:
        path = ROOT / config.log_file          # an absolute log_file replaces ROOT
        path.parent.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(config.log_level)