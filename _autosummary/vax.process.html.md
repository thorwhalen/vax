# vax.process

Running a guard’s command, and telling a refusal from a crash.

A program that dies often leaves the exit code of a program that says no: `python3
missing.py` exits 2, and a script that ends in a traceback exits 1. So where an exit code
alone would mean “caught”, [`crash()`](#vax.process.crash) first looks for the marks that interpreters and
shells leave. It knows the common ones, not all.

### Functions

| [`crash`](#vax.process.crash)(done, \*, sample)                          | Whether the output bears the marks of a crash, lines quoted from the sample aside.   |
|---------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------|
| [`pattern`](#vax.process.pattern)(text, \*, option)                        | The regular expression given for an option, if any.                                  |
| [`run`](#vax.process.run)(args, \*, stdin, timeout[, cwd, env, shell]) | Run a command to its end, or stop it and all it started at the time limit.           |
| [`said`](#vax.process.said)(done)                                       | The end of what a command said, on one line, errors first.                           |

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
