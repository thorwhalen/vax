# Design

## What was there already

Looked for in December 2026: something that takes any guard, challenges it with samples it must catch and samples it must let through, and remembers when it last worked.

- **Testers of one rule language**: ESLint's `RuleTester`, `semgrep --test`, `promtool test rules`, `opa test`. Each tests its own rules. The `valid` and `invalid` lists of `RuleTester` are the clearest shape there is, and `vax` borrows it.
- **Testers of Claude Code hooks**: there are a few small ones. We found no dated record in those we read.
- **Attack simulation**: [Atomic Red Team](https://github.com/redcanaryco/atomic-red-team) has small tests that reproduce a known technique, so that you can check that your detection saw it. The same idea, for security monitoring.
- **Mutation testing**: mutmut, cosmic-ray. They change the code to test the tests; `vax` keeps the guard as it is and tests it with samples.
- **Dead man's switches**: healthchecks.io proves that a job ran, not that the guard in it still catches anything. The two go well together.

For one repository, a parametrized test does most of this in thirty lines. Three things are not in those lines, and are why this is a package: the dated record over many guards, asking a guard as it is installed, and telling a refusal from a crash.

## Decisions

**Three ways of being wrong, never one score.** A missed sample is expensive, because nothing else will report it. A false alarm is cheap, because its victims complain. A guard that cannot answer is counted apart from both, and never as a pass. A single percentage would hide which one happened.

**A crash is not a refusal.** `python3 missing.py` exits 2, which is a hook's code for "blocked". A Python script that dies exits 1, which is a lint's code for "found something". `vax` treats an exit code nobody named, and the usual marks of a crash or a missing script, as "not asked". It can only recognise the marks it knows. `caught_output` closes the rest of that gap, and the required `must_pass` sample catches a program that dies on everything.

**The rules of a hook depend on its event.** Exit code 2 blocks a tool call, and is no answer to a permission request. So `vax` keeps a table of the five events it knows, and refuses the others rather than guess.

**No generated variants.** A sample changed at random may have become harmless, and then the guard is right to let it through. Disguises are templates the author vouches for.

**Known gaps stay visible.** A gap that is known and open does not fail the run, so that the run stays worth reading, but it is printed every time, and at least one sample must not be a known gap.

**An empty record fails.** `vax status` with nothing recorded exits 1: no news is what this package is about.

## Seams

| Seam | Default | What else fits |
|---|---|---|
| how a guard is asked (`check`) | a command, a Python function, a Claude Code hook, an installed one | any callable |
| where "last seen working" is kept (`record`) | a folder of small files among the user's data | any `MutableMapping`; keys name the machine, so it can be shared |

Not seams, on purpose: the argument parser, the layout of the report, TOML, the status words.
