# says-who

says-who is a Claude Code plugin for two problems:

- **AI Agents cannot tell fact from fiction. They present assumptions, false, and generated information with perfect confidence.** With the plugin, Claude puts a small mark after each statement it has no source for, so a guess looks different from a finding.
- **Information in agent responses are not consistently auditable. Even when asked for citations, AI agents are prone to generating fake links and read from poor sources.** With the plugin's checks on, a reply that still holds a mark goes back to Claude before it reaches you. Claude then looks the statement up and puts its source beside it, or cuts the statement.

It suits anyone who acts on what Claude tells them: a diagnosis, an answer from research, a review of a change.

> **An AI agent installing this plugin for someone?** Follow [SETUP.md](SETUP.md). It gives each command in order with its expected output.

## What a reply looks like

| | The same lines |
| --- | --- |
| Without the plugin | My guess is the editor builds these files without that config. That would drop the Node types, which matches the errors. |
| With the plugin, as first written | The editor builds these files without that config [?]. That drops the Node types [?], which matches the errors [?]. |

The rewritten reply puts a source, such as a file and line, where each mark stood, or cuts the statement. A statement no source backs is cut from the reply.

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
    C -- yes --> D["Hook blocks the reply and sends the marked lines back"]
    D --> F["3. Resolve: Claude looks each claim up and sends the whole reply again, each mark replaced by a source or the claim cut"]
    F --> B
    C -- no --> G["Hook shows the user one line and sends Claude nothing, and the reply stands"]
    G --> E
```

The diagram shows the loop between the hooks and Claude, bounded by the block limit. In words:

1. **Lay.** At the start of every session and every helper agent, Claude receives the rule text, [rule-text/says-who.md](rule-text/says-who.md). It teaches which statements take a mark and which mark. Claude marks statements as it writes.
2. **Detect.** When a reply or a helper's report ends, a hook scans it for marks. Mid-turn, after Claude edits a file, starts a helper or sends a message, a hook lists the marked lines without blocking.
3. **Resolve.** A hook sends a marked reply back, and Claude puts a source where each mark stood or cuts the claim. After 2 blocks in a turn the reply stands. You see one line each time. [Each step, in DESIGN.md](DESIGN.md#what-a-pass-decides).

The checks run on your computer, read the session's conversation there, and call no AI model. The plugin keeps a fingerprint of each line it has sent, never the text. [DESIGN.md, "The records the passes keep"](DESIGN.md#the-records-the-passes-keep) says what the record is for, and [CONFIGURATION.md](CONFIGURATION.md) says where it lives.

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
- **A mark in code formatting is no claim.** The hooks skip a mark Claude talks about, in backticks or after its name. [DESIGN.md, "What the scan counts as a claim"](DESIGN.md#what-the-scan-counts-as-a-claim) gives each case.
- **The check reads marks only.** A guess written as plain fact rests on the rule text alone. [DESIGN.md, "The rule text holds what the page cannot show"](DESIGN.md#the-rule-text-holds-what-the-page-cannot-show) says why.
- **It runs on the Python already on your computer.** It needs `python3` 3.9 or later on your `PATH`, which a Mac has once Apple's Command Line Tools are installed; without one, it runs with no rule text or checks and tells you so.

## Install

The plugin needs Claude Code 2.1.268 or later. [SETUP.md](SETUP.md) gives the install as numbered steps, with each command, its expected output, how to confirm the plugin is active, and how to turn `enforce` off or the plugin off.

## More detail

- [DESIGN.md](DESIGN.md): how the checks work and why.
- [CONFIGURATION.md](CONFIGURATION.md): the `enforce` setting, and where the plugin keeps its record.
- [rule-text/says-who.md](rule-text/says-who.md): the instructions Claude receives, word for word.
