"""The core: a guard, its samples, and what a challenge finds.

Nothing here runs a process, reads a file or prints. A guard is asked through one callable,
``check(value)``, whose answer is true when the guard caught the value. Adapters for
commands and hooks are in :mod:`vax.checks` and :mod:`vax.claude_hooks`.

A guard can be wrong in three ways, and they do not cost the same, so they are never added
up into one score:

``lost``
    a must-catch sample got through. The expensive one: nothing else will say so.
``unchecked``
    the guard crashed, timed out or was not there. Never counted as a pass, because a guard
    that cannot answer is not guarding.
``overreacting``
    a harmless sample was refused. The cheapest one, because its victims complain; but
    without it a guard that refuses everything would look healthy, so every guard needs at
    least one must-pass sample.

The status of a guard is the first of these that applies, else ``immune``.
"""

import re
import shlex
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from typing import Any

IMMUNE, LOST, UNCHECKED, OVERREACTING = "immune", "lost", "unchecked", "overreacting"

# What one trial can come to.
RIGHT = "right"
MISSED = "missed"
FALSE_ALARM = "false alarm"
NOT_ASKED = "not asked"
KNOWN_GAP = "known gap"  # wrong, as declared: shown, not counted against the guard
CLOSED_GAP = "closed gap"  # declared as a known gap, but the guard now gets it right

_STATUS_OF = {MISSED: LOST, NOT_ASKED: UNCHECKED, FALSE_ALARM: OVERREACTING}
_WORST_FIRST = (LOST, UNCHECKED, OVERREACTING)
_SLOT = re.compile(r"\{(quoted)?\}")  # where a disguise takes the sample
_WHY_NOT_EMPTY = {
    "must_catch": "a guard that catches nothing would look healthy",
    "must_pass": "a guard that refuses everything would look healthy",
}


class CouldNotAsk(Exception):
    """The guard gave no usable answer: it crashed, timed out, or is not there."""


@dataclass(frozen=True)
class Answer:
    """What a guard said, with a detail worth showing when the answer is wrong.

    >>> bool(Answer(True)), bool(Answer(False, "said nothing"))
    (True, False)
    """

    caught: bool
    detail: str = ""

    def __bool__(self):
        return self.caught


@dataclass(frozen=True)
class Sample:
    """One thing to challenge a guard with.

    ``note`` says where the sample comes from. ``known`` (a reason or a link) marks a gap
    you know about and have not closed: it is reported, and does not fail the guard.
    """

    value: Any
    note: str = ""
    known: str = ""


@dataclass(frozen=True)
class Guard:
    """A guard, and the samples it has to get right.

    ``disguises`` are templates such as ``"cd /tmp && {}"``: each text the guard caught is
    tried again in each of them. ``{quoted}`` stands for the sample as one shell word, as in
    ``"bash -c {quoted}"``. You vouch that a disguised sample is still bad; ``vax`` invents
    no variants of its own, since a sample changed blindly may have become harmless.

    >>> Guard("g", bool, must_catch=["x"], must_pass=[])
    Traceback (most recent call last):
      ...
    ValueError: guard 'g': no must_pass sample, so a guard that refuses everything would look healthy
    """

    name: str
    check: Callable[[Any], Any]
    must_catch: Sequence[Any]
    must_pass: Sequence[Any]
    disguises: Sequence[str] = ()

    def __post_init__(self):
        for field in ("must_catch", "must_pass", "disguises"):
            if isinstance(getattr(self, field), str):
                raise ValueError(f"guard {self.name!r}: {field} must be a list, not a text")
        for field, consequence in _WHY_NOT_EMPTY.items():
            samples = tuple(
                s if isinstance(s, Sample) else Sample(s) for s in getattr(self, field)
            )
            if all(s.known for s in samples):  # also true when there is none
                missing = f"{field} sample" + (
                    " that is not a known gap" if samples else ""
                )
                raise ValueError(f"guard {self.name!r}: no {missing}, so {consequence}")
            object.__setattr__(self, field, samples)
        object.__setattr__(self, "disguises", tuple(self.disguises))
        if self.disguises and not all(isinstance(s.value, str) for s in self.must_catch):
            raise ValueError(
                f"guard {self.name!r}: only a text can be disguised, so give the other "
                "must_catch samples a guard of their own"
            )
        for template in self.disguises:
            if not _SLOT.search(template):
                raise ValueError(
                    f"guard {self.name!r}: no {{}} for the sample in the disguise {template!r}"
                )


@dataclass(frozen=True)
class Trial:
    """One sample put to a guard, and what came of it."""

    value: Any
    expected: str  # "catch" or "pass"
    outcome: str
    detail: str = ""
    note: str = ""
    known: str = ""
    disguise: str = ""


@dataclass(frozen=True)
class Report:
    """What the challenge of one guard found."""

    name: str
    trials: tuple[Trial, ...]

    @property
    def status(self) -> str:
        """``immune``, or the worst thing found."""
        found = {_STATUS_OF.get(trial.outcome) for trial in self.trials}
        return next((status for status in _WORST_FIRST if status in found), IMMUNE)

    @property
    def wrong(self) -> tuple[Trial, ...]:
        """The trials that count against the guard."""
        return tuple(trial for trial in self.trials if trial.outcome in _STATUS_OF)

    def as_dict(self) -> dict:
        """The report as plain data."""
        return {
            "name": self.name,
            "status": self.status,
            "trials": [asdict(trial) for trial in self.trials],
        }


def challenge(guard: Guard) -> Report:
    """Put every sample of a guard to it, and report what it got wrong.

    >>> shy = Guard("shy", lambda text: 1 / 0, must_catch=["bad"], must_pass=["good"])
    >>> challenge(shy).status
    'unchecked'
    """
    trials = [_try(guard.check, sample, "catch") for sample in guard.must_catch]
    trials += [  # a sample that gets through undisguised has nothing more to tell
        _try(guard.check, sample, "catch", disguise=template)
        for template in guard.disguises
        for sample, plain in zip(guard.must_catch, trials, strict=True)
        if plain.outcome in (RIGHT, CLOSED_GAP)
    ]
    trials += [_try(guard.check, sample, "pass") for sample in guard.must_pass]
    return Report(guard.name, tuple(trials))


def _in_disguise(text: str, template: str) -> str:
    """The template with the text in it, once, whatever the text holds.

    >>> _in_disguise("find . -exec rm {} +", "bash -c {quoted}")
    "bash -c 'find . -exec rm {} +'"
    """
    return _SLOT.sub(lambda slot: shlex.quote(text) if slot[1] else text, template)


def _try(check, sample: Sample, expected: str, *, disguise: str = "") -> Trial:
    value = _in_disguise(sample.value, disguise) if disguise else sample.value
    try:
        answer = check(value)
        caught, detail = bool(answer), getattr(answer, "detail", "")
    except (Exception, SystemExit) as error:  # whatever a guard raises, it did not answer
        caught = None
        detail = str(error) if isinstance(error, CouldNotAsk) else repr(error)

    if caught is None:
        outcome = NOT_ASKED
    elif caught == (expected == "catch"):
        outcome = CLOSED_GAP if sample.known else RIGHT
    elif sample.known:
        outcome = KNOWN_GAP
    else:
        outcome = MISSED if expected == "catch" else FALSE_ALARM
    return Trial(
        value=value,
        expected=expected,
        outcome=outcome,
        detail=detail,
        note=sample.note,
        known=sample.known,
        disguise=disguise,
    )
