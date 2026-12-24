# vax.checks

Ways to ask a guard that is a command or a Python function.

Each function here returns a `check(value)` for [`vax.Guard`](vax.html.md#vax.Guard). A check answers
“caught” or “let through”, and raises [`vax.CouldNotAsk`](vax.html.md#vax.CouldNotAsk) when the guard gave no usable
answer. Claude Code hooks have their own module, [`vax.claude_hooks`](vax.claude_hooks.html.md#module-vax.claude_hooks).

### Functions

| [`as_argv`](#vax.checks.as_argv)(argv)                                  | A command as a list of arguments.                                                |
|-------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------|
| [`command_check`](#vax.checks.command_check)(argv, \*[, caught_exit, ...])    | A check that runs a command, giving it the sample on standard input.             |
| [`python_check`](#vax.checks.python_check)(reference, \*[, folder, timeout]) | A check that calls `module:name`, whose answer is true when it caught the value. |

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
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`str`](https://docs.python.org/3/builtins/stdtypes.html#str)], [`Answer`](vax.base.html.md#vax.base.Answer)]

### vax.checks.python_check(reference, `*`, folder='.', timeout=30)

A check that calls `module:name`, whose answer is true when it caught the value.

The module is looked for in `folder` first. Each question gets a new process, so two
folders can have modules of the same name, and a guard that ends its process, hangs, or
no longer imports is reported as not answering. The value must be plain data. To
challenge a function in this process instead, give it to [`vax.Guard`](vax.html.md#vax.Guard) itself.

```pycon
>>> check = python_check("keyword:iskeyword")
>>> bool(check("while")), bool(check("whale"))
(True, False)
```

* **Return type:**
  [`Callable`](https://docs.python.org/3/library/collections.abc.html#collections.abc.Callable)[[[`Any`](https://docs.python.org/3/library/typing.html#typing.Any)], [`Answer`](vax.base.html.md#vax.base.Answer)]
