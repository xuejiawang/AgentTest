import logging
import re

EMAIL_RE = re.compile(r"([^@\s]{2})[^@\s]*(@[^@\s]+)")


def mask_pii(value: str) -> str:
    return EMAIL_RE.sub(r"\1***\2", value)


def get_logger(name: str) -> logging.Logger:
    logging.basicConfig(level=logging.INFO)
    return logging.getLogger(name)
