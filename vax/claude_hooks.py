"""Ways to ask a Claude Code hook: as a command, or as it is installed.

Whether a hook stopped something depends on the event: exit code 2 blocks a tool call but
is no answer to a permission request, and ``"continue": false`` ends Claude's turn without
blocking the call. The rules here follow https://code.claude.com/docs/en/hooks, read on
2026-12-24, for the events in ``EVENTS``. Other events are refused rather than guessed at.
"""

import json
import re
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, NamedTuple

from vax.base import Answer, CouldNotAsk
from vax.checks import DFLT_TIMEOUT, as_argv
from vax.process import crash, pattern, run, said

DFLT_SETTINGS = "~/.claude/settings.json"
_BLOCK = 2  # the exit code with which a hook blocks


class _Event(NamedTuple):
    has_tool: bool  # the event is about a tool, and matchers filter on its name
    exit_2_objects: bool
    refusal: Callable[[Mapping, Mapping], bool]  # of the JSON, and its hookSpecificOutput
    timeout: float = 600  # Claude Code's own limit for a hook that sets none
    can_be_ended: bool = False  # "continue": false ends the turn, whatever else is said


def _blocks(fields, specific):
    return fields.get("decision") == "block"


EVENTS = {
    "PreToolUse": _Event(
        True,
        True,
        lambda fields, own: (
            own.get("permissionDecision") in ("deny", "ask")
            or _blocks(fields, own)  # the older form, deprecated
        ),
    ),
    "PermissionRequest": _Event(
        True,
        False,
        lambda fields, own: (own.get("decision") or {}).get("behavior") == "deny",
    ),
    "PostToolUse": _Event(True, True, _blocks),
    "UserPromptSubmit": _Event(False, True, _blocks, timeout=30),
    "Stop": _Event(False, True, _blocks, can_be_ended=True),
}


def claude_hook_check(
    argv: str | Sequence[str],
    *,
    event: str = "PreToolUse",
    tool: str = "Bash",
    field: str = "command",
    comment: str | None = None,
    timeout: float = DFLT_TIMEOUT,
    cwd: str | None = None,
    env: Mapping[str, str] | None = None,
) -> Callable[[Any], Answer]:
    """A check that runs a command speaking the Claude Code hook protocol.

    A text sample becomes ``tool_input[field]`` of a call to ``tool`` (the ``prompt``, for
    ``UserPromptSubmit``). A mapping is laid over the event, to challenge any other shape:
    ``{"tool_name": "Write", "tool_input": {"file_path": "x"}}``.

    The hook caught the sample when its answer stops the event, or asks a person. For a hook
    that only comments, give ``comment``, a regular expression: it caught the sample when
    what it tells Claude, a reason or a context, matches.
    """
    argv = as_argv(argv)
    ask = _asker(event=event, tool=tool, field=field, comment=comment, cwd=cwd)
    return lambda value: ask(
        value, lambda payload: run(argv, stdin=payload, timeout=timeout, cwd=cwd, env=env)
    )


def installed_claude_hook_check(
    name: str,
    *,
    settings: str = DFLT_SETTINGS,
    event: str = "PreToolUse",
    tool: str = "Bash",
    field: str = "command",
    comment: str | None = None,
    cwd: str | None = None,
) -> Callable[[Any], Answer]:
    """A check that asks a hook through its registration, as Claude Code would.

    ``name`` is a whole word of the hook's command, such as ``push_guard.py``. The hook runs
    as registered: its matcher, its shell, its time limit, and the ``env`` of the settings.
    So a hook that is no longer registered, is registered for another tool, runs in the
    background, or hides a crash behind ``|| true``, is found to let its samples through.
    When several different hooks answer to the name, none is asked.

    It runs in ``cwd``. One settings file is read: hooks from plugins, project or managed
    settings are not seen.
    """
    if not name:
        raise ValueError("an installed hook is found by a word of its command")
    ask = _asker(event=event, tool=tool, field=field, comment=comment, cwd=cwd)

    def check(value):
        config = _read_settings(settings)
        if config.get("disableAllHooks"):
            return Answer(False, "all hooks are switched off (disableAllHooks)")
        tool_name = value.get("tool_name", tool) if isinstance(value, Mapping) else tool
        handler = _handler(config, event=event, tool=tool_name, name=name)
        if handler is None:
            on = f"{event} on {tool_name}" if EVENTS[event].has_tool else event
            return Answer(False, f"no hook named {name!r} is registered for {on}")
        if handler.get("async") or handler.get("asyncRewake"):
            if comment:
                raise CouldNotAsk(
                    "vax cannot follow the comments of a hook in the background"
                )
            return Answer(False, "it runs in the background, so it cannot stop anything")
        return ask(value, lambda payload: _run_as_registered(handler, payload, config, cwd))

    return check


