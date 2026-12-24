# vax.base

The core: a guard, its samples, and what a challenge finds.

Nothing here runs a process, reads a file or prints. A guard is asked through one callable,
`check(value)`, whose answer is true when the guard caught the value. Adapters for
commands and hooks are in [`vax.checks`](vax.checks.html.md#module-vax.checks) and [`vax.claude_hooks`](vax.claude_hooks.html.md#module-vax.claude_hooks).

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

| [`challenge`](#vax.base.challenge)(guard)   | Put every sample of a guard to it, and report what it got wrong.   |
|---------------------------------------------------------------------|--------------------------------------------------------------------|

### Classes

| [`Answer`](#vax.base.Answer)(caught[, detail])                         | What a guard said, with a detail worth showing when the answer is wrong.   |
|---------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------|
| [`Guard`](#vax.base.Guard)(name, check, must_catch, must_pass[, ...]) | A guard, and the samples it has to get right.                              |
| [`Report`](#vax.base.Report)(name, trials)                             | What the challenge of one guard found.                                     |
| [`Sample`](#vax.base.Sample)(value[, note, known])                     | One thing to challenge a guard with.                                       |
| [`Trial`](#vax.base.Trial)(value, expected, outcome[, detail, ...])   | One sample put to a guard, and what came of it.                            |

### Exceptions

| [`CouldNotAsk`](#vax.base.CouldNotAsk)   | The guard gave no usable answer: it crashed, timed out, or is not there.   |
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

#### *property* wrong *: [tuple](https://docs.python.org/3/builtins/stdtypes.html#tuple)[[Trial](#vax.base.Trial), ...]*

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
  [`Report`](#vax.base.Report)
