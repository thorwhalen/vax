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
