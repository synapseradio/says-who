# Configure says-who

Two settings configure the plugin: the plugin option `enforce`, which switches the blocking hooks on or off, and the environment variable `SAYS_WHO_STATE_DIR`, which names the directory where the hooks keep their record.

## Turn enforcement off

The `enforce` option defaults to on.

| Setting | Effect |
| --- | --- |
| on | The rule text still reaches the model, and the hooks block a reply or a subagent report that carries a mark `[?]` or `[.?]`, sending back how to resolve it. |
| off | The rule text still reaches the model, which still marks claims that lack a source. No hook blocks or sends a message, and none reads the record. |

Set it through `/plugin configure` inside Claude Code, or at install with `claude plugin install --config enforce=false`. Restart Claude Code to apply a change. The `userConfig` mechanism that carries the option needs Claude Code 2.1.83 or later.

Claude Code passes the option to each hook as `CLAUDE_PLUGIN_OPTION_ENFORCE`. A value of `false`, `0`, `no`, or `off`, in any letter case, turns enforcement off. An unset, empty, or other value leaves it on.

## The record

- Contents: a SHA-256 fingerprint of each line the hooks have shown Claude, never the line's text, and the number of times the current turn's reply has been sent back.
- Lifetime: a record file left unused for a day is deleted at the next round of tool use.

[DESIGN.md, "The records the passes keep"](DESIGN.md#the-records-the-passes-keep) gives how each hook pass reads and writes it.

## Where it lives

| Condition | Directory |
| --- | --- |
| `SAYS_WHO_STATE_DIR` is set | that directory |
| it is unset, and Claude Code sets `CLAUDE_PLUGIN_DATA`, as it does for every hook | `verify-marks` in that data directory |
| neither is set | `says-who-verify-marks` in the system temporary directory |

## A directory the hooks cannot write

Point the variable at a directory the hooks can create and write. Without a record, a reply goes back at most once per turn, and the reminders while Claude works stop. [DESIGN.md, "What a pass decides"](DESIGN.md#what-a-pass-decides) gives each case.
