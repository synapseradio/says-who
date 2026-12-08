# Contributing to says-who

The checks run on tool versions that `mise.toml` pins, so they give the same result on any machine. Install [mise](https://mise.jdx.dev/getting-started.html) first.

## Set up once

Run these from the repository's root after cloning:

```sh
mise install
lefthook install
```

`mise install` installs Python 3.14, uv, ruff, pyright, and lefthook at the pinned versions. `lefthook install` adds a git pre-commit hook that runs `mise run check`, and a failing check stops the commit.

## Run the checks

| Command | What it runs |
| --- | --- |
| `mise run lint` | `ruff check .` |
| `mise run typecheck` | `pyright` |
| `mise run test` | the test suite, with `unittest` |
| `mise run check` | the three above, in that order |

The plugin's own hooks, under `hooks/`, find or install uv through `hooks/with-python.sh` and never call mise, so a machine that installs the plugin needs none of this tooling.
