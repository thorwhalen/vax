"""Running a guard's command, and telling a refusal from a crash.

A program that dies often leaves the exit code of a program that says no: ``python3
missing.py`` exits 2, and a script that ends in a traceback exits 1. So where an exit code
alone would mean "caught", :func:`crash` first looks for the marks that interpreters and
shells leave. It knows the common ones, not all.
"""

import os
import re
import signal
import subprocess
from collections.abc import Mapping, Sequence

from vax.base import CouldNotAsk

_DETAIL_LENGTH = 300

# The marks of a program that died, as Python, Node and the shells print them.
_NOT_THERE = (
    r"(?:command\ not\ found|not\ found|No\ such\ file\ or\ directory|Permission\ denied)"
)
_CRASH = re.compile(
    rf"""
      Traceback\ \(most\ recent\ call\ last\):
    | ^[\s|]*File\ ".+",\ line\ \d+                        # a frame, or a syntax error
    | ^\s+at\ .+:\d+:\d+\)?$                              # a frame of a Node stack
    | ^Node\.js\ v\d+
    | :\ can't\ open\ file\ '.+':\ \[Errno\ \d+\]
    | ^\S*python\S*:\ No\ module\ named\ 
    | ^[^\s:]+:\ (?:.+:\ )?{_NOT_THERE}(?::\ \S+)?$          # a shell, env, or a tool
    | ^\S+:\d+:\ {_NOT_THERE}:\ \S+$                       # zsh, in a script
    """,
    re.MULTILINE | re.VERBOSE,
)


def run(
    args: str | Sequence[str],
    *,
    stdin: str,
    timeout: float,
    cwd: str | None = None,
    env: Mapping[str, str] | None = None,
    shell: bool = False,
) -> subprocess.CompletedProcess:
    """Run a command to its end, or stop it and all it started at the time limit."""
    try:
        process = subprocess.Popen(
            args,
            shell=shell,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=cwd,
            env={**os.environ, **{k: str(v) for k, v in (env or {}).items()}},
            encoding="utf-8",
            errors="replace",
            start_new_session=os.name == "posix",
        )
    except OSError as error:
        raise CouldNotAsk(f"it did not start: {error}") from None
    with process:
        try:
            out, err = process.communicate(stdin, timeout=timeout)
        except subprocess.TimeoutExpired:
            _stop(process)
            raise CouldNotAsk(f"no answer within its limit of {timeout:g} s") from None
        except BaseException:
            _stop(process)
            raise
    return subprocess.CompletedProcess(args, process.returncode, out, err)


def _stop(process):
    if os.name != "posix":
        process.kill()
        return
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass  # it ended by itself in the meantime


def crash(done: subprocess.CompletedProcess, *, sample: str) -> bool:
    """Whether the output bears the marks of a crash, lines quoted from the sample aside.

    A guard may quote a traceback it was given. It cannot quote the frames of its own.

    >>> died = subprocess.CompletedProcess([], 1, "", "sh: scan: command not found")
    >>> crash(died, sample="")
    True
    >>> said_no = subprocess.CompletedProcess([], 1, "", "No such file may be pushed")
    >>> crash(said_no, sample="")
    False
    """
    quoted = {line.strip() for line in sample.splitlines()}
    return any(
        _CRASH.search("\n".join(ln for ln in text.splitlines() if ln.strip() not in quoted))
        for text in (done.stderr, done.stdout)
    )


def said(done: subprocess.CompletedProcess) -> str:
    """The end of what a command said, on one line, errors first."""
    text = " ".join((done.stderr.strip() or done.stdout.strip()).split())
    return text if len(text) <= _DETAIL_LENGTH else "..." + text[-_DETAIL_LENGTH:]


def pattern(text: str | None, *, option: str) -> re.Pattern | None:
    """The regular expression given for an option, if any."""
    try:
        return None if text is None else re.compile(text)
    except re.error as error:
        raise ValueError(f"{option} is not a regular expression: {error}") from None
