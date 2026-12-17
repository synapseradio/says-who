# Configure says-who

This page describes the plugin's one setting, `enforce`, and the files its hooks keep on your computer.

## The enforce setting

| `enforce` | Claude marks its statements | Hooks send marked text back |
| --- | --- | --- |
| on (default) | yes | yes, a reply or a helper agent's report that holds `[?]` or `[.?]` |
| off | yes | no, and the marks stay for you to read |

Change it inside Claude Code with `/plugin configure says-who@says-who`, or set it when you install:

```sh
claude plugin install says-who@says-who --config enforce=false
```

Restart Claude Code to apply a change. [SETUP.md](SETUP.md#turn-the-checks-off) gives the terminal commands for a plugin that is already installed.

Claude Code passes the value to each hook in the environment variable `CLAUDE_PLUGIN_OPTION_ENFORCE`. The hooks read `false`, `0`, `no` and `off` as off, in any letter case, and anything else as on, an empty or missing value included.

## The files the hooks keep

With `enforce` on, the hooks keep three kinds of file in a folder named `verify-marks`, inside the data folder Claude Code gives the plugin, `~/.claude/plugins/data/says-who-says-who/`. With `enforce` off, they read and write none.

No file holds any text from your conversation. A fingerprint is the SHA-256 hash of a marked line. The hooks compare fingerprints to skip a line they have already sent.

| Kind | Holds | File name | Deleted or replaced |
| --- | --- | --- | --- |
| Turn record | a fingerprint of each marked line found in a finished reply or report this turn, and how many times the hooks sent text back | `<id>-stop-sent.json` | for the main conversation, when Claude first finishes a reply in the next turn; for a helper agent, when that agent next starts or resumes |
| Mid-turn record | a fingerprint of each marked line a hook listed for Claude while it was still working | `<id>.json` | kept for the session, since a hook lists each line once |
| Turn position | the position in the transcript file where the current turn starts, so a hook reads only from there | `<hash>.scan-offset.json` | when a hook scans a later turn |

`<id>` is the helper agent's id, or the session's id for the main conversation. `<hash>` is the SHA-256 hash of the transcript file's path.

When Claude edits a file, starts a helper agent or messages one, in any session with `enforce` on, a hook deletes every file here that has not changed for a day. When you uninstall the plugin, Claude Code deletes the whole folder.

If Claude Code gives the plugin no data folder, the hooks store nothing and send less back to Claude. [DESIGN.md says what changes](DESIGN.md#when-a-hook-cannot-store-a-record).
