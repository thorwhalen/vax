"""Guards declared as data, in a TOML file.

One table per guard. One key says how the guard is asked: ``command``, ``python``,
``claude_hook`` or ``installed_claude_hook``. Its options are the keyword arguments of the
function of that name with ``_check`` after it, such as :func:`vax.command_check`::

    [guards.no-key-in-notes]
    command = ["grep", "-E", "key-[0-9]{4}"]
    caught_exit = [0]
    pass_exit = [1]
    must_catch = ["my key-1234", { value = "KEY-1234", known = "upper case, issue 12" }]
    must_pass = ["a keyboard"]

Relative paths are read from the declaration's own folder, which is also where commands run.
Reading a declaration runs nothing; challenging its guards runs their commands.
"""

import inspect
import json
import os
import tomllib
from collections.abc import Mapping
from pathlib import Path

from vax.base import Guard, Sample
from vax.checks import command_check, python_check
from vax.claude_hooks import claude_hook_check, installed_claude_hook_check

_KINDS = {
    "command": command_check,
    "python": python_check,
    "claude_hook": claude_hook_check,
    "installed_claude_hook": installed_claude_hook_check,
}
_GUARD_KEYS = ("must_catch", "must_pass", "disguises")
_SAMPLE_KEYS = {"value", "note", "known"}
_FOLDER_KEYS = ("cwd", "folder")  # where a check works: the declaration's folder by default
_PATH_KEYS = (*_FOLDER_KEYS, "settings")


class DeclarationError(ValueError):
    """The declaration file says something that cannot be meant."""


def load(path: str | Path) -> list[Guard]:
    """The guards declared in a TOML file."""
    path = Path(path).expanduser()
    try:
        declared = tomllib.loads(path.read_text(encoding="utf-8"))
        return _guards(declared, folder=path.resolve().parent)
    except OSError as error:
        raise DeclarationError(f"cannot read {path}: {error.strerror}") from None
    except (TypeError, ValueError) as error:
        raise DeclarationError(f"{path}: {error}") from None


def _guards(declared: Mapping, *, folder: Path) -> list[Guard]:
    tables = declared.get("guards")
    if set(declared) != {"guards"} or not isinstance(tables, dict) or not tables:
        raise ValueError("expected [guards.<name>] tables, and nothing else")
    return [_guard(name, table, folder=folder) for name, table in tables.items()]


def _guard(name: str, table: Mapping, *, folder: Path) -> Guard:
    if not isinstance(table, Mapping):
        raise ValueError(f"guard {name!r} must be a table")
    kinds = [kind for kind in _KINDS if kind in table]
    if len(kinds) != 1:
        raise ValueError(f"guard {name!r} needs exactly one of {', '.join(_KINDS)}")
    kind = kinds[0]
    options = {k: v for k, v in table.items() if k != kind and k not in _GUARD_KEYS}
    accepted = list(inspect.signature(_KINDS[kind]).parameters)[1:]
    if unknown := sorted(set(options) - set(accepted)):
        raise ValueError(
            f"guard {name!r}: unknown {', '.join(unknown)}; "
            f"a {kind} guard takes {', '.join([*_GUARD_KEYS, *accepted])}"
        )
    options = {**{key: "." for key in _FOLDER_KEYS if key in accepted}, **options}
    for key in _PATH_KEYS:
        if key in options:
            written = Path(os.path.expandvars(options[key])).expanduser()
            options[key] = str(folder / written)
    try:
        check = _KINDS[kind](table[kind], **options)
    except (TypeError, ValueError, AttributeError) as error:
        raise ValueError(f"guard {name!r}: {error}") from None
    return Guard(
        name,
        check,
        must_catch=_samples(name, table, "must_catch"),
        must_pass=_samples(name, table, "must_pass"),
        disguises=table.get("disguises", ()),
    )


def _samples(name: str, table: Mapping, key: str) -> list[Sample]:
    samples = table.get(key, [])
    if not isinstance(samples, list):
        raise ValueError(f"guard {name!r}: {key} must be a list")
    return [_sample(name, sample) for sample in samples]


def _sample(name: str, sample) -> Sample:
    if not isinstance(sample, Mapping):
        sample = {"value": sample}
    if "value" not in sample or set(sample) - _SAMPLE_KEYS:
        raise ValueError(
            f"guard {name!r}: a sample table has a value, and may have a note and a known"
        )
    try:
        json.dumps(sample)
    except TypeError as error:  # TOML has dates, and nothing here knows what to do with one
        raise ValueError(
            f"guard {name!r}: a sample is a text or plain data: {error}"
        ) from None
    return Sample(**sample)
