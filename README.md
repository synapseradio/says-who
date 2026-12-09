# says-who

says-who is a Claude Code plugin for two problems:

- **You cannot tell which of Claude's statements are assumptions.** With the plugin, Claude puts a small mark after each statement it has no source for, so a guess looks different from a finding.
- **You want replies whose statements carry their sources.** With the plugin's checks on, a reply that still holds a mark goes back to Claude before it reaches you. Claude then finds the source and puts it beside the statement, narrows the statement to what the source backs, or removes it.

It suits anyone who acts on what Claude tells them: a diagnosis, an answer from research, a review of a change.

> **An AI agent installing this plugin for someone?** Follow [SETUP.md](SETUP.md). It gives each command in order with its expected output.

## What a reply looks like

| | The same lines |
| --- | --- |
| Without the plugin | My guess is the editor builds these files without that config. That would drop the Node types, which matches the errors. |
| With the plugin, as first written | The editor builds these files without that config [?]. That drops the Node types [?], which matches the errors [?]. |

The rewritten reply puts a source, such as a file and line, where each mark stood, or narrows or removes the statement. A statement Claude could not check by any route stays marked at the top of the reply, with the routes it tried, so you meet it first.

## The marks

| Mark | Name | What it tells you |
| --- | --- | --- |
| `[?]` | the unsourced mark | Claude reasoned its way to this statement and has no source for it. |
| `[.?]` | the secondhand mark | The statement reached Claude without a source, such as from a prompt or a helper agent's report. |

A helper agent is a second Claude that Claude starts to do part of a task. Each one gets the same instructions and the same checks.

## How it works

The plugin works in three phases: Claude lays marks while it writes, the plugin's hooks detect them, and Claude resolves them while the hooks check again.

```mermaid
flowchart TD
    A["1. Lay: Claude writes a reply and marks each unsourced statement"] --> B{"2. Detect: hooks scan the reply. Is a mark unsettled?"}
    B -- no --> E["Reply reaches the reader"]
    B -- yes --> C{"Fewer than 2 blocks this turn?"}
    C -- yes --> D["Hook blocks the reply and sends how to resolve each mark"]
    D --> F["3. Resolve: Claude rewrites the whole reply, each mark replaced by a source, a narrower statement, or a removal"]
    F --> B
    C -- no --> G["Hook sends its findings as a notice that does not block, and the reply stands"]
    G --> E
```

The diagram shows the loop between the hooks and Claude, bounded by the block limit. In words:

1. **Lay.** At the start of every session and every helper agent, Claude receives the rule text, [rule-text/says-who.md](rule-text/says-who.md). It teaches which statements take a mark and which mark. Claude marks statements as it writes.
2. **Detect.** When Claude finishes a reply, or a helper agent finishes its report, a hook scans it for marks. Mid-turn, after a batch of tool calls that edits a file, starts a helper, or sends a message, a hook lists the marked lines written so far without blocking.
3. **Resolve.** A hook that finds a mark blocks the reply and sends Claude the marked lines with what to do about each: check the claim, then give the line its source, narrow it, or remove it. Claude's next response is the whole reply again. The hooks check that response, and the loop repeats until every mark is settled or the turn has drawn 2 blocks. A mark is settled when it is gone, or when the rewritten reply opens on it because every route to its source failed. After the second block, the hook sends its findings as a notice and the reply stands.

The checks run on your computer, read the session's conversation there, and call no AI model. To show each line only once, the plugin keeps a fingerprint of each line it has shown, never the text. [CONFIGURATION.md](CONFIGURATION.md) says where that record lives.

## Two modes

The `enforce` setting, on by default, chooses whether the hooks act on the marks.

```mermaid
flowchart LR
    S["Session or helper agent starts"] --> R["Rule text delivered: Claude marks unsourced statements"]
    R --> Q{"enforce setting"}
    Q -- "on (default)" --> ON["Hooks block a reply that carries a mark and send how to resolve it"]
    Q -- off --> OFF["No hook reads or acts on marks; they stay in the reply for you to see"]
```

The diagram shows that the rule text reaches Claude in both modes, and only the hooks' part changes. In words:

| `enforce` | Claude marks statements | Hooks block and send how to resolve |
| --- | --- | --- |
| on (default) | yes | yes |
| off | yes | no |

With `enforce` off you still see which statements are assumptions, and the replies come back in one pass. [SETUP.md](SETUP.md#turn-enforcement-off) gives the commands to turn it off, and [CONFIGURATION.md](CONFIGURATION.md) describes the setting.

## Good to know

- **Checking takes extra time.** With `enforce` on, a reply can go back up to two times in a turn, and each rewrite is one more response from Claude.
- **A mark in code formatting is no claim.** When Claude writes a mark between backticks to talk about it, or right after the mark's name, the hooks leave the line alone.
- **The check reads marks only.** It cannot see a guess written as plain fact or in words such as "probably". The rule text asks Claude to mark those, and no check backs that up.
- **It runs on the Python already on your computer.** The hooks need a `python3` of version 3.9 or later on your `PATH`, and the plugin installs and downloads nothing. A Mac has one once Apple's Command Line Tools are installed; without them, the Mac counts as having none. Where no usable `python3` is found, the plugin runs without rule text or checks and tells you so.

## Install

The plugin needs Claude Code 2.1.268 or later. [SETUP.md](SETUP.md) gives the install as numbered steps, with each command, its expected output, how to confirm the plugin is active, and how to turn `enforce` off or the plugin off.

## More detail

- [DESIGN.md](DESIGN.md): how the checks work and why.
- [CONFIGURATION.md](CONFIGURATION.md): the `enforce` setting, and where the plugin keeps its record.
- [rule-text/says-who.md](rule-text/says-who.md): the instructions Claude receives, word for word.
