> built 2026-12-24 23:46 UTC from 4a8e48f (main) · vax 0.0.0. Details: build_info.json

# index.html.md

# vax

**Find the checks that quietly stopped working.**

A guard that broke looks exactly like a guard with nothing to report: a hook whose script moved, a lint whose pattern misses a new spelling, a check that only knows one way to write a date. `vax` vaccinates your checks. For each guard you keep a few weakened samples of what it must catch, and a few harmless ones it must let through. `vax` challenges the guard with them, and says which guards have lost their immunity and when each was last seen working.

```bash
pip install vax
```

No dependencies. Python 3.11 or later, on Linux and macOS.

## A first run

Describe your guards in `vax.toml`:

```toml
[guards.no-key-in-notes]
command = ["grep", "-iE", "key-[0-9]{4}"]
caught_exit = [0]  # grep exits 0 when it finds something
pass_exit = [1]
must_catch = ["key-1234", "KEY-1234"]
must_pass = ["a keyboard"]

[guards.no-dates]
python = "guards:holds_a_date"  # a function in guards.py, true when it caught the text
must_catch = ["due 2031-04-05", { value = "due 5 April 2031", note = "the month in letters" }]
must_pass = ["room 2031"]

[guards.no-force-push]
claude_hook = ["python3", "moved_away.py"]
must_catch = ["git push --force origin main"]
must_pass = ["git push origin main"]
```

```text
$ vax run
immune       no-key-in-notes  3/3 right
lost         no-dates  2/3 right
    missed: due 5 April 2031
        the month in letters
unchecked    no-force-push  0/2 right
    not asked: git push --force origin main
        it crashed: python3: can't open file 'moved_away.py': [Errno 2] No such file or directory
...
1 of 3 guards immune
```

