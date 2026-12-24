"""A guard with a gap, for the example declaration beside it."""

import re


def holds_a_date(text):
    """Whether a text holds a date (it only knows one way to write them)."""
    return re.search(r"\b\d{4}-\d{2}-\d{2}\b", text) is not None
