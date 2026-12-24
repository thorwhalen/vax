"""The ``vax`` command: ``run`` the guards, show their ``status``, ``forget`` a file.

It exits 0 when every guard is immune, 1 when one is not, and 2 when it could not do its own
work (a declaration that cannot be read, a record that cannot be written).
"""

import argparse
import json
import sys
from pathlib import Path

from vax import base
from vax.base import IMMUNE, Report, challenge
from vax.declare import DeclarationError, load
from vax.record import (
    DFLT_MAX_AGE_DAYS,
    JsonFolder,
    dflt_record,
    forget,
    record_reports,
    record_unreadable,
    recorded,
)

DFLT_DECLARATION = "vax.toml"
_WIDTH = 100


def main(argv: list[str] | None = None) -> int:
    """Run the command line, and return its exit code."""
    args = _parser().parse_args(argv)
    try:
        return args.do(args)
    except (OSError, ValueError) as error:
        print(f"vax: {error}", file=sys.stderr)
        return 2


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vax", description="Find the guards that quietly stopped working."
    )
    commands = parser.add_subparsers(required=True, metavar="COMMAND")

    run = commands.add_parser("run", help="challenge the guards of a declaration")
    run.add_argument("files", nargs="*", default=[DFLT_DECLARATION], metavar="FILE")
    run.add_argument("--no-record", action="store_true", help="leave the record as it is")
    run.set_defaults(do=_run)

    status = commands.add_parser("status", help="when each guard was last seen working")
    status.add_argument(
        "--max-age",
        type=float,
        default=DFLT_MAX_AGE_DAYS,
        metavar="DAYS",
        help="a guard not run for this long is stale (default: %(default)s)",
    )
    status.set_defaults(do=_status)

    drop = commands.add_parser("forget", help="drop a declaration from the record")
    drop.add_argument("file", metavar="FILE")
    drop.add_argument("--machine", help="as `vax status` names it (default: this one)")
    drop.set_defaults(do=_forget)

    for command in (run, status, drop):
        command.add_argument("--record", metavar="FOLDER", help="where the record is kept")
    for command in (run, status):
        command.add_argument("--json", action="store_true", help="print plain data")
    return parser


def _run(args) -> int:
    reports, unreadable = [], False
    for file in args.files:
        source, record = _source(file), _record(args)
        try:
            guards = load(file)
        except DeclarationError as error:
            print(f"vax: {error}", file=sys.stderr)
            unreadable = True
            if not args.no_record:
                record_unreadable(source, record=record)
            continue
        found = [challenge(guard) for guard in guards]
        reports += found
        if not args.json:
            print("\n".join(line for report in found for line in _lines(report)))
        if not args.no_record:
            for name in record_reports(found, source=source, record=record):
                print(f"vax: {name} is no longer declared in {source}", file=sys.stderr)
    immune = sum(report.status == IMMUNE for report in reports)
    if args.json:
        print(json.dumps([r.as_dict() for r in reports], indent=1, ensure_ascii=False))
    else:
        print(f"\n{immune} of {len(reports)} guards immune")
    return 2 if unreadable else int(immune < len(reports))


def _status(args) -> int:
    entries = recorded(record=_record(args), max_age_days=args.max_age)
    if args.json:
        print(json.dumps(entries, indent=1, ensure_ascii=False))
    else:
        several = len({entry["machine"] for entry in entries}) > 1
        for entry in entries:
            on = f" on {entry['machine']}" if several else ""
            seen = entry["last_immune"] or "never"
            print(f"{entry['status']:<13}{entry['name']}{on}  last seen working: {seen}")
    if not entries:
        print("vax: no guard has been challenged yet", file=sys.stderr)
    return int(not entries or any(entry["status"] != IMMUNE for entry in entries))


def _forget(args) -> int:
    source = args.file if args.machine else _source(args.file)
    names = forget(source, record=_record(args), machine=args.machine)
    print(f"forgot {', '.join(names)}" if names else "nothing to forget")
    return 0


def _source(file: str) -> str:
    return str(Path(file).expanduser().resolve())


def _record(args) -> JsonFolder:
    return JsonFolder(args.record) if args.record else dflt_record()


def _lines(report: Report):
    right = sum(t.outcome in (base.RIGHT, base.CLOSED_GAP) for t in report.trials)
    disguised = sum(bool(t.disguise) for t in report.trials)
    aside = f" ({disguised} in disguise)" if disguised else ""
    yield f"{report.status:<13}{report.name}  {right}/{len(report.trials)} right{aside}"
    for trial in report.trials:
        if trial.outcome == base.RIGHT:
            continue
        yield f"    {trial.outcome}: {_short(trial.value)}"
        detail = trial.detail if trial in report.wrong else ""
        yield from (f"        {text}" for text in (trial.note, trial.known, detail) if text)


def _short(value) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    text = text.replace("\n", "\\n")
    return text if len(text) <= _WIDTH else text[: _WIDTH - 3] + "..."


if __name__ == "__main__":
    sys.exit(main())
