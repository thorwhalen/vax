"""Ways to ask a guard that is a command or a Python function.

Each function here returns a ``check(value)`` for :class:`vax.Guard`. A check answers
"caught" or "let through", and raises :class:`vax.CouldNotAsk` when the guard gave no usable
answer. Claude Code hooks have their own module, :mod:`vax.claude_hooks`.
"""

import json
import shlex
import sys
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from vax.base import Answer, CouldNotAsk
from vax.process import crash, pattern, run, said

DFLT_TIMEOUT = 30  # seconds, for a command that declares no limit of its own


# What the process of a Python guard runs. Its answer goes out by the real standard output,
# which the guard itself cannot print to, so that a guard that ends early has not answered.
_ASK_PYTHON = """
import functools, importlib, json, os, sys
out = os.fdopen(os.dup(1), "w", encoding="utf-8")
os.dup2(2, 1)
folder, module, name = sys.argv[1:]
sys.path.insert(0, folder)
sys.argv[1:] = []
value = json.loads(sys.stdin.buffer.read())
guard = functools.reduce(getattr, name.split("."), importlib.import_module(module))
answer = guard(value)
json.dump([bool(answer), str(getattr(answer, "detail", ""))], out)
out.flush()
"""


def python_check(
    reference: str, *, folder: str = ".", timeout: float = DFLT_TIMEOUT
) -> Callable[[Any], Answer]:
    """A check that calls ``module:name``, whose answer is true when it caught the value.

    The module is looked for in ``folder`` first. Each question gets a new process, so two
    folders can have modules of the same name, and a guard that ends its process, hangs, or
    no longer imports is reported as not answering. The value must be plain data. To
    challenge a function in this process instead, give it to :class:`vax.Guard` itself.

    >>> check = python_check("keyword:iskeyword")
    >>> bool(check("while")), bool(check("whale"))
    (True, False)
    """
    module, _, name = reference.partition(":")
    if not module or not name:
        raise ValueError(f"a Python guard is written 'module:name', not {reference!r}")
    args = [sys.executable, "-c", _ASK_PYTHON, str(Path(folder).resolve()), module, name]

    def check(value):
        done = run(args, stdin=json.dumps(value), timeout=timeout, cwd=folder)
        try:
            caught, detail = json.loads(done.stdout)
        except ValueError:
            raise CouldNotAsk(f"it ended without an answer: {said(done)}") from None
        return Answer(caught, detail)

    return check


def command_check(
    argv: str | Sequence[str],
    *,
    caught_exit: Iterable[int] = (1,),
    pass_exit: Iterable[int] = (0,),
    caught_output: str | None = None,
    crash_marks: bool = True,
    suffix: str = ".txt",
    timeout: float = DFLT_TIMEOUT,
    cwd: str | None = None,
    env: Mapping[str, str] | None = None,
) -> Callable[[str], Answer]:
    """A check that runs a command, giving it the sample on standard input.

    Write ``{file}`` in the command to have the sample in a file instead (its name ends with
    ``suffix``). The exit code decides. An exit code you did not name means that the guard
    did not answer, and so do the marks of a crash when the code says "caught".

    ``caught_output``, a regular expression, also asks for the right reason: a refusal whose
    output does not match it is no answer. For a command that exits 0 whatever it finds, give
    the same code in both ``caught_exit`` and ``pass_exit``: then the output decides.

    A syntax checker refuses in the words of a crash. For one, set ``crash_marks`` to false,
    and give a ``caught_output``.
    """
    argv = as_argv(argv)
    caught_exit, pass_exit = frozenset(caught_exit), frozenset(pass_exit)
    reason = pattern(caught_output, option="caught_output")
    if caught_exit & pass_exit and not reason:
        raise ValueError(
            "an exit code that means both caught and passed needs caught_output"
        )

    def check(value):
        if not isinstance(value, str):
            raise CouldNotAsk(f"a command takes a text, not {type(value).__name__}")
        with tempfile.TemporaryDirectory(prefix="vax-") as folder:
            path = Path(folder, f"sample{suffix}")
            path.write_text(value, encoding="utf-8")
            args = [arg.replace("{file}", str(path)) for arg in argv]
            stdin = value if args == argv else ""
            done = run(args, stdin=stdin, timeout=timeout, cwd=cwd, env=env)
        code, detail = done.returncode, said(done)
        if code not in caught_exit | pass_exit:
            raise CouldNotAsk(f"exit {code}: {detail}")
        if code not in caught_exit:
            return Answer(False, detail)
        if crash_marks and crash(done, sample=value):
            raise CouldNotAsk(f"it crashed: {detail}")
        if not reason or reason.search(f"{done.stdout}\n{done.stderr}"):
            return Answer(True, detail)
        if code in pass_exit:
            return Answer(False, detail)
        raise CouldNotAsk(f"it refused, but not for the reason asked for: {detail}")

    return check


def as_argv(argv: str | Sequence[str]) -> list[str]:
    """A command as a list of arguments."""
    argv = shlex.split(argv) if isinstance(argv, str) else list(argv)
    if not argv:
        raise ValueError("the command is empty")
    return argv
