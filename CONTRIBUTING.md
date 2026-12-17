# Contributing to says-who

Use this page to run the plugin's checks and try an installed copy by hand. Before you change a mark, a hook message, or the rule text, read [DESIGN.md](DESIGN.md), which lists the file that holds each part.

The checks use the tool versions that `mise.toml` pins. Install [mise](https://mise.jdx.dev/getting-started.html) first.

## Set up once

Run these from the repository's root after cloning:

```sh
mise install
lefthook install
```

`mise install` installs Python 3.14, uv, ruff, pyright, and lefthook at the pinned versions. `lefthook install` adds a git pre-commit hook that runs `mise run check`, and git stops the commit when a check fails.

## Run the checks

| Command | What it runs |
| --- | --- |
| `mise run lint` | `ruff check .` |
| `mise run typecheck` | `pyright` |
| `mise run test` | the test suite, with `unittest`, under Python 3.9 and then under 3.14 |
| `mise run check` | the three above, in that order |

To run the suite without mise, use uv from the repository's root, once per version:

```sh
uv run --no-project --python 3.9 python -m unittest discover -s tests -q
uv run --no-project --python 3.14 python -m unittest discover -s tests -q
```

To run one test file, add `-p '<file>'` after `-s tests`. The tests need only Python's standard library.

When you write a test, take sample sentences and hook inputs from `tests/fixtures.py`, and copy nothing from a real session.

The plugin's own hooks never call mise, uv or lefthook, so you need none of this tooling to use the plugin. [DESIGN.md, "The guard"](DESIGN.md#the-guard) gives the Python they run on.

## Check an installed copy by hand

You can run a hook without a session by giving it its input on stdin. First set `PLUGIN_DIR` to the `installPath` that `claude plugin list --json` prints for says-who, or to `readFromFolder` where that key is present:

```sh
PLUGIN_DIR='<the path from claude plugin list --json>'
```

```sh
printf '%s' '{"hook_event_name":"SessionStart"}' | /bin/bash -p "$PLUGIN_DIR/hooks/run-hook.sh" "$PLUGIN_DIR/hooks/session-start.py"
```

The hook prints JSON that starts `{"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "<!-- rule: says-who -->`.

```sh
printf '%s' '{"stop_hook_active":false,"last_assistant_message":"Nobody else calls it [?]."}' | /bin/bash -p "$PLUGIN_DIR/hooks/run-hook.sh" "$PLUGIN_DIR/hooks/stop.py"
```

The hook prints JSON that starts `{"decision": "block"`. With the mark removed from `last_assistant_message`, it prints nothing and exits 0. With `CLAUDE_PLUGIN_OPTION_ENFORCE=false` set, it prints nothing either way.
