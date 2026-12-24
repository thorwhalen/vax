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
