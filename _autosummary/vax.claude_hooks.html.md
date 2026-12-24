# vax.claude_hooks

Ways to ask a Claude Code hook: as a command, or as it is installed.

Whether a hook stopped something depends on the event: exit code 2 blocks a tool call but
is no answer to a permission request, and `"continue": false` ends Claude’s turn without
blocking the call. The rules here follow [https://code.claude.com/docs/en/hooks](https://code.claude.com/docs/en/hooks), read on
2026-12-24, for the events in `EVENTS`. Other events are refused rather than guessed at.

### Functions

| [`claude_hook_check`](#vax.claude_hooks.claude_hook_check)(argv, \*[, event, tool, ...])   | A check that runs a command speaking the Claude Code hook protocol.      |
|----------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------|
| [`installed_claude_hook_check`](#vax.claude_hooks.installed_claude_hook_check)(name, \*[, ...])      | A check that asks a hook through its registration, as Claude Code would. |

### vax.claude_hooks.claude_hook_check(argv, `*`, event='PreToolUse', tool='Bash', field='command', comment=None, timeout=30, cwd=None, env=None)

A check that runs a command speaking the Claude Code hook protocol.

A text sample becomes `tool_input[field]` of a call to `tool` (the `prompt`, for
`UserPromptSubmit`). A mapping is laid over the event, to challenge any other shape:
`{"tool_name": "Write", "tool_input": {"file_path": "x"}}`.

The hook caught the sample when its answer stops the event, or asks a person. For a hook
that only comments, give `comment`, a regular expression: it caught the sample when
what it tells Claude, a reason or a context, matches.

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`Any`](https://docs.python.org/3/library/typing.html#typing.Any)], [`Answer`](vax.base.html.md#vax.base.Answer)]

### vax.claude_hooks.installed_claude_hook_check(name, `*`, settings='~/.claude/settings.json', event='PreToolUse', tool='Bash', field='command', comment=None, cwd=None)

A check that asks a hook through its registration, as Claude Code would.

`name` is a whole word of the hook’s command, such as `push_guard.py`. The hook runs
as registered: its matcher, its shell, its time limit, and the `env` of the settings.
So a hook that is no longer registered, is registered for another tool, runs in the
background, or hides a crash behind `|| true`, is found to let its samples through.
When several different hooks answer to the name, none is asked.

It runs in `cwd`. One settings file is read: hooks from plugins, project or managed
settings are not seen.

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`Any`](https://docs.python.org/3/library/typing.html#typing.Any)], [`Answer`](vax.base.html.md#vax.base.Answer)]