The exit code is 0 when every guard is immune, 1 when one is not, and 2 when `vax` could not do its own work, so it fits a CI step or a weekly job. This example, with its `guards.py`, is in [`examples/`](https://github.com/thorwhalen/vax/tree/main/examples).

| Status         | What it means                                                     |
|----------------|-------------------------------------------------------------------|
| `immune`       | every sample was judged right                                     |
| `lost`         | something it must catch got through                               |
| `unchecked`    | it gave no usable answer: it crashed, timed out, or was not there |
| `overreacting` | it refused something harmless                                     |

**A declaration runs the commands it names.** Run only the ones you trust, as you would a Makefile.

## When you find a new gap

Add a sample of the same shape as what got through. That is the booster: the gap cannot come back unnoticed. **Invent it**: samples are committed and printed, so a real password or a real name does not belong in them. If you cannot close it yet, say so, and it is shown without failing the guard:

```toml
must_catch = ["key-1234", { value = "key 1234", known = "issue 12: a space instead of the dash" }]
```

When the guard learns to catch it, the report says `closed gap`, and you can take the `known` away.

## When was it last seen working?

Each run is written down, in the folder `~/.local/share/vax/record` unless you pass `--record` or set `VAX_RECORD`. The record names the machine, so several machines can share one.

```text
$ vax status
immune       no-key-in-notes  last seen working: 2026-03-02T06:00:11+00:00
stale        no-force-push  last seen working: 2026-01-12T06:00:09+00:00
```

A guard nobody has challenged for 8 days (`--max-age`) is `stale`, and `vax status` exits 1. So a weekly job that stopped running shows up too, provided something other than that job asks for the status. `vax forget FILE` drops a declaration you no longer use (with `--machine NAME`, that of another machine).

## Ways to ask a guard

| Key                     | The guard is                                                                                 | It caught the sample when                                                  |
|-------------------------|----------------------------------------------------------------------------------------------|----------------------------------------------------------------------------|
| `command`               | any program; the sample comes on standard input, or in a file if the command says `{file}`   | it exits with a code in `caught_exit` (1), rather than `pass_exit` (0)     |
| `python`                | `module:function`, called in a process of its own                                            | the answer is true                                                         |
| `claude_hook`           | a command that speaks the [Claude Code hook protocol](https://code.claude.com/docs/en/hooks) | its answer blocks or objects, by the rules of that event, or asks a person |
| `installed_claude_hook` | the same, found by its file name in `~/.claude/settings.json`                                | the same                                                                   |

The other options are the keyword arguments of `vax.command_check`, `vax.python_check` and so on, where `help` explains them. Two are worth knowing:

- `caught_output`, for a command: a regular expression its output must match when it refuses. **Use it when an exit code of 1 could also be a crash.** `vax` recognises common marks of a crash in Python, Node and the shells, but not every one. A syntax checker refuses in the same words, so for one set `crash_marks = false` as well.
- `comment`, for a hook that only comments: a regular expression that must match what it tells Claude, a reason or a context.

**`installed_claude_hook` tests the installation, not the file.** It goes through the registration, the matcher, the shell and the time limit. That finds a working script that is registered for the wrong tool, or one that crashes behind a `|| true`. It knows the events `PreToolUse`, `PostToolUse`, `PermissionRequest`, `UserPromptSubmit` and `Stop`:

```toml
[guards.no-force-push]
installed_claude_hook = "push_guard.py"
disguises = ["cd /tmp && {}", "bash -c {quoted}"]
must_catch = ["git push --force origin main"]
must_pass = ["git push origin main"]
```

**Disguises** try each text the guard caught again in another form. `{}` is the sample as it is, `{quoted}` the sample as one shell word. You write them, because only you can say that the disguised sample is still bad; `vax` invents no variants.

Every guard needs at least one `must_pass` sample. Without one, a guard that refuses everything, or a script that always dies with exit code 1, would look healthy.

## From Python

```python
import vax

guard = vax.Guard("caps", str.isupper, must_catch=["LOUD"], must_pass=["quiet"])
report = vax.challenge(guard)
assert report.status == vax.IMMUNE, report.wrong
```

A guard’s `check` is any callable that answers true when it caught the value, and raises when it cannot say. `vax.load("vax.toml")` gives the declared guards, so a test suite can challenge them too. `vax.record_reports` and `vax.recorded` take any `MutableMapping` as their `record`.

## What it does not do

It does not write samples for you, and “immune” means immune to the samples you gave. It does not read a hook’s `if` condition (such a hook is `unchecked`), or hooks from plugins, project or managed settings. How it compares with other tools, and why it is built this way: [`docs/design.md`](https://github.com/thorwhalen/vax/blob/main/docs/design.md).


# api.html.md

# API reference

| [`vax`](_autosummary/vax.html.md#module-vax)   | Vaccinate your checks.   |
|-------------------------------------------------------------------|--------------------------|


# _autosummary/vax.html.md

# vax

Vaccinate your checks.

A guard (a hook, a lint, a redaction rule, a CI gate) that quietly stopped working looks
exactly like a guard with nothing to report. `vax` keeps a few weakened samples of what
each guard must catch, and a few harmless ones it must let through, challenges the guard
with them, and says which guards have lost their immunity, and when each was last seen
working.

```pycon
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
```

### Functions

| [`challenge`](_autosummary/vax.html.md#vax.challenge)(guard)                                   | Put every sample of a guard to it, and report what it got wrong.                 |
|-----------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------|
| [`claude_hook_check`](_autosummary/vax.html.md#vax.claude_hook_check)(argv, \*[, event, tool, ...])    | A check that runs a command speaking the Claude Code hook protocol.              |
| [`command_check`](_autosummary/vax.html.md#vax.command_check)(argv, \*[, caught_exit, ...])        | A check that runs a command, giving it the sample on standard input.             |
| [`forget`](_autosummary/vax.html.md#vax.forget)(source, \*[, record, machine])              | Drop every guard of one declaration from the record, and return their names.     |
| [`installed_claude_hook_check`](_autosummary/vax.html.md#vax.installed_claude_hook_check)(name, \*[, ...])       | A check that asks a hook through its registration, as Claude Code would.         |
| [`load`](_autosummary/vax.html.md#vax.load)(path)                                         | The guards declared in a TOML file.                                              |
| [`python_check`](_autosummary/vax.html.md#vax.python_check)(reference, \*[, folder, timeout])     | A check that calls `module:name`, whose answer is true when it caught the value. |
| [`record_reports`](_autosummary/vax.html.md#vax.record_reports)(reports, \*, source[, record, ...]) | Write down what a run found, and return the guards `source` no longer declares.  |
| [`record_unreadable`](_autosummary/vax.html.md#vax.record_unreadable)(source, \*[, record, ...])       | Write down that no guard of a declaration could be asked, as it cannot be read.  |
| [`recorded`](_autosummary/vax.html.md#vax.recorded)(\*[, record, max_age_days, now])          | Every recorded guard, its status being `stale` when it was not run lately.       |

### Classes

| [`Answer`](_autosummary/vax.html.md#vax.Answer)(caught[, detail])                         | What a guard said, with a detail worth showing when the answer is wrong.   |
|---------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------|
| [`Guard`](_autosummary/vax.html.md#vax.Guard)(name, check, must_catch, must_pass[, ...]) | A guard, and the samples it has to get right.                              |
| [`Report`](_autosummary/vax.html.md#vax.Report)(name, trials)                             | What the challenge of one guard found.                                     |
| [`Sample`](_autosummary/vax.html.md#vax.Sample)(value[, note, known])                     | One thing to challenge a guard with.                                       |
| [`Trial`](_autosummary/vax.html.md#vax.Trial)(value, expected, outcome[, detail, ...])   | One sample put to a guard, and what came of it.                            |

### Exceptions

| [`CouldNotAsk`](_autosummary/vax.html.md#vax.CouldNotAsk)      | The guard gave no usable answer: it crashed, timed out, or is not there.   |
|-------------------------------------------------------------------|----------------------------------------------------------------------------|
| [`DeclarationError`](_autosummary/vax.html.md#vax.DeclarationError) | The declaration file says something that cannot be meant.                  |

### *class* vax.Answer(caught, detail='')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What a guard said, with a detail worth showing when the answer is wrong.

```pycon
>>> bool(Answer(True)), bool(Answer(False, "said nothing"))
(True, False)
```

### *exception* vax.CouldNotAsk

Bases: [`Exception`](https://docs.python.org/3/builtins/exceptions.html#Exception)

The guard gave no usable answer: it crashed, timed out, or is not there.

### *exception* vax.DeclarationError

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

The declaration file says something that cannot be meant.

### *class* vax.Guard(name, check, must_catch, must_pass, disguises=())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A guard, and the samples it has to get right.

`disguises` are templates such as `"cd /tmp && {}"`: each text the guard caught is
tried again in each of them. `{quoted}` stands for the sample as one shell word, as in
`"bash -c {quoted}"`. You vouch that a disguised sample is still bad; `vax` invents
no variants of its own, since a sample changed blindly may have become harmless.

```pycon
>>> Guard("g", bool, must_catch=["x"], must_pass=[])
Traceback (most recent call last):
  ...
ValueError: guard 'g': no must_pass sample, so a guard that refuses everything would look healthy
```

### *class* vax.Report(name, trials)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What the challenge of one guard found.

#### as_dict()

The report as plain data.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

#### *property* status *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

`immune`, or the worst thing found.

#### *property* wrong *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Trial](_autosummary/vax.base.html.md#vax.base.Trial), ...]*

The trials that count against the guard.

### *class* vax.Sample(value, note='', known='')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One thing to challenge a guard with.

`note` says where the sample comes from. `known` (a reason or a link) marks a gap
you know about and have not closed: it is reported, and does not fail the guard.

### *class* vax.Trial(value, expected, outcome, detail='', note='', known='', disguise='')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One sample put to a guard, and what came of it.

### vax.challenge(guard)

Put every sample of a guard to it, and report what it got wrong.

```pycon
>>> shy = Guard("shy", lambda text: 1 / 0, must_catch=["bad"], must_pass=["good"])
>>> challenge(shy).status
'unchecked'
```

* **Return type:**
  [`Report`](_autosummary/vax.base.html.md#vax.base.Report)

### vax.claude_hook_check(argv, `*`, event='PreToolUse', tool='Bash', field='command', comment=None, timeout=30, cwd=None, env=None)

A check that runs a command speaking the Claude Code hook protocol.

A text sample becomes `tool_input[field]` of a call to `tool` (the `prompt`, for
`UserPromptSubmit`). A mapping is laid over the event, to challenge any other shape:
`{"tool_name": "Write", "tool_input": {"file_path": "x"}}`.

The hook caught the sample when its answer stops the event, or asks a person. For a hook
that only comments, give `comment`, a regular expression: it caught the sample when
what it tells Claude, a reason or a context, matches.

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`Any`](https://docs.python.org/3/library/typing.html#typing.Any)], [`Answer`](_autosummary/vax.base.html.md#vax.base.Answer)]

### vax.command_check(argv, `*`, caught_exit=(1,), pass_exit=(0,), caught_output=None, crash_marks=True, suffix='.txt', timeout=30, cwd=None, env=None)

A check that runs a command, giving it the sample on standard input.

Write `{file}` in the command to have the sample in a file instead (its name ends with
`suffix`). The exit code decides. An exit code you did not name means that the guard
did not answer, and so do the marks of a crash when the code says “caught”.

`caught_output`, a regular expression, also asks for the right reason: a refusal whose
output does not match it is no answer. For a command that exits 0 whatever it finds, give
the same code in both `caught_exit` and `pass_exit`: then the output decides.

A syntax checker refuses in the words of a crash. For one, set `crash_marks` to false,
and give a `caught_output`.

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`Answer`](_autosummary/vax.base.html.md#vax.base.Answer)]

### vax.forget(source, `*`, record=None, machine=None)

Drop every guard of one declaration from the record, and return their names.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### vax.installed_claude_hook_check(name, `*`, settings='~/.claude/settings.json', event='PreToolUse', tool='Bash', field='command', comment=None, cwd=None)

A check that asks a hook through its registration, as Claude Code would.

`name` is a whole word of the hook’s command, such as `push_guard.py`. The hook runs
as registered: its matcher, its shell, its time limit, and the `env` of the settings.
So a hook that is no longer registered, is registered for another tool, runs in the
background, or hides a crash behind `|| true`, is found to let its samples through.
When several different hooks answer to the name, none is asked.

It runs in `cwd`. One settings file is read: hooks from plugins, project or managed
settings are not seen.

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`Any`](https://docs.python.org/3/library/typing.html#typing.Any)], [`Answer`](_autosummary/vax.base.html.md#vax.base.Answer)]

### vax.load(path)

The guards declared in a TOML file.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Guard`](_autosummary/vax.base.html.md#vax.base.Guard)]

### vax.python_check(reference, `*`, folder='.', timeout=30)

A check that calls `module:name`, whose answer is true when it caught the value.

The module is looked for in `folder` first. Each question gets a new process, so two
folders can have modules of the same name, and a guard that ends its process, hangs, or
no longer imports is reported as not answering. The value must be plain data. To
challenge a function in this process instead, give it to [`vax.Guard`](_autosummary/vax.html.md#vax.Guard) itself.

```pycon
>>> check = python_check("keyword:iskeyword")
>>> bool(check("while")), bool(check("whale"))
(True, False)
```

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`Any`](https://docs.python.org/3/library/typing.html#typing.Any)], [`Answer`](_autosummary/vax.base.html.md#vax.base.Answer)]

### vax.record_reports(reports, `*`, source, record=None, machine=None, now=None)

Write down what a run found, and return the guards `source` no longer declares.

```pycon
>>> import vax
>>> guard = vax.Guard("caps", str.isupper, must_catch=["A"], must_pass=["a"])
>>> record = {}
>>> record_reports([vax.challenge(guard)], source="vax.toml", record=record)
[]
>>> [entry["status"] for entry in record.values()]
['immune']
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### vax.record_unreadable(source, `*`, record=None, machine=None, now=None)

Write down that no guard of a declaration could be asked, as it cannot be read.

### vax.recorded(`*`, record=None, max_age_days=8, now=None)

Every recorded guard, its status being `stale` when it was not run lately.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]

### Modules

| [`base`](_autosummary/vax.base.html.md#module-vax.base)                 | The core: a guard, its samples, and what a challenge finds.          |
|---------------------------------------------------------------------------------------|----------------------------------------------------------------------|
| [`checks`](_autosummary/vax.checks.html.md#module-vax.checks)             | Ways to ask a guard that is a command or a Python function.          |
| [`claude_hooks`](_autosummary/vax.claude_hooks.html.md#module-vax.claude_hooks) | Ways to ask a Claude Code hook: as a command, or as it is installed. |
| [`declare`](_autosummary/vax.declare.html.md#module-vax.declare)           | Guards declared as data, in a TOML file.                             |
| [`process`](_autosummary/vax.process.html.md#module-vax.process)           | Running a guard's command, and telling a refusal from a crash.       |
| [`record`](_autosummary/vax.record.html.md#module-vax.record)             | When each guard was last seen working.                               |


# _autosummary/vax.base.html.md

# vax.base

The core: a guard, its samples, and what a challenge finds.

Nothing here runs a process, reads a file or prints. A guard is asked through one callable,
`check(value)`, whose answer is true when the guard caught the value. Adapters for
commands and hooks are in [`vax.checks`](_autosummary/vax.checks.html.md#module-vax.checks) and [`vax.claude_hooks`](_autosummary/vax.claude_hooks.html.md#module-vax.claude_hooks).

A guard can be wrong in three ways, and they do not cost the same, so they are never added
up into one score:

`lost`
: a must-catch sample got through. The expensive one: nothing else will say so.

`unchecked`
: the guard crashed, timed out or was not there. Never counted as a pass, because a guard
  that cannot answer is not guarding.

`overreacting`
: a harmless sample was refused. The cheapest one, because its victims complain; but
  without it a guard that refuses everything would look healthy, so every guard needs at
  least one must-pass sample.

The status of a guard is the first of these that applies, else `immune`.

### Functions

| [`challenge`](_autosummary/vax.base.html.md#vax.base.challenge)(guard)   | Put every sample of a guard to it, and report what it got wrong.   |
|---------------------------------------------------------------------|--------------------------------------------------------------------|

### Classes

| [`Answer`](_autosummary/vax.base.html.md#vax.base.Answer)(caught[, detail])                         | What a guard said, with a detail worth showing when the answer is wrong.   |
|---------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------|
| [`Guard`](_autosummary/vax.base.html.md#vax.base.Guard)(name, check, must_catch, must_pass[, ...]) | A guard, and the samples it has to get right.                              |
| [`Report`](_autosummary/vax.base.html.md#vax.base.Report)(name, trials)                             | What the challenge of one guard found.                                     |
| [`Sample`](_autosummary/vax.base.html.md#vax.base.Sample)(value[, note, known])                     | One thing to challenge a guard with.                                       |
| [`Trial`](_autosummary/vax.base.html.md#vax.base.Trial)(value, expected, outcome[, detail, ...])   | One sample put to a guard, and what came of it.                            |

### Exceptions

| [`CouldNotAsk`](_autosummary/vax.base.html.md#vax.base.CouldNotAsk)   | The guard gave no usable answer: it crashed, timed out, or is not there.   |
|----------------------------------------------------------------|----------------------------------------------------------------------------|

### *class* vax.base.Answer(caught, detail='')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What a guard said, with a detail worth showing when the answer is wrong.

```pycon
>>> bool(Answer(True)), bool(Answer(False, "said nothing"))
(True, False)
```

### *exception* vax.base.CouldNotAsk

Bases: [`Exception`](https://docs.python.org/3/builtins/exceptions.html#Exception)

The guard gave no usable answer: it crashed, timed out, or is not there.

### *class* vax.base.Guard(name, check, must_catch, must_pass, disguises=())

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

A guard, and the samples it has to get right.

`disguises` are templates such as `"cd /tmp && {}"`: each text the guard caught is
tried again in each of them. `{quoted}` stands for the sample as one shell word, as in
`"bash -c {quoted}"`. You vouch that a disguised sample is still bad; `vax` invents
no variants of its own, since a sample changed blindly may have become harmless.

```pycon
>>> Guard("g", bool, must_catch=["x"], must_pass=[])
Traceback (most recent call last):
  ...
ValueError: guard 'g': no must_pass sample, so a guard that refuses everything would look healthy
```

### *class* vax.base.Report(name, trials)

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

What the challenge of one guard found.

#### as_dict()

The report as plain data.

* **Return type:**
  [`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)

#### *property* status *: [str](https://docs.python.org/3/builtins/stdtypes.html#str)*

`immune`, or the worst thing found.

#### *property* wrong *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Trial](_autosummary/vax.base.html.md#vax.base.Trial), ...]*

The trials that count against the guard.

### *class* vax.base.Sample(value, note='', known='')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One thing to challenge a guard with.

`note` says where the sample comes from. `known` (a reason or a link) marks a gap
you know about and have not closed: it is reported, and does not fail the guard.

### *class* vax.base.Trial(value, expected, outcome, detail='', note='', known='', disguise='')

Bases: [`object`](https://docs.python.org/3/builtins/functions.html#object)

One sample put to a guard, and what came of it.

### vax.base.challenge(guard)

Put every sample of a guard to it, and report what it got wrong.

```pycon
>>> shy = Guard("shy", lambda text: 1 / 0, must_catch=["bad"], must_pass=["good"])
>>> challenge(shy).status
'unchecked'
```

* **Return type:**
  [`Report`](_autosummary/vax.base.html.md#vax.base.Report)


# _autosummary/vax.checks.html.md

# vax.checks

Ways to ask a guard that is a command or a Python function.

Each function here returns a `check(value)` for [`vax.Guard`](_autosummary/vax.html.md#vax.Guard). A check answers
“caught” or “let through”, and raises [`vax.CouldNotAsk`](_autosummary/vax.html.md#vax.CouldNotAsk) when the guard gave no usable
answer. Claude Code hooks have their own module, [`vax.claude_hooks`](_autosummary/vax.claude_hooks.html.md#module-vax.claude_hooks).

### Functions

| [`as_argv`](_autosummary/vax.checks.html.md#vax.checks.as_argv)(argv)                                  | A command as a list of arguments.                                                |
|-------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------|
| [`command_check`](_autosummary/vax.checks.html.md#vax.checks.command_check)(argv, \*[, caught_exit, ...])    | A check that runs a command, giving it the sample on standard input.             |
| [`python_check`](_autosummary/vax.checks.html.md#vax.checks.python_check)(reference, \*[, folder, timeout]) | A check that calls `module:name`, whose answer is true when it caught the value. |

### vax.checks.as_argv(argv)

A command as a list of arguments.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### vax.checks.command_check(argv, `*`, caught_exit=(1,), pass_exit=(0,), caught_output=None, crash_marks=True, suffix='.txt', timeout=30, cwd=None, env=None)

A check that runs a command, giving it the sample on standard input.

Write `{file}` in the command to have the sample in a file instead (its name ends with
`suffix`). The exit code decides. An exit code you did not name means that the guard
did not answer, and so do the marks of a crash when the code says “caught”.

`caught_output`, a regular expression, also asks for the right reason: a refusal whose
output does not match it is no answer. For a command that exits 0 whatever it finds, give
the same code in both `caught_exit` and `pass_exit`: then the output decides.

A syntax checker refuses in the words of a crash. For one, set `crash_marks` to false,
and give a `caught_output`.

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`Answer`](_autosummary/vax.base.html.md#vax.base.Answer)]

### vax.checks.python_check(reference, `*`, folder='.', timeout=30)

A check that calls `module:name`, whose answer is true when it caught the value.

The module is looked for in `folder` first. Each question gets a new process, so two
folders can have modules of the same name, and a guard that ends its process, hangs, or
no longer imports is reported as not answering. The value must be plain data. To
challenge a function in this process instead, give it to [`vax.Guard`](_autosummary/vax.html.md#vax.Guard) itself.

```pycon
>>> check = python_check("keyword:iskeyword")
>>> bool(check("while")), bool(check("whale"))
(True, False)
```

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`Any`](https://docs.python.org/3/library/typing.html#typing.Any)], [`Answer`](_autosummary/vax.base.html.md#vax.base.Answer)]


# _autosummary/vax.claude_hooks.html.md

# vax.claude_hooks

Ways to ask a Claude Code hook: as a command, or as it is installed.

Whether a hook stopped something depends on the event: exit code 2 blocks a tool call but
is no answer to a permission request, and `"continue": false` ends Claude’s turn without
blocking the call. The rules here follow [https://code.claude.com/docs/en/hooks](https://code.claude.com/docs/en/hooks), read on
2026-12-24, for the events in `EVENTS`. Other events are refused rather than guessed at.

### Functions

| [`claude_hook_check`](_autosummary/vax.claude_hooks.html.md#vax.claude_hooks.claude_hook_check)(argv, \*[, event, tool, ...])   | A check that runs a command speaking the Claude Code hook protocol.      |
|----------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------|
| [`installed_claude_hook_check`](_autosummary/vax.claude_hooks.html.md#vax.claude_hooks.installed_claude_hook_check)(name, \*[, ...])      | A check that asks a hook through its registration, as Claude Code would. |

### vax.claude_hooks.claude_hook_check(argv, `*`, event='PreToolUse', tool='Bash', field='command', comment=None, timeout=30, cwd=None, env=None)

A check that runs a command speaking the Claude Code hook protocol.

A text sample becomes `tool_input[field]` of a call to `tool` (the `prompt`, for
`UserPromptSubmit`). A mapping is laid over the event, to challenge any other shape:
`{"tool_name": "Write", "tool_input": {"file_path": "x"}}`.

The hook caught the sample when its answer stops the event, or asks a person. For a hook
that only comments, give `comment`, a regular expression: it caught the sample when
what it tells Claude, a reason or a context, matches.

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`Any`](https://docs.python.org/3/library/typing.html#typing.Any)], [`Answer`](_autosummary/vax.base.html.md#vax.base.Answer)]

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
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`Any`](https://docs.python.org/3/library/typing.html#typing.Any)], [`Answer`](_autosummary/vax.base.html.md#vax.base.Answer)]


# _autosummary/vax.declare.html.md

# vax.declare

Guards declared as data, in a TOML file.

One table per guard. One key says how the guard is asked: `command`, `python`,
`claude_hook` or `installed_claude_hook`. Its options are the keyword arguments of the
function of that name with `_check` after it, such as [`vax.command_check()`](_autosummary/vax.html.md#vax.command_check):

```default
[guards.no-key-in-notes]
command = ["grep", "-E", "key-[0-9]{4}"]
caught_exit = [0]
pass_exit = [1]
must_catch = ["my key-1234", { value = "KEY-1234", known = "upper case, issue 12" }]
must_pass = ["a keyboard"]
```

Relative paths are read from the declaration’s own folder, which is also where commands run.
Reading a declaration runs nothing; challenging its guards runs their commands.

### Functions

| [`load`](_autosummary/vax.declare.html.md#vax.declare.load)(path)   | The guards declared in a TOML file.   |
|---------------------------------------------------------------|---------------------------------------|

### Exceptions

| [`DeclarationError`](_autosummary/vax.declare.html.md#vax.declare.DeclarationError)   | The declaration file says something that cannot be meant.   |
|---------------------------------------------------------------------|-------------------------------------------------------------|

### *exception* vax.declare.DeclarationError

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

The declaration file says something that cannot be meant.

### vax.declare.load(path)

The guards declared in a TOML file.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Guard`](_autosummary/vax.base.html.md#vax.base.Guard)]


# _autosummary/vax.process.html.md

# vax.process

Running a guard’s command, and telling a refusal from a crash.

A program that dies often leaves the exit code of a program that says no: `python3
missing.py` exits 2, and a script that ends in a traceback exits 1. So where an exit code
alone would mean “caught”, [`crash()`](_autosummary/vax.process.html.md#vax.process.crash) first looks for the marks that interpreters and
shells leave. It knows the common ones, not all.

### Functions

| [`crash`](_autosummary/vax.process.html.md#vax.process.crash)(done, \*, sample)                          | Whether the output bears the marks of a crash, lines quoted from the sample aside.   |
|---------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------|
| [`pattern`](_autosummary/vax.process.html.md#vax.process.pattern)(text, \*, option)                        | The regular expression given for an option, if any.                                  |
| [`run`](_autosummary/vax.process.html.md#vax.process.run)(args, \*, stdin, timeout[, cwd, env, shell]) | Run a command to its end, or stop it and all it started at the time limit.           |
| [`said`](_autosummary/vax.process.html.md#vax.process.said)(done)                                       | The end of what a command said, on one line, errors first.                           |

### vax.process.crash(done, `*`, sample)

Whether the output bears the marks of a crash, lines quoted from the sample aside.

A guard may quote a traceback it was given. It cannot quote the frames of its own.

```pycon
>>> died = subprocess.CompletedProcess([], 1, "", "sh: scan: command not found")
>>> crash(died, sample="")
True
>>> said_no = subprocess.CompletedProcess([], 1, "", "No such file may be pushed")
>>> crash(said_no, sample="")
False
```

* **Return type:**
  [`bool`](https://docs.python.org/3/builtins/functions.html#bool)

### vax.process.pattern(text, `*`, option)

The regular expression given for an option, if any.

* **Return type:**
  [`Pattern`](https://docs.python.org/3/library/re.html#re.Pattern) | [`None`](https://docs.python.org/3/builtins/constants.html#None)

### vax.process.run(args, `*`, stdin, timeout, cwd=None, env=None, shell=False)

Run a command to its end, or stop it and all it started at the time limit.

* **Return type:**
  [`CompletedProcess`](https://docs.python.org/3/library/subprocess.html#subprocess.CompletedProcess)

### vax.process.said(done)

The end of what a command said, on one line, errors first.

* **Return type:**
  [`str`](https://docs.python.org/3/builtins/stdtypes.html#str)


# _autosummary/vax.record.html.md

# vax.record

When each guard was last seen working.

The record is any `MutableMapping` from a key to a small dict; the default is a folder of
small files among the user’s data, one per guard, so that runs at the same time do not undo
each other. A key names the machine, so several machines can share a record. A guard nobody
has challenged lately is reported like one that failed, so a job that stopped running is
found the same way as a guard that did.

### Functions

| [`dflt_record`](_autosummary/vax.record.html.md#vax.record.dflt_record)()                                      | The record among the user's data, or where `$VAX_RECORD` says.                  |
|-----------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------|
| [`forget`](_autosummary/vax.record.html.md#vax.record.forget)(source, \*[, record, machine])              | Drop every guard of one declaration from the record, and return their names.    |
| [`record_reports`](_autosummary/vax.record.html.md#vax.record.record_reports)(reports, \*, source[, record, ...]) | Write down what a run found, and return the guards `source` no longer declares. |
| [`record_unreadable`](_autosummary/vax.record.html.md#vax.record.record_unreadable)(source, \*[, record, ...])       | Write down that no guard of a declaration could be asked, as it cannot be read. |
| [`recorded`](_autosummary/vax.record.html.md#vax.record.recorded)(\*[, record, max_age_days, now])          | Every recorded guard, its status being `stale` when it was not run lately.      |

### Classes

| [`JsonFolder`](_autosummary/vax.record.html.md#vax.record.JsonFolder)(folder)   | A mapping kept in a folder, each value in a file that is replaced in one step.   |
|-----------------------------------------------------------------------|----------------------------------------------------------------------------------|

### *class* vax.record.JsonFolder(folder)

Bases: [`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping)

A mapping kept in a folder, each value in a file that is replaced in one step.

### vax.record.dflt_record()

The record among the user’s data, or where `$VAX_RECORD` says.

* **Return type:**
  [`JsonFolder`](_autosummary/vax.record.html.md#vax.record.JsonFolder)

### vax.record.forget(source, `*`, record=None, machine=None)

Drop every guard of one declaration from the record, and return their names.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### vax.record.record_reports(reports, `*`, source, record=None, machine=None, now=None)

Write down what a run found, and return the guards `source` no longer declares.

```pycon
>>> import vax
>>> guard = vax.Guard("caps", str.isupper, must_catch=["A"], must_pass=["a"])
>>> record = {}
>>> record_reports([vax.challenge(guard)], source="vax.toml", record=record)
[]
>>> [entry["status"] for entry in record.values()]
['immune']
```

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)]

### vax.record.record_unreadable(source, `*`, record=None, machine=None, now=None)

Write down that no guard of a declaration could be asked, as it cannot be read.

### vax.record.recorded(`*`, record=None, max_age_days=8, now=None)

Every recorded guard, its status being `stale` when it was not run lately.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`dict`](https://docs.python.org/3/builtins/stdtypes.html#dict)]


# about-this-build.html.md

# About this build

This documentation was built on **2026-12-24 23:46 UTC** from commit 4a8e48f on branch main, for **vax 0.0.0** (from pyproject.toml).

#### WARNING
The documentation and the package may be misaligned:

- The documented version (0.0.0) is behind the latest release on PyPI (0.1.0): `pip install vax` gives newer code than these docs describe.

## Source

|                     |                                          |
|---------------------|------------------------------------------|
| Commit              | 4a8e48f5e5267c7d32d80d2271fda2a135046b49 |
| Branch              | main                                     |
| Tags at this commit | none                                     |
| Working tree        | clean                                    |
| Remote              | https://github.com/thorwhalen/vax        |

## Continuous integration

|              |                                                                               |
|--------------|-------------------------------------------------------------------------------|
| Repository   | thorwhalen/vax                                                                |
| Run          | 51688466526                                                                   |
| Ref          | refs/heads/main                                                               |
| Event commit | 4a8e48f5e5267c7d32d80d2271fda2a135046b49 (in the history of the built commit) |

## Tools

|          |         |
|----------|---------|
| epythet  | 0.2.32  |
| Sphinx   | 9.1.1   |
| docutils | 0.22.4  |
| Python   | 3.12.16 |

## Configuration as resolved

|               |                             |
|---------------|-----------------------------|
| theme         | auto (Sphinx theme shibuya) |
| accent        | #005e99                     |
| api_generator | autosummary                 |
| ignore        | tests/, scrap/, examples/   |
| agent_outputs | true                        |
| aggregates    | md                          |
| ai_artifacts  | true                        |

## Package on PyPI

Latest release: 0.1.0, newer than the documented version (0.0.0).

## Reproduce

```bash
git clone https://github.com/thorwhalen/vax && cd vax
git checkout 4a8e48f5e5267c7d32d80d2271fda2a135046b49
pip install "epythet==0.2.32"
epythet quickstart . --ignore tests/ scrap/ examples/
```

The same data, for machines: build_info.json (schema version 1).


