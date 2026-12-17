# How says-who is built

This page lists which file holds each part of the plugin, what each hook does, and why. Read it before you change a mark, a hook message, or the rule text.

## Overview

A mark is a short token that Claude writes at the end of a clause when it has no source for the claim there. `[?]`, the unsourced mark, is for a claim Claude reasoned its way to. `[.?]`, the secondhand mark, is for a claim it was given without a source.

Each context, a session or a subagent, has its own transcript, and only the Claude writing there has seen its evidence. A person or a calling agent reads just the text Claude hands over, and can tell from a mark that Claude had no source.

So one set of hooks sends Claude the rule text, its instructions on marks, when a context starts, and another scans the text Claude hands out of it.

| Part | Files | What it does | Section |
| --- | --- | --- | --- |
| Marks | `says_who/marks.py` | Holds each mark's token and name | [Which file holds what](#which-file-holds-what) |
| Rule text | `rule-text/says-who.md` | Holds the instructions on when to write a mark and which one | [Which file holds what](#which-file-holds-what) |
| Delivery hooks | `hooks/session-start.py`, `hooks/subagent-start.py`, `says_who/delivery.py` | Send the rule text to Claude in each session and subagent; the second also deletes the subagent's turn record | [Where the hooks run](#where-the-hooks-run) |
| Scan | `says_who/scan.py` | Finds where the turn starts in a transcript, and the marked lines in Claude's text | [Which marks the scan counts](#which-marks-the-scan-counts) |
| Enforcement hooks | `hooks/stop.py`, `hooks/subagent-stop.py`, `hooks/subagent-handback.py`, `hooks/post-tool-batch.py` | Scan the text Claude hands over, then block, deny, or send a notice | [What an enforcement hook does](#what-an-enforcement-hook-does) |
| `enforce` setting | `.claude-plugin/plugin.json`, `says_who/mode.py` | Turns the enforcement hooks on, the default, or off | [The enforce setting, in CONFIGURATION.md](CONFIGURATION.md#the-enforce-setting) |
| Records | `says_who/passes.py`, `says_who/ledger.py`, `says_who/scan.py` | Keep the turn's block count, the lines already sent, and the turn's position in the transcript | [What the hooks read from their records](#what-the-hooks-read-from-their-records) |
| Messages | `says_who/templates.py`, `says_who/messages.py`, `says_who/output.py` | Build the text a hook sends Claude and the line it prints for the person | [The messages](#the-messages) |
| Guard | `hooks/run-hook.sh`, `hooks/json-object.sh` | Runs each hook, or answers for it when it finds no usable `python3` on `PATH` | [The guard](#the-guard) |

## Which file holds what

```mermaid
flowchart LR
    RT["rule-text/says-who.md: the two tokens, and when to write each"]
    MK["says_who/marks.py: each mark's token and name"]
    RT -. "you keep these two in step by hand" .- MK
    RT -- "the delivery hooks send it" --> LAY["Claude decides whether a claim takes a mark, and which"]
    MK -- "tokens" --> SC["says_who/scan.py finds the marked lines"]
    subgraph RES["What a hook sends when it finds a mark"]
        TP["says_who/templates.py: every string the Python hooks send"] --> MS["says_who/messages.py joins the strings and lists the marked lines under each mark"]
        MS --> OUT["says_who/output.py puts Claude's text and the person's line in their fields"]
    end
    MK -- "token and name" --> MS
    SC -- "marked lines" --> MS
```

In words:

- **The two tokens are in two files.** The hooks read them from `says_who/marks.py`. Claude reads them in the rule text, since it opens none of the plugin's files. When you change one file, change the other in the same commit.
- **The rule text covers writing a mark:** whether a claim takes one, which one, and how to cite a source. It is the same with `enforce` on or off.
- **The hook messages cover resolving a mark:** look the claim up, put the source where the mark was, or cut the claim. With `enforce` off, no hook sends them.

To add a mark, change three places: a record in `says_who/marks.py` with a token and a name, the rule text's list of marks and its sort, and `says_who/templates.py` for anything about resolving it.

Nothing reports a difference between the two files. If you add a mark to the rule text alone, the hooks miss it every time. If you add it to `says_who/marks.py` alone, the hooks block Claude over a mark it was never shown.

## Where the hooks run

```mermaid
flowchart LR
    subgraph SESSION["Session"]
        S1["The SessionStart hook sends Claude the rule text"] --> S2["Claude writes and calls tools"]
        S2 --> S3["After a write call, the PostToolBatch hook lists the marked lines for Claude"]
        S3 --> S4["Claude finishes the reply and the person sees it"]
        S4 --> S5["The Stop hook scans the reply"]
    end
    subgraph SUBAGENT["Subagent"]
        A1["The SubagentStart hook sends the subagent the rule text"] --> A2["The subagent writes and calls tools"]
        A2 --> A3["After a write call, the PostToolBatch hook lists the marked lines for the subagent"]
        A3 --> A4["The handback or SubagentStop hook scans the report"]
    end
    S2 -- "Claude starts a subagent; no hook scans the prompt" --> A1
    A4 -- "the subagent reports" --> S2
    S5 -- "the hook sends a marked reply back" --> S2
```

In words:

1. **At the start.** A delivery hook sends the rule text, with `enforce` on or off.
2. **After a write call.** PostToolBatch runs after each batch of tool calls. The hook scans only when the batch holds an `Edit`, `Write`, `NotebookEdit`, `Agent` or `SendMessage` call, since Claude hands text over with those. `Bash` and MCP tools are left out, because their names do not show whether they write.
3. **When Claude starts a subagent.** No hook scans the prompt. The rule text instructs the subagent to put the secondhand mark on a claim it finds there without a source.
4. **When a subagent reports.** The SubagentStop hook blocks a marked report. If the subagent reports through the `SubagentHandback` tool, a PreToolUse hook denies that call instead.
5. **When Claude replies.** Claude Code runs the Stop hook once Claude has finished responding, so the person has already seen the reply when the hook blocks it. The rewrite is a second message.

Claude Code runs the start and stop hooks of its built-in `web-fetch` subagent from managed settings only (<https://code.claude.com/docs/en/hooks#subagentstart>), so the plugin's hooks do not run there.

### Why a hook sends the rule text at both starts

A subagent that starts with a context of its own has not seen what a hook sent to the session. Without the rule text it would write no marks, and the hooks would find nothing.

- **Sessions.** The SessionStart entry in `hooks/hooks.json` has no matcher, so the hook runs for every kind of start. After a compaction drops the rule text, the hook sends it again.
- **Subagents.** The SubagentStart hook runs when a subagent is started and again when it is resumed. Claude Code adds the text again only if the subagent's context has lost it (<https://code.claude.com/docs/en/hooks#subagentstart>).
- **No line for the person.** The delivery hooks send no `systemMessage`, since the person would see the whole rule at every start.

### No hook calls a model

Every hook is a local command. A prompt-type hook on Stop would add a second model call to every reply.

## Which marks the scan counts

Claude sorts a claim by its evidence. The hooks have only the text, and its wording does not show whether Claude had evidence. A check on wording would block sound text and miss a flat claim with no source, so the scan looks for the mark tokens and nothing else.

| Where the mark is | Counted? | Why |
| --- | --- | --- |
| In inline code | no | Claude uses backticks to write about a mark |
| In a fenced code block that is closed | no | Fenced text is code |
| In a block quote | no | The rule text keeps that form for someone else's words |
| Inside quoted text | no | The same |
| Alone between quotation marks | yes, unless the next row applies | A bare mark is nobody's words |
| On a line that has the mark's full name, such as "the unsourced mark", with the token in quotes of its own or straight after the name | no | The line is about the mark. Any other mark on that line still counts |
| Anywhere else | yes | |

Three details settle the edge cases:

- **Code spans.** The scan follows the CommonMark rule within one line: a run of backticks closes at the next run of the same length (<https://spec.commonmark.org/0.31.2/#code-spans>).
- **Double quotes.** The scan pairs them, straight or curly, across the wrapped lines of one paragraph, with up to 600 characters between them. It counts a mark in a longer quotation.
- **Single quotes.** The scan pairs them within one line, because Claude writes an apostrophe with the same character. It allows up to 600 characters between curly ones, and any number between straight ones.

## What an enforcement hook does

Each enforcement hook scans what Claude wrote in one turn. A turn starts when a person, the main session or another subagent sends a message. Tool results, hook feedback and loaded skill text are part of the turn they arrive in.

```mermaid
flowchart TD
    START["Claude Code runs an enforcement hook"] --> EN{"Is enforce on?"}
    EN -- no --> SILENT["The hook prints nothing"]
    EN -- yes --> FOUND{"Does the hook find a marked line to report?"}
    FOUND -- no --> SILENT
    FOUND -- yes --> BATCH{"Is it the PostToolBatch hook?"}
    BATCH -- yes --> STORED{"Can it store its record?"}
    STORED -- no --> SILENT
    STORED -- yes --> NOTICE["It sends Claude MID_TURN_NOTICE, prints one line for the person, and Claude carries on"]
    BATCH -- no --> KEPT{"Can it store a record?"}
    KEPT -- no --> ONCE["The Stop and SubagentStop hooks block once; the handback hook never denies"]
    KEPT -- yes --> CAP{"Have the hooks blocked fewer than 2 times this turn?"}
    CAP -- yes --> BLOCK["It blocks or denies with BLOCK_MESSAGE and prints one line for the person"]
    CAP -- no --> STAND["It prints one line for the person and sends Claude nothing"]
```

In words:

1. **With `enforce` off,** the hook exits before it reads its input or a record.
2. **If it finds no marked line to report,** it prints nothing.
3. **While Claude is still working,** the PostToolBatch hook stores the lines it is about to list, then sends `MID_TURN_NOTICE`. If it cannot store them, it sends nothing, since it would otherwise list the same lines after every batch.
4. **When Claude or a subagent finishes,** the Stop or SubagentStop hook blocks, and the handback hook denies, until they have done so `BLOCK_CAP` times in the turn, which is 2 in `says_who/passes.py`.
5. **After that,** the hook prints one line for the person and sends Claude nothing.

### When a hook cannot store a record

The hooks do the same when Claude Code gives them no data folder and when a write fails:

- **The Stop and SubagentStop hooks** block the first time they run in a turn. When Claude Code runs them again with `stop_hook_active` set, they print one line for the person instead.
- **The handback hook** never denies, because it cannot tell a second call from a first. It prints one line for the person.
- **The PostToolBatch hook** prints nothing.

### Why the hooks block at most twice

Claude can leave a mark in each rewrite, so the hooks need a limit. Claude Code has two of its own, and the hooks stop before either:

| Claude Code's limit | Why the hooks stop first |
| --- | --- |
| After stop hooks have continued a turn eight times in a row, Claude Code overrides the next block and ends the turn. That count starts again from zero each time Claude calls a tool (<https://code.claude.com/docs/en/hooks#stop-input>). | A tool call does not reset the hooks' count, so they stop at two even if Claude looks something up for each rewrite. |
| When a hook denies a handback, Claude Code tells the subagent up to three times to call the tool again. If the hook keeps denying, the subagent ends without delivering its report through that tool (<https://code.claude.com/docs/en/hooks#pretooluse-decision-control>). | The hook denies at most twice, so the subagent delivers its report on the third call at the latest. |

For a subagent, denied handbacks and SubagentStop blocks count together. The hooks start again from zero at these points:

- **In the main session,** when the Stop hook first runs in a turn.
- **In a subagent,** each time it is started, or resumed by a message. `hooks/subagent-start.py` deletes its turn record then.

### The handback hook

In auto mode, a subagent delivers its report by calling the `SubagentHandback` tool, with the report in `tool_input.message`. The SubagentStop hook then gets only the subagent's closing text (<https://code.claude.com/docs/en/hooks#subagentstop>). That tool arrived in Claude Code 2.1.271, which is why the plugin needs that version.

`hooks/subagent-handback.py` is a PreToolUse hook on that tool. It scans the report alone.

### What the hooks read from their records

Each hook run is a separate process, so a hook finds out what earlier ones did by reading their records. [CONFIGURATION.md describes each file](CONFIGURATION.md#the-files-the-hooks-keep). Each hook uses the records to choose which marked lines to leave out:

| Hook | What it reads | What it leaves out |
| --- | --- | --- |
| Stop or SubagentStop, first run in a turn | every message Claude wrote in the turn | a line of an earlier message that the PostToolBatch hook already listed, unless Claude repeats it in the final message |
| Stop or SubagentStop, later runs | the rewritten message alone, since the earlier ones hold the draft it replaces | nothing |
| Handback | the report in the call | nothing |
| PostToolBatch | every message Claude wrote in the turn so far | a line it listed earlier in the session, or that another hook stored in the turn record |

## The messages

`says_who/templates.py` holds every string the Python hooks send. From them the hooks build two messages for Claude:

| Message | When a hook sends it | What Claude is to do |
| --- | --- | --- |
| `BLOCK_MESSAGE` | when the Stop, SubagentStop or handback hook blocks | look each claim up, put its source where the mark was, cut a claim it finds no source for, and send the reply or report again without mentioning the changes |
| `MID_TURN_NOTICE` | when the PostToolBatch hook finds marked lines | state each listed claim with its source in the response that ends the turn, or leave it out |

Each message says what the hook found, lists the marked lines under their mark's token and name, then says what to do. The finding comes first because Claude can take text framed as an out-of-band command for a prompt injection (<https://code.claude.com/docs/en/hooks#add-context-for-claude>).

Follow two rules when you write a string:

- **Name no tool.** Claude's tools differ between machines, so name the act.
- **Give the person a line whenever a hook sends Claude a finding.** Put that line in `systemMessage`, and Claude's text in `reason`, `permissionDecisionReason` or `additionalContext`.

## The guard

Claude Code runs every hook through `hooks/run-hook.sh`, as `hooks/hooks.json` sets out:

```sh
/bin/bash -p "${CLAUDE_PLUGIN_ROOT}/hooks/run-hook.sh" "${CLAUDE_PLUGIN_ROOT}/hooks/<event-file>.py"
```

A session's folder can hold files someone else wrote, so the guard keeps code in that folder from running as part of a hook:

- **`/bin/bash -p`.** The shell is named by its full path, and ignores `BASH_ENV` and shell functions in the environment.
- **`PATH`.** The guard drops every entry that is not an absolute path.
- **`python3 -I -S -B`.** Python ignores its environment variables, leaves the script's folder and site packages off the import path, and writes no bytecode (<https://docs.python.org/3/using/cmdline.html>).

The guard uses a `python3` that reports 3.9 or later. On macOS it runs `/usr/bin/python3` only after it checks for Apple's Command Line Tools, because without them that file opens an install dialog.

When the guard finds no usable `python3`, it answers the event itself and exits 0, so that Claude Code reads its JSON:

| Event | `enforce` on | `enforce` off |
| --- | --- | --- |
| SessionStart, SubagentStart | prints a notice that the checks are off, and why | prints the same notice |
| PostToolBatch | prints the notice | prints nothing |
| PreToolUse on `SubagentHandback` | prints the notice and lets the call through | prints nothing |
| Stop, SubagentStop | blocks once with the notice, then prints nothing while `stop_hook_active` is set | prints nothing |

With `enforce` off, the guard stays silent only when it reads one valid JSON object. For any other input, it answers as it does with `enforce` on. It loads `hooks/json-object.sh` for that check alone. Above 250,000 bytes it checks only that the input opens with `{` and closes with `}`, because a full check would take too long.

[CONTRIBUTING.md](CONTRIBUTING.md) gives the commands that test all of this.
