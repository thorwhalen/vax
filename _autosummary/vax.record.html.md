# vax.record

When each guard was last seen working.

The record is any `MutableMapping` from a key to a small dict; the default is a folder of
small files among the user’s data, one per guard, so that runs at the same time do not undo
each other. A key names the machine, so several machines can share a record. A guard nobody
has challenged lately is reported like one that failed, so a job that stopped running is
found the same way as a guard that did.

### Functions

| [`dflt_record`](#vax.record.dflt_record)()                                      | The record among the user's data, or where `$VAX_RECORD` says.                  |
|-----------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------------|
| [`forget`](#vax.record.forget)(source, \*[, record, machine])              | Drop every guard of one declaration from the record, and return their names.    |
| [`record_reports`](#vax.record.record_reports)(reports, \*, source[, record, ...]) | Write down what a run found, and return the guards `source` no longer declares. |
| [`record_unreadable`](#vax.record.record_unreadable)(source, \*[, record, ...])       | Write down that no guard of a declaration could be asked, as it cannot be read. |
| [`recorded`](#vax.record.recorded)(\*[, record, max_age_days, now])          | Every recorded guard, its status being `stale` when it was not run lately.      |

### Classes

| [`JsonFolder`](#vax.record.JsonFolder)(folder)   | A mapping kept in a folder, each value in a file that is replaced in one step.   |
|-----------------------------------------------------------------------|----------------------------------------------------------------------------------|

### *class* vax.record.JsonFolder(folder)

Bases: [`MutableMapping`](https://docs.python.org/3/library/collections.abc.html#collections.abc.MutableMapping)

A mapping kept in a folder, each value in a file that is replaced in one step.

### vax.record.dflt_record()

The record among the user’s data, or where `$VAX_RECORD` says.

* **Return type:**
  [`JsonFolder`](#vax.record.JsonFolder)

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