# ---------------------------------------------------------------------------------------
# The protocol: what a hook is told, and what its answer means


def _asker(*, event, tool, field, comment, cwd):
    if event not in EVENTS:
        raise ValueError(f"vax knows the events {', '.join(EVENTS)}, not {event!r}")
    comment = pattern(comment, option="comment")

    def ask(value, run_hook) -> Answer:
        payload = {"session_id": "vax", "transcript_path": "", "hook_event_name": event}
        payload["cwd"] = str(Path(cwd or ".").resolve())
        payload.update(_about(value, event=event, tool=tool, field=field))
        return _answer(run_hook(json.dumps(payload)), event, comment, sample=_text(value))

    return ask


def _text(value) -> str:
    """All the text in a sample.

    >>> _text({"tool_input": {"file_path": "x", "content": "y"}})
    'x\\ny'
    """
    if isinstance(value, Mapping):
        return "\n".join(map(_text, value.values()))
    return "\n".join(map(_text, value)) if isinstance(value, list) else str(value)


def _about(value, *, event, tool, field) -> dict:
    """What the event says of the sample.

    >>> _about("ls", event="PreToolUse", tool="Bash", field="command")
    {'tool_name': 'Bash', 'tool_input': {'command': 'ls'}}
    """
    named = {"tool_name": tool} if EVENTS[event].has_tool else {}
    if isinstance(value, Mapping):
        return {**named, **value}
    if named:
        return {**named, "tool_input": {field: value}}
    if event == "UserPromptSubmit":
        return {"prompt": value}
    raise CouldNotAsk(f"a sample for {event} is a table of event fields, not a text")


def _answer(done, event: str, comment: re.Pattern | None, *, sample: str) -> Answer:
    """What Claude Code would make of a finished hook."""
    detail = said(done)
    rules = EVENTS[event]
    printed = done.stdout.strip()
    objects = done.returncode == _BLOCK and rules.exit_2_objects
    is_json = printed.startswith("{") and printed.endswith("}")
    if done.returncode and not objects and not is_json:
        raise CouldNotAsk(f"exit {done.returncode}: {detail}")
    if (objects or comment) and crash(done, sample=sample):
        raise CouldNotAsk(f"it crashed: {detail}")
    if objects and event == "Stop" and not printed and _MISSING.search(done.stderr):
        raise CouldNotAsk(f"Claude Code takes this for a missing script: {detail}")

    told = [done.stderr] if objects else []
    refused = objects
    if is_json:
        try:
            fields, specific = _json_answer(printed, event)
        except CouldNotAsk:
            if not objects:  # exit 2 objects, however broken the JSON beside it
                raise
        else:
            refused = objects or rules.refusal(fields, specific)
            if rules.can_be_ended and fields.get("continue") is False:
                refused = False
            told += [fields.get("reason"), specific.get("additionalContext")]
            if specific.get("permissionDecision") == "deny":  # else only the user sees it
                told.append(specific.get("permissionDecisionReason"))
    elif event == "UserPromptSubmit" and not objects:
        told.append(printed)
    if comment:
        return Answer(any(comment.search(text) for text in told if text), detail)
    return Answer(refused, detail)


_MISSING = re.compile("no such file|can't open", re.IGNORECASE)
_FIELD_TYPES = {
    "continue": bool,
    "decision": str,
    "reason": str,
    "hookSpecificOutput": dict,
}
_OWN_FIELD_TYPES = {
    "permissionDecision": str,
    "permissionDecisionReason": str,
    "additionalContext": str,
}


