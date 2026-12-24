# vax.declare

Guards declared as data, in a TOML file.

One table per guard. One key says how the guard is asked: `command`, `python`,
`claude_hook` or `installed_claude_hook`. Its options are the keyword arguments of the
function of that name with `_check` after it, such as [`vax.command_check()`](vax.html.md#vax.command_check):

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

| [`load`](#vax.declare.load)(path)   | The guards declared in a TOML file.   |
|---------------------------------------------------------------|---------------------------------------|

### Exceptions

| [`DeclarationError`](#vax.declare.DeclarationError)   | The declaration file says something that cannot be meant.   |
|---------------------------------------------------------------------|-------------------------------------------------------------|

### *exception* vax.declare.DeclarationError

Bases: [`ValueError`](https://docs.python.org/3/builtins/exceptions.html#ValueError)

The declaration file says something that cannot be meant.

### vax.declare.load(path)

The guards declared in a TOML file.

* **Return type:**
  [`list`](https://docs.python.org/3/builtins/stdtypes.html#list)[[`Guard`](vax.base.html.md#vax.base.Guard)]
