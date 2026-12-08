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
| `mise run test` | the test suite, with `unittest`, under Python 3.9 and then under 3.14 |
| `mise run check` | the three above, in that order |

To run one test file, use `uv run --no-project --python 3.9 python -m unittest discover -s tests -p '<file>' -q`, and the same with `--python 3.14`.

The plugin's own hooks, under `hooks/`, run on the `python3` already on the machine, 3.9 or later, through the guard `hooks/run-hook.sh`. The guard installs nothing, and the hooks never call mise, uv or lefthook, so a machine that installs the plugin needs none of this tooling.