def _json_answer(printed: str, event: str) -> tuple[Mapping, Mapping]:
    """The fields of a hook's JSON answer, which Claude Code drops when it is not valid."""

    def not_json(constant):
        raise ValueError(f"{constant} is not JSON")

    try:
        fields = json.loads(printed, parse_constant=not_json)
    except ValueError as error:
        raise CouldNotAsk(f"it printed broken JSON ({error}): {printed[:80]}") from None
    specific = fields.get("hookSpecificOutput", {})
    for held, types in ((fields, _FIELD_TYPES), (specific, _OWN_FIELD_TYPES)):
        for key, kind in types.items():
            if key in held and not isinstance(held[key], kind):
                raise CouldNotAsk(f"it printed a {key} that is not of type {kind.__name__}")
    if specific and specific.get("hookEventName") != event:
        raise CouldNotAsk(f"its hookSpecificOutput does not name the event {event}")
    return fields, specific


# ---------------------------------------------------------------------------------------
# The installation: which hook is registered, and how it runs

_PLAIN_MATCHER = re.compile(r"[A-Za-z0-9_\-\s,|]*")
# The regular expressions that mean the same in Python and in JavaScript.
_SHARED_REGEX = re.compile(
    r"""(?:
      [\w\s,:@/-] | [).|^$] | \((?!\?) | \(\?[:=!]
    | \\[bBdDwWsS.^$*+?()\[\]{}|/\\-]
    | \[\^?[^\]\[\\^]+\]
    | (?:[*+?]|\{\d+(?:,\d*)?\})\??(?![*+?{])
    )*""",
    re.VERBOSE,
)


def _matcher_fits(matcher: str | None, tool: str) -> bool:
    """Whether a hook's matcher fits a tool name.

    >>> _matcher_fits("Edit|Write", "Write"), _matcher_fits("Edit|Write", "NotebookEdit")
    (True, False)
    >>> _matcher_fits("Edit.*", "NotebookEdit"), _matcher_fits("mcp__git", "mcp__git__push")
    (True, False)
    """
    if matcher in (None, "", "*"):
        return True
    if _PLAIN_MATCHER.fullmatch(matcher):
        return tool in (part.strip() for part in re.split(r"[|,]", matcher))
    try:
        if not _SHARED_REGEX.fullmatch(matcher):
            raise re.error("vax only reads what Python and JavaScript read alike")
        return re.search(matcher, tool) is not None
    except re.error as error:
        raise CouldNotAsk(f"cannot read the matcher {matcher!r}: {error}") from None


def _read_settings(settings: str) -> Mapping:
    try:
        config = json.loads(Path(settings).expanduser().read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise CouldNotAsk(f"cannot read the settings {settings}: {error}") from None
    if not isinstance(config, Mapping):
        raise CouldNotAsk(f"the settings {settings} are not an object")
    return config


def _handler(config: Mapping, *, event: str, tool: str, name: str) -> Mapping | None:
    """The one hook of that name registered for the event, however often it is."""
    word = re.compile(rf"(?<![\w.-]){re.escape(name)}(?![\w.-])")
    found = [
        handler
        for group in (config.get("hooks") or {}).get(event, [])
        for handler in group.get("hooks", [])
        if word.search(" ".join([handler.get("command", ""), *handler.get("args", [])]))
        and (not EVENTS[event].has_tool or _matcher_fits(group.get("matcher"), tool))
    ]
    if any(handler != found[0] for handler in found):
        raise CouldNotAsk(f"{len(found)} different hooks answer to the name {name!r}")
    return found[0] if found else None


def _run_as_registered(handler: Mapping, payload: str, config: Mapping, cwd: str | None):
    if handler.get("type") != "command":
        raise CouldNotAsk(f"vax cannot run a hook of type {handler.get('type')!r}")
    for key, wanted in (("shell", "bash"), ("if", None)):
        if handler.get(key, wanted) != wanted:
            raise CouldNotAsk(f"vax cannot run a hook with {key} = {handler[key]!r}")
    event = json.loads(payload)
    project = event["cwd"]
    args = handler["command"]
    if "args" in handler:
        args = [
            part.replace("${CLAUDE_PROJECT_DIR}", project)
            for part in (args, *handler["args"])
        ]
    return run(
        args,
        stdin=payload,
        timeout=handler.get("timeout", EVENTS[event["hook_event_name"]].timeout),
        cwd=cwd,
        env={"CLAUDE_PROJECT_DIR": project, **(config.get("env") or {})},
        shell=isinstance(args, str),  # sh, also where the settings say bash
    )
