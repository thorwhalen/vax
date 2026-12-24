"""When each guard was last seen working.

The record is any ``MutableMapping`` from a key to a small dict; the default is a folder of
small files among the user's data, one per guard, so that runs at the same time do not undo
each other. A key names the machine, so several machines can share a record. A guard nobody
has challenged lately is reported like one that failed, so a job that stopped running is
found the same way as a guard that did.
"""

import hashlib
import json
import os
import platform
import tempfile
from collections.abc import Iterable, Mapping, MutableMapping
from datetime import datetime, timedelta, timezone
from pathlib import Path

from vax.base import IMMUNE, UNCHECKED, Report

STALE = "stale"
DFLT_MAX_AGE_DAYS = 8  # a weekly job, and a day of grace
_GONE = object()  # dropped by another run between listing and reading
_CLOCK_SKEW = timedelta(hours=1)  # a run dated later than this from now cannot be true


class JsonFolder(MutableMapping):
    """A mapping kept in a folder, each value in a file that is replaced in one step."""

    def __init__(self, folder: str | Path):
        self.folder = Path(folder).expanduser()

    def _path(self, key: str) -> Path:
        return self.folder / f"{hashlib.sha256(key.encode()).hexdigest()[:32]}.json"

    def _read(self, path: Path) -> dict:
        try:
            held = json.loads(path.read_text(encoding="utf-8"))
            return {"key": held["key"], "value": held["value"]}
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(f"cannot read the record {path}: {error!r}") from None

    def __getitem__(self, key):
        try:
            return self._read(self._path(key))["value"]
        except FileNotFoundError:
            raise KeyError(key) from None

    def __setitem__(self, key, value):
        self.folder.mkdir(parents=True, exist_ok=True)
        handle, temporary = tempfile.mkstemp(dir=self.folder, suffix=".tmp")
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            json.dump({"key": key, "value": value}, file, indent=1)
        os.replace(temporary, self._path(key))

    def __delitem__(self, key):
        try:
            self._path(key).unlink()
        except FileNotFoundError:
            raise KeyError(key) from None

    def __iter__(self):
        for path in list(self.folder.glob("*.json")):
            try:
                key = self._read(path)["key"]
            except FileNotFoundError:
                continue  # another run dropped it in the meantime
            if path != self._path(key):
                raise ValueError(f"the record {path} does not have the name of its key")
            yield key

    def __len__(self):
        return sum(1 for _ in self.folder.glob("*.json"))


def dflt_record() -> JsonFolder:
    """The record among the user's data, or where ``$VAX_RECORD`` says."""
    data = os.environ.get("XDG_DATA_HOME") or "~/.local/share"
    return JsonFolder(os.environ.get("VAX_RECORD") or Path(data, "vax", "record"))


def record_reports(
    reports: Iterable[Report],
    *,
    source: str,
    record: MutableMapping | None = None,
    machine: str | None = None,
    now: datetime | None = None,
) -> list[str]:
    """Write down what a run found, and return the guards ``source`` no longer declares.

    >>> import vax
    >>> guard = vax.Guard("caps", str.isupper, must_catch=["A"], must_pass=["a"])
    >>> record = {}
    >>> record_reports([vax.challenge(guard)], source="vax.toml", record=record)
    []
    >>> [entry["status"] for entry in record.values()]
    ['immune']
    """
    record, machine = _where(record, machine)
    reports = list(reports)
    names = {report.name for report in reports}
    if len(names) < len(reports):
        raise ValueError(f"two guards of {source} have the same name")
    for report in reports:
        _write(record, machine, source, report.name, report.status, now)
    return _drop(record, machine, source, keep=names)


def record_unreadable(
    source: str,
    *,
    record: MutableMapping | None = None,
    machine: str | None = None,
    now: datetime | None = None,
):
    """Write down that no guard of a declaration could be asked, as it cannot be read."""
    record, machine = _where(record, machine)
    for entry in _of(record, machine, source).values():
        _write(record, machine, source, entry["name"], UNCHECKED, now)


def recorded(
    *,
    record: MutableMapping | None = None,
    max_age_days: float = DFLT_MAX_AGE_DAYS,
    now: datetime | None = None,
) -> list[dict]:
    """Every recorded guard, its status being ``stale`` when it was not run lately."""
    record, _ = _where(record, None)
    now = now or datetime.now(timezone.utc)

    def current(entry):
        age = now - datetime.fromisoformat(entry["last_run"])
        is_fresh = -_CLOCK_SKEW <= age and age.total_seconds() <= max_age_days * 86400
        return dict(entry) if is_fresh else {**entry, "status": STALE}

    entries = [current(entry) for entry in _entries(record).values()]
    return sorted(entries, key=lambda e: (e["machine"], e["source"], e["name"]))


def forget(
    source: str, *, record: MutableMapping | None = None, machine: str | None = None
) -> list[str]:
    """Drop every guard of one declaration from the record, and return their names."""
    return _drop(*_where(record, machine), source)


def _where(record, machine):
    return dflt_record() if record is None else record, machine or platform.node()


def _write(record, machine, source, name, status, now):
    at = (now or datetime.now(timezone.utc)).isoformat(timespec="seconds")
    key = "::".join((machine, source, name))
    before = record.get(key) or {}
    record[key] = {
        "machine": machine,
        "source": source,
        "name": name,
        "status": status,
        "last_run": at,
        "last_immune": at if status == IMMUNE else before.get("last_immune"),
    }


def _of(record, machine, source) -> dict:
    whose = (machine, source)
    entries = _entries(record)
    return {k: e for k, e in entries.items() if (e["machine"], e["source"]) == whose}


def _entries(record) -> dict:
    held = ((key, record.get(key, _GONE)) for key in list(record))
    return {key: _checked(entry) for key, entry in held if entry is not _GONE}


def _drop(record, machine, source, *, keep=frozenset()) -> list[str]:
    unwanted = [k for k, e in _of(record, machine, source).items() if e["name"] not in keep]
    return [record.pop(key)["name"] for key in unwanted]


def _checked(entry) -> Mapping:
    """An entry of the record, or an error: a record that makes no sense proves nothing."""
    try:
        is_whole = {"machine", "source", "name", "status", "last_immune"} <= set(entry)
        if is_whole and datetime.fromisoformat(entry["last_run"]).tzinfo:
            return entry
    except (TypeError, KeyError, ValueError):
        pass
    raise ValueError(f"the record holds an entry that makes no sense: {entry!r}")
