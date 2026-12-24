"""Vaccinate your checks.

A guard (a hook, a lint, a redaction rule, a CI gate) that quietly stopped working looks
exactly like a guard with nothing to report. ``vax`` keeps a few weakened samples of what
each guard must catch, and a few harmless ones it must let through, challenges the guard
with them, and says which guards have lost their immunity, and when each was last seen
working.

>>> import re
>>> from vax import Guard, challenge
>>> keys = Guard(
...     "no-keys",
...     re.compile(r"key-[0-9]{4}").search,
...     must_catch=["my key-1234", "KEY-1234"],
...     must_pass=["a keyboard"],
... )
>>> report = challenge(keys)
>>> report.status
'lost'
>>> [trial.value for trial in report.wrong]
['KEY-1234']
"""

from vax.base import (
    IMMUNE,
    LOST,
    OVERREACTING,
    UNCHECKED,
    Answer,
    CouldNotAsk,
    Guard,
    Report,
    Sample,
    Trial,
    challenge,
)
from vax.checks import command_check, python_check
from vax.claude_hooks import claude_hook_check, installed_claude_hook_check
from vax.declare import DeclarationError, load
from vax.record import STALE, forget, record_reports, record_unreadable, recorded

__all__ = [
    "IMMUNE",
    "LOST",
    "OVERREACTING",
    "STALE",
    "UNCHECKED",
    "Answer",
    "CouldNotAsk",
    "DeclarationError",
    "Guard",
    "Report",
    "Sample",
    "Trial",
    "challenge",
    "claude_hook_check",
    "command_check",
    "forget",
    "installed_claude_hook_check",
    "load",
    "python_check",
    "record_reports",
    "record_unreadable",
    "recorded",
]
