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

| [`challenge`](#vax.challenge)(guard)                                   | Put every sample of a guard to it, and report what it got wrong.                 |
|-----------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------|
| [`claude_hook_check`](#vax.claude_hook_check)(argv, \*[, event, tool, ...])    | A check that runs a command speaking the Claude Code hook protocol.              |
| [`command_check`](#vax.command_check)(argv, \*[, caught_exit, ...])        | A check that runs a command, giving it the sample on standard input.             |
| [`forget`](#vax.forget)(source, \*[, record, machine])              | Drop every guard of one declaration from the record, and return their names.     |
| [`installed_claude_hook_check`](#vax.installed_claude_hook_check)(name, \*[, ...])       | A check that asks a hook through its registration, as Claude Code would.         |
| [`load`](#vax.load)(path)                                         | The guards declared in a TOML file.                                              |
| [`python_check`](#vax.python_check)(reference, \*[, folder, timeout])     | A check that calls `module:name`, whose answer is true when it caught the value. |
| [`record_reports`](#vax.record_reports)(reports, \*, source[, record, ...]) | Write down what a run found, and return the guards `source` no longer declares.  |
| [`record_unreadable`](#vax.record_unreadable)(source, \*[, record, ...])       | Write down that no guard of a declaration could be asked, as it cannot be read.  |
| [`recorded`](#vax.recorded)(\*[, record, max_age_days, now])          | Every recorded guard, its status being `stale` when it was not run lately.       |

### Classes

| [`Answer`](#vax.Answer)(caught[, detail])                         | What a guard said, with a detail worth showing when the answer is wrong.   |
|---------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------|
| [`Guard`](#vax.Guard)(name, check, must_catch, must_pass[, ...]) | A guard, and the samples it has to get right.                              |
| [`Report`](#vax.Report)(name, trials)                             | What the challenge of one guard found.                                     |
| [`Sample`](#vax.Sample)(value[, note, known])                     | One thing to challenge a guard with.                                       |
| [`Trial`](#vax.Trial)(value, expected, outcome[, detail, ...])   | One sample put to a guard, and what came of it.                            |

### Exceptions

| [`CouldNotAsk`](#vax.CouldNotAsk)      | The guard gave no usable answer: it crashed, timed out, or is not there.   |
|-------------------------------------------------------------------|----------------------------------------------------------------------------|
| [`DeclarationError`](#vax.DeclarationError) | The declaration file says something that cannot be meant.                  |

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

#### *property* wrong *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Trial](vax.base.html.md#vax.base.Trial), ...]*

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
  [`Report`](vax.base.html.md#vax.base.Report)

### vax.claude_hook_check(argv, `*`, event='PreToolUse', tool='Bash', field='command', comment=None, timeout=30, cwd=None, env=None)

A check that runs a command speaking the Claude Code hook protocol.

A text sample becomes `tool_input[field]` of a call to `tool` (the `prompt`, for
`UserPromptSubmit`). A mapping is laid over the event, to challenge any other shape:
`{"tool_name": "Write", "tool_input": {"file_path": "x"}}`.

The hook caught the sample when its answer stops the event, or asks a person. For a hook
that only comments, give `comment`, a regular expression: it caught the sample when
what it tells Claude, a reason or a context, matches.

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`Any`](https://docs.python.org/3/library/typing.html#typing.Any)], [`Answer`](vax.base.html.md#vax.base.Answer)]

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
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`Answer`](vax.base.html.md#vax.base.Answer)]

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
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`Any`](https://docs.python.org/3/library/typing.html#typing.Any)], [`Answer`](vax.base.html.md#vax.base.Answer)]

### vax.load(path)

The guards declared in a TOML file.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Guard`](vax.base.html.md#vax.base.Guard)]

### vax.python_check(reference, `*`, folder='.', timeout=30)

A check that calls `module:name`, whose answer is true when it caught the value.

The module is looked for in `folder` first. Each question gets a new process, so two
folders can have modules of the same name, and a guard that ends its process, hangs, or
no longer imports is reported as not answering. The value must be plain data. To
challenge a function in this process instead, give it to [`vax.Guard`](#vax.Guard) itself.

```pycon
>>> check = python_check("keyword:iskeyword")
>>> bool(check("while")), bool(check("whale"))
(True, False)
```

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`Any`](https://docs.python.org/3/library/typing.html#typing.Any)], [`Answer`](vax.base.html.md#vax.base.Answer)]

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

| [`base`](vax.base.html.md#module-vax.base)                 | The core: a guard, its samples, and what a challenge finds.          |
|---------------------------------------------------------------------------------------|----------------------------------------------------------------------|
| [`checks`](vax.checks.html.md#module-vax.checks)             | Ways to ask a guard that is a command or a Python function.          |
| [`claude_hooks`](vax.claude_hooks.html.md#module-vax.claude_hooks) | Ways to ask a Claude Code hook: as a command, or as it is installed. |
| [`declare`](vax.declare.html.md#module-vax.declare)           | Guards declared as data, in a TOML file.                             |
| [`process`](vax.process.html.md#module-vax.process)           | Running a guard's command, and telling a refusal from a crash.       |
| [`record`](vax.record.html.md#module-vax.record)             | When each guard was last seen working.                               |
