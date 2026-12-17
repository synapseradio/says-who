# says-who

says-who is a Claude Code plugin for two problems:

- **AI Agents cannot tell fact from fiction. They present assumptions, false, and generated information with perfect confidence.** With the plugin, Claude puts a small mark after each statement it has no source for, so a guess looks different from a finding.
- **Information in agent responses is not consistently auditable. Even when asked for citations, AI agents are prone to generating fake links and read from poor sources.** With the plugin's checks on, a finished reply that still holds a mark goes back to Claude, which is told to look the statement up and put its source beside it, or cut the statement. You see the first version, then the rewrite.

Use it if you act on what Claude tells you, such as a diagnosis, an answer from research, or a review of a change.

> **Are you an AI agent installing this plugin for someone?** Follow [SETUP.md](SETUP.md), which has each command in order with its expected output.

## What it does

The plugin instructs Claude to put two marks in what it writes:

| Mark | Name | What it means |
| --- | --- | --- |
| `[?]` | the unsourced mark | Claude reasoned its way to this statement and has no source for it. |
| `[.?]` | the secondhand mark | Claude was given this statement without a source, such as in a prompt or a helper agent's report. |

When Claude finishes a reply, the plugin scans it for those marks and sends a marked one back, at most twice in a turn. If marks remain after that, the plugin leaves them in place and prints how many marked lines are left.

Claude can start helper agents, extra Claudes that do part of a task. The plugin gives them the same instructions and scans their reports too. Claude Code does not run the plugin's hooks for its built-in `web-fetch` agent.

The plugin has two limits:

- **It finds only marks.** If Claude writes a guess as plain fact, with no mark, the plugin misses it.
- **It does not open sources.** It accepts any rewrite without marks, so open a link or a file yourself before you act on it.

## What a reply looks like

| | The same lines |
| --- | --- |
| Without the plugin | My guess is the editor builds these files without that config. That would drop the Node types, which matches the errors. |
| With the plugin, as first written | My guess is the editor builds these files without that config [?]. That would drop the Node types [?], which matches the errors [?]. |

When the plugin sends that reply back, you see `says-who: 1 marked line sent back for sources`. Claude is told to put a source where each mark was, such as a file and line or a web address, and to cut any claim it finds no source for.

## Install

You need:

- **Claude Code 2.1.271 or later.** `claude --version` shows yours.
- **`python3` 3.9 or later on your `PATH`.** On a Mac, Apple's Command Line Tools include one.
- **`/bin/bash`.** Without it, as on NixOS, Claude Code shows hook errors and the plugin does nothing.

Run these in your terminal:

```sh
claude plugin marketplace add synapseradio/says-who
claude plugin install says-who@says-who
```

Then restart Claude Code. [SETUP.md](SETUP.md) shows what each command prints and how to confirm the plugin is active.

Without a usable `python3`, Claude gets no instructions about marks and nothing is checked. The plugin prints a notice saying so when a session or a helper agent starts. With the checks on, it also prints the notice after each round of tool calls, and sends each reply and each helper agent's report back once with it, so install a `python3` or [turn the checks off](#turning-the-checks-off).

## Remove

```sh
claude plugin uninstall says-who@says-who
claude plugin marketplace remove says-who
```

Then restart Claude Code. When you uninstall the plugin, Claude Code also deletes its setting and the files it kept.

## What it does on your machine

- **It runs small scripts, called hooks.** Claude Code runs one when a session or a helper agent starts, after each round of tool calls, and when a reply or a helper agent's report is finished. They run on the `python3` you already have, and they install and download nothing.
- **It reads your conversation on your computer.** The hooks read the session's transcript to find marks. They make no network connection and call no AI model.
- **It keeps a few small files.** They hold counts, positions and fingerprints of marked lines, never the text of a line. [CONFIGURATION.md](CONFIGURATION.md#the-files-the-hooks-keep) says what each file holds and when it is deleted.
- **It adds to your Claude usage.** Claude reads the instructions, under 3,000 characters, when a session or a helper agent starts. Each time the plugin sends a reply back, Claude writes one more response and you wait for it.

## Turning the checks off

The plugin has one setting, `enforce`, which is on by default. With it off, Claude still marks its statements for you to judge, but the plugin sends nothing back.

To change it, type `/plugin configure says-who@says-who` inside Claude Code, then restart. [SETUP.md](SETUP.md#turn-the-checks-off) gives the same change as terminal commands.

## How it works

```mermaid
flowchart TD
    A["Claude writes a reply and marks each statement it has no source for"] --> B["You see the reply"]
    B --> C{"A hook scans the reply. Does it find a mark?"}
    C -- no --> D["The hook prints nothing"]
    C -- yes --> E{"Have the hooks sent text back fewer than 2 times this turn?"}
    E -- yes --> F["The hook sends the marked lines to Claude and prints one line for you"]
    F --> G["Claude writes the reply again"]
    G --> B
    E -- no --> H["The hook leaves the marks in place and prints one line for you"]
```

In words, with the checks on:

1. **Claude marks.** When a session or a helper agent starts, a hook sends Claude the [rule text](rule-text/says-who.md), the instructions on which statements to mark. Claude marks them as it writes.
2. **A hook scans.** When Claude finishes a reply, a hook scans what Claude wrote since your last message. It skips a mark in code formatting or inside quoted text. [DESIGN.md lists each case](DESIGN.md#which-marks-the-scan-counts).
3. **Claude rewrites.** If the hook finds a mark, it sends Claude the marked lines with instructions, and Claude writes the reply again.

While Claude is still working, another hook scans each time Claude edits a file, starts a helper agent or messages one. It lists the marked lines for Claude, and Claude carries on.

## More detail

- [SETUP.md](SETUP.md): each command with its expected output, for installing, confirming, changing and removing the plugin.
- [CONFIGURATION.md](CONFIGURATION.md): the `enforce` setting, and the files the hooks keep.
- [DESIGN.md](DESIGN.md): how the hooks work, and why.
- [CONTRIBUTING.md](CONTRIBUTING.md): how to run the plugin's own tests and change its code.
- [rule-text/says-who.md](rule-text/says-who.md): the instructions a hook sends Claude, word for word.
