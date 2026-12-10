# How says-who is built

This page records which file owns each part of the says-who plugin and what each hook pass decides. Read it before you change a mark, a hook message, or the rule text.

## Overview

The rule text and the verification hooks are one unit, and delivery is the half that produces the signal (`hooks/session-start.py`). Each context, a session or a subagent, runs apart from the others: only the writer knows what it saw, and a subagent's turns go to a transcript of its own (`says_who/scan.py`, `batch_transcript`). The hooks, the person, and a calling agent each see only the text that leaves a context, and a mark is how the writer's evidence status travels with that text.

So every context gets the rule text at its start and a check where its text leaves: Stop toward the person, SubagentStop and the handback toward the caller, PostToolBatch after a write. With `enforce` off, the marks alone still show the person which statements are assumptions (README.md, "Two modes").

A mark is a short token written at the end of a clause to say the claim in that clause has no source beside it. `[?]`, the unsourced mark, is for a claim the writer reasoned its way to; `[.?]`, the secondhand mark, is for a claim that arrived without a source.

| Element | Owner files | What it does | Why it exists | Section |
| --- | --- | --- | --- | --- |
| Mark vocabulary | `says_who/marks.py` | Holds each mark's token, label and name as one tuple of records | Every other module reads the marks from here and writes none as a literal | [Who owns what](#who-owns-what) |
| Rule text | `rule-text/says-who.md` | Teaches when to lay a mark and which one, sorting a claim by where its support sits | Only the writer knows what it saw, so only the writer can mark a claim stated flat | [Who owns what](#who-owns-what) |
| Delivery hooks | `hooks/session-start.py`, `hooks/subagent-start.py`, `says_who/delivery.py` | Hand the rule text into each session and subagent as it starts | An agent never taught the marks writes none, and every pass over its text comes back empty | [Where text leaves a context](#where-text-leaves-a-context) |
| Enforcement hooks | `hooks/stop.py`, `hooks/subagent-stop.py`, `hooks/subagent-handback.py`, `hooks/post-tool-batch.py` | Check text where it leaves a context, and block it, deny it, or send a notice | A reader outside the context sees only the text, and a mark is what the text shows of the writer's evidence | [What a pass decides](#what-a-pass-decides) |
| Scan | `says_who/scan.py` | Finds each marked line, and each line naming a mark in words, in the model's own text | Whether a claim rests on evidence never shows in its wording, so the scan reads tokens alone | [What the scan counts as a claim](#what-the-scan-counts-as-a-claim) |
| Messages | `says_who/templates.py`, `says_who/messages.py`, `says_who/output.py` | Tell the model what a pass found and what to do, and show the person one line | They own resolving, so the rule text stays the same whatever `enforce` holds | [The messages](#the-messages) |
| `enforce` setting | `.claude-plugin/plugin.json`, `says_who/mode.py` | Switches the enforcement hooks on, the default, or off | With it off, the marks still show the person which statements are assumptions, and replies come back in one pass | [What a pass decides](#what-a-pass-decides) |
| Turn and batch records | `says_who/passes.py`, `says_who/ledger.py` | Keep a fingerprint of each line sent to the model, and the blocks a turn has drawn | The count stops blocking short of the harness's limits, and the fingerprints keep a line from being sent twice | [The records the passes keep](#the-records-the-passes-keep) |
| Guard | `hooks/run-hook.sh` | Finds a usable `python3` and runs the hook under it, or shapes the hook's output itself | The plugin installs no interpreter, and a hook that fails shows the model nothing | [The guard and its Python](#the-guard-and-its-python) |

## Who owns what

Two files state the marks. `says_who/marks.py` holds them for the hooks, and `rule-text/says-who.md` states the same two tokens in prose, because its reader is a model that receives words in its context window and has no file to open. A hook receives no rule text, so it cannot read the marks from there. The rule text owns laying a mark, and the hook messages own resolving one.

```mermaid
flowchart LR
    RT["Rule text: rule-text/says-who.md states the same two tokens in prose"]
    MK["Mark vocabulary: says_who/marks.py holds each mark's token, label and name"]
    RT -. "kept in step by hand" .- MK
    RT -- "handed over at each start by the delivery hooks" --> LAY["Laying, owned by the rule text: in each session and subagent, the writer decides whether a claim takes a mark, and which"]
    MK -- "tokens to find" --> SC["Scan: says_who/scan.py finds the marked lines"]
    subgraph RES["Resolving, owned by the hook messages"]
        TP["says_who/templates.py: every string a hook sends"] --> MS["says_who/messages.py: assembles the parts and lists each marked line under its mark"]
        MS --> OUT["says_who/output.py: puts the model's text and the person's line in their fields"]
    end
    MK -- "token and name for each listing" --> MS
    SC -- "marked lines" --> MS
```

The diagram shows the two files that state the marks, the hand-kept link between them, and which side owns laying and which owns resolving. In words:

- **Mark vocabulary.** `says_who/marks.py` holds the marks as a tuple of records, each with a token, a label, and a name. Every other module reads that tuple and writes no mark as a literal. The scan reads the tokens it looks for, and each message's listing heads a mark's lines with its token and its name.
- **Kept in step by hand.** The rule text and `says_who/marks.py` both state the two tokens. That duplication is the cost of a reader with no file to open: whoever changes one changes the other in the same change, by reading both, so the rule text teaches exactly the tokens the hooks enforce.
- **Laying.** The rule text owns deciding, while writing, whether a claim takes a mark and which one. It sorts a claim by where its support sits, says how to cite a source, and holds nothing about a mark once it is laid. The delivery hooks hand it into each context.
- **Resolving.** The hook messages own everything the model does about a mark once it is laid: looking each claim up, putting its source where the mark stood, cutting a claim no source backs, and sending the reply again with the cuts unmentioned. No instruction sits in both the rule text and a message, which keeps the rule text the same whatever the `enforce` setting: with enforcement off the model still learns to lay marks, and no message asks it to resolve them.
- **Names.** The rule text asks a writer who refers to a mark to name it in words rather than write the token, so each record's `name` serves two readers. `says_who/scan.py` exempts a line where it calls a mark by its name beside the glyph, and each message's listing heads a mark's lines with its name.

A new mark touches three places. It takes a record in `says_who/marks.py` with a label and a name, and a line in the rule text's sort saying when to lay it. Anything about resolving it goes in `BLOCK_MESSAGE` and `MID_TURN_NOTICE` in `says_who/templates.py`, never in the rule text.

The two files can still drift apart, and both failures are quiet. A mark the rule text teaches and the hooks do not check lets every claim under it leave the session unverified. A mark the hooks block and no rule text mentions corrects a model against something nothing taught it.

## Where text leaves a context

The plugin checks mark tokens in the model's own text, and nothing else: `says_who/scan.py` finds each mark and each line that names a mark in words, and every hook pass acts on what it finds. Each context gets the rule text as it starts and a pass at each point where its text leaves.

```mermaid
flowchart LR
    subgraph SESSION["Session"]
        S1["SessionStart: a delivery hook hands over the rule text, on every source, compaction included"] --> S2["The model writes and calls tools"]
        S2 --> S3["PostToolBatch after a write batch: a notice lists the marked lines; silent after reads"]
        S3 --> S4["Stop: the pass checks the reply before it reaches the person"]
    end
    subgraph SUBAGENT["Subagent"]
        A1["SubagentStart: a delivery hook hands over the rule text"] --> A2["The subagent writes and calls tools"]
        A2 --> A3["PostToolBatch after a write batch: a notice lists the marked lines"]
        A3 --> A4["SubagentHandback or SubagentStop: the pass checks the report before it reaches the caller"]
    end
    S2 -- "spawn: the prompt arrives unscanned, and the secondhand mark covers its claims" --> A1
    A4 -- "report" --> S2
    S4 --> P["The person"]
```

The diagram shows one session and one subagent, each opening with the rule text and checked at each point where its text crosses to another reader. In words:

1. **Start.** At SessionStart and at SubagentStart a delivery hook hands the rule text into the new context, whatever the `enforce` setting.
2. **After a write batch.** The PostToolBatch pass lists each marked line written so far, with its acts. It runs only after a batch holding a write call: an edit, a file write, a spawn, or a message to another agent.
3. **After a read batch.** A batch of reads, searches and commands stays silent, since its claims have not left the agent's hands.
4. **A spawn.** No pass reads a delegate's prompt. The rule text reaches every delegate as it starts, and its secondhand arm covers a claim that arrived in the prompt that spawned it.
5. **Toward the caller.** The SubagentStop pass blocks a report that carries a mark, and a PreToolUse pass on `SubagentHandback` denies a handed-back report that carries one.
6. **Toward the person.** The Stop pass blocks a reply that carries a mark.

### The rule text holds what the page cannot show

The rule text sorts a claim by evidence, never by wording. A claim is sorted by where its support sits: seen this session, arrived with a citation, stated by the user, arrived without a source, and otherwise the unsourced mark. The last arm is the default, so a claim takes the mark because the writer saw no evidence for it, whether or not a word of doubt is on it. Only the writer knows what they saw, so this layer alone holds a claim stated flat.

The hooks hold what a token makes visible. Detecting a claim by word presence would deny sound text and pass a flat claim with no source, because whether a claim rests on evidence is a fact about the writer's session that the page does not show.

### Why delivery runs at both starts

A hook that blocked on marks nothing taught would correct a model against something it never learned, and with enforcement off the rule text is the whole plugin. The passes match literal tokens, so a spawned agent never taught the vocabulary writes no mark, the scan comes back empty, and the pass is inert.

- **Both start events.** `test_the_wiring_delivers_on_session_start_and_subagent_start` in `tests/test_delivery.py` reads `hooks/hooks.json` and fails if delivery is wired to only one of the two starts.
- **Every SessionStart source.** The delivery entry in `hooks/hooks.json` has no matcher, so it runs on every source of a session start, compaction included. Injected context does not outlive a compaction, and each firing restores it, per <https://code.claude.com/docs/en/hooks>.
- **No `systemMessage`.** Delivery is the one output without one: the text is the same at every start, and the whole rule would print into the user's transcript each time. The user reads it in `rule-text/says-who.md`.

`tests/test_delivery.py` copies the plugin's code into a temporary folder beside a sample rule file, runs the real `hooks/session-start.py` and `hooks/subagent-start.py` there, and checks that the part of the file below the divider reaches the model's context, the part above it stays out, and no `systemMessage` is sent.

### No hook calls a model

A prompt-type hook on Stop would read every reply with a second model call, which doubles what a session spends. `test_every_hook_is_a_local_command_and_no_hook_calls_a_model` in `tests/test_delivery.py` pins it.

## What a pass decides

Four enforcement hooks run a pass: `hooks/stop.py`, `hooks/subagent-stop.py`, `hooks/subagent-handback.py`, and `hooks/post-tool-batch.py`. Whether they act depends on the `enforce` setting. The manifest `.claude-plugin/plugin.json` declares it as the one `userConfig` option, a boolean that defaults to on; Claude Code passes it to each hook as `CLAUDE_PLUGIN_OPTION_ENFORCE`, and `says_who/mode.py` reads it. [CONFIGURATION.md gives the `enforce` values and where the record lives](CONFIGURATION.md).

```mermaid
flowchart TD
    START["A pass starts: Stop, SubagentStop, handback, or PostToolBatch after a write batch"] --> EN{"enforce on?"}
    EN -- off --> SILENT["Exit before reading the input or the record, and print nothing"]
    EN -- on --> FOUND{"Marked lines left after the record's skip?"}
    FOUND -- none --> NOTHING["Print nothing; the text goes on"]
    FOUND -- yes --> BATCH{"PostToolBatch pass?"}
    BATCH -- yes --> NOTICE["MID_TURN_NOTICE to the model, one line to the person; the turn goes on"]
    BATCH -- no --> DIR{"State directory writable?"}
    DIR -- no --> ONCE["First pass blocks; a continued pass shows the person one line only; a handback never denies"]
    DIR -- yes --> CAP{"Blocks this turn fewer than BLOCK_CAP (2)?"}
    CAP -- yes --> BLOCK["Block or deny with BLOCK_MESSAGE, plus one line to the person"]
    CAP -- no --> STAND["One line to the person, nothing to the model; the reply stands"]
```

The diagram shows the decisions one enforcement pass makes, in the order it makes them. In words:

1. **`enforce` off.** Each enforcement hook exits before it reads its input or the record, and prints nothing. The delivery hooks still deliver the rule text at every session start and subagent start.
2. **No marked line.** The pass scans the text, leaving out each line the records say was already sent. With no marked line left, it prints nothing.
3. **Mid-turn.** A PostToolBatch pass sends `MID_TURN_NOTICE` and the person's line, and the turn goes on.
4. **No writable state directory.** No count survives a pass, so the cap is one block: the first pass blocks, and any pass the harness reports as continued shows the person one line and sends the model nothing.
5. **A handback without a writable state directory.** The pass cannot count its denials, so it never denies. It allows the report and shows the person one line.
6. **Under the cap.** While the turn holds fewer than `BLOCK_CAP = 2` blocks (`says_who/passes.py`), a Stop or SubagentStop pass blocks, and a handback pass denies, each with `BLOCK_MESSAGE` and one line for the person.
7. **At the cap.** The reply stands, or a handback goes through, the person sees one line, and the model is sent nothing. The output holds `systemMessage` alone, built by `person_only` in `says_who/output.py`.

With no usable `python3`, the guard follows the setting too, as [The guard and its Python](#the-guard-and-its-python) gives.

### Why the cap is two

A mark blocks until the reply holds none: a line still marked in a redone reply goes back with `BLOCK_MESSAGE` again. Two limits in the harness bound that loop, and the cap keeps the plugin inside both.

| Limit | Source | How the cap of two stays inside it |
| --- | --- | --- |
| The harness ends the loop after eight consecutive continuations, overriding the next block and ending the turn; `stop_hook_active` marks a continued pass | <https://code.claude.com/docs/en/hooks> | Two blocks a turn stops well short of eight |
| A subagent whose report is denied is told to call the tool again, up to three times, after which it ends with no report | <https://code.claude.com/docs/en/hooks> | A deny counts as a block in the turn's record, keyed by the subagent's `agent_id`, so a report is delivered on the third call at the latest |

### The handback pass

From Claude Code v2.1.271, a subagent in auto mode delivers its report through a `SubagentHandback` tool call, and the report is the call's `tool_input.message`. `last_assistant_message` at SubagentStop then holds only the subagent's closing text (<https://code.claude.com/docs/en/hooks>).

`hooks/hooks.json` matches `hooks/subagent-handback.py` as a PreToolUse hook on `SubagentHandback`. The pass runs the check of the SubagentStop pass on that message alone, with the same record and the same cap. A finding that blocks at SubagentStop is a `permissionDecision: "deny"` here, with `BLOCK_MESSAGE` as `permissionDecisionReason`.

### The records the passes keep

A block continues the turn, and so does the harness's loop protection, so a record tells each pass how many blocks the turn has drawn and which lines went out. `says_who/passes.py` keeps the turn record in a file of its own beside the batch record: a fingerprint of every line sent to the model since the turn's first pass, and the blocks drawn. The count decides whether a pass blocks or lets the reply stand.

| Pass | Reads | Leaves out |
| --- | --- | --- |
| The first pass of a turn | every message of the turn | each line of an earlier message that the PostToolBatch record holds, since that pass already sent it; every line of the final reply counts, including one an earlier message also carried, so a mark the reply holds still blocks |
| A later pass | only the reply rewritten after the block, since the rest of the turn holds the draft the block asked to rewrite, and a line only that draft carries is one the rewrite already answered | nothing in the rewrite: it sends every line still marked, the lines it sent before included |
| The PostToolBatch pass | the open turn | each line a Stop, SubagentStop or handback pass already sent, so a block's listing is not repeated while the model runs the checks that resolve it; it records each line it sends in the batch record |

## What the scan counts as a claim

`says_who/scan.py` reads only the model's own text. The rule text governs a claim that carries no mark; for a mark on the page, the scan decides whether it stands on a claim.

| Case | Counted as a claim? | Why |
| --- | --- | --- |
| A line that names a mark in words | No: a mention, which no hook reports | A notice continues the turn, and the reply that answers one tends to name the mark again. A glyph in quotes of its own, or straight after its own name, on a line that names the mark, reads as pointing at the mark |
| A mark inside inline code | Never; a span holding a mark alone is a mention and draws no output | A writer puts a mark between backticks to talk about it (README.md, "Good to know"). Every inline code span is blanked from the prose a claim can sit in, whatever it holds |
| A block-quoted line, or quoted text | No, unless the quotes hold a mark alone, which stays a claim | The rule text keeps both forms for words someone else wrote |
| Any other mark in the model's own text | Yes | The hooks hold what a token makes visible |

The scan finds a code span by the CommonMark rule: a run of backticks closes at the next run of the same length on the line (<https://spec.commonmark.org/0.31.2/#code-spans>), so a double-backtick span can hold a single-backtick mark. It follows a double-quoted run across the wrapped lines of one paragraph, up to 600 characters and never past a blank line. A single quote pairs within its line, because it also writes an apostrophe.

## The messages

`says_who/templates.py` holds every string a hook sends to a model, as named parts composed into two messages:

| Message | Sent when |
| --- | --- |
| `BLOCK_MESSAGE` | a Stop, SubagentStop or handback pass blocks on marked lines, on the first pass of a turn and on every later one |
| `MID_TURN_NOTICE` | the PostToolBatch pass finds marked lines in the open turn |

Each message states what the check found, lists each marked line under its mark's token and name, then gives the act. `says_who/messages.py` assembles the parts and fills `{response}` with "reply" for a top-level session and "report" for a subagent.

- `BLOCK_MESSAGE` tells the model to look each claim up, put its source where the mark stood, cut a claim no source backs, and send the reply or report again with every cut and change unmentioned. No check looks at where a marked line sits in the reply.
- `MID_TURN_NOTICE` says the response that ends the turn states each listed claim with its source beside it, or leaves it out.

Two constraints govern every generated string. The output is read by an agent on a machine whose toolset this plugin cannot know, so no generated line names a tool, and every line phrases the act to perform rather than the call to make. Each message gives what it found before what to do, since the harness warns that `additionalContext` framed as an out-of-band command can read as an injection.

`systemMessage` reaches the user alone, so it holds a separate short line, never the model's text. The model's text goes in `reason`, `permissionDecisionReason` or `additionalContext`. Every block, deny and notice carries one line for the user, so the user gets a line whenever the model gets a finding: `PERSON_SENT_BACK`, `PERSON_AT_LIMIT` or `PERSON_MID_TURN` in `says_who/templates.py`, built by `sent_back_line`, `at_limit_line` and `mid_turn_line` in `says_who/messages.py`. The rule delivery carries no `systemMessage`, and the guard's checks-off text goes in both fields.

## The guard and its Python

The hooks run on the `python3` already on the machine, and the code runs on Python 3.9 through 3.14. The floor is 3.9, the version of `/usr/bin/python3` that Apple's Command Line Tools install, so a Mac that has the tools needs nothing added. The plugin installs no interpreter, downloads nothing and writes no file to start a hook, so a hook starts offline on first use. The limit is that the plugin does not choose the interpreter: the hooks run under whichever usable `python3` the `PATH` names, and the test suite covers the two ends of the range, 3.9 and 3.14.

Every command in `hooks/hooks.json` has this form, with the event's own file in place of `<event-file>`:

```sh
bash "${CLAUDE_PLUGIN_ROOT}/hooks/run-hook.sh" "${CLAUDE_PLUGIN_ROOT}/hooks/<event-file>.py"
```

`hooks/run-hook.sh`, the guard, is a short bash file written for bash 3.2, the `/bin/bash` of macOS. It needs no `CLAUDE_PLUGIN_DATA` to start a hook; the hooks still read it to place their state directory, where they keep the `verify-marks` record.

```mermaid
flowchart TD
    G["Guard: hooks/run-hook.sh starts with the event's hook file"] --> P1{"python3 on PATH?"}
    P1 -- no --> NONE
    P1 -- yes --> P2{"python3 --version reports 3.9 or later?"}
    P2 -- no --> NONE
    P2 -- yes --> P3{"Resolves to /usr/bin/python3 on macOS?"}
    P3 -- no --> RUN["Run the hook file under python3, stdin and stdout passed through untouched"]
    P3 -- yes --> P4{"xcode-select -p exits 0?"}
    P4 -- yes --> RUN
    P4 -- no --> NONE["No usable python3: read hook_event_name from the payload"]
    NONE --> OUT["Exit 0, print one line on stderr, and print on stdout the JSON the event expects"]
```

The diagram shows how the guard decides whether a `python3` is usable, and what it does when none is. In words:

1. **On `PATH`.** The guard looks for `python3` on `PATH`.
2. **Version.** That `python3` is usable only if `python3 --version` reports 3.9 or later.
3. **Command Line Tools.** On macOS, a `python3` resolving to `/usr/bin/python3` is usable only if `xcode-select -p` exits 0.
4. **The macOS placeholder.** Without Apple's Command Line Tools, `/usr/bin/python3` is a placeholder that opens an "install the developer tools" dialog when run, and step 3 keeps the guard from ever running it.
5. **Run.** With a usable `python3`, the guard runs the hook file under it, with stdin and stdout passed through untouched.
6. **None usable.** No `python3` on `PATH`, one older than 3.9, or the macOS placeholder leaves no Python code to shape the output, so the guard shapes it.
7. **Exit 0.** A non-zero exit shows the user a hook error and the model nothing (<https://code.claude.com/docs/en/hooks>). So the guard reads `hook_event_name`, exits 0, and prints one line on stderr and the JSON its event expects on stdout.

The guard's text says the checks are off, and names python3 3.9 and the reason; `systemMessage` carries the same text. Each event gets its own form, and `tests/test_run_hook.py` holds each one:

| Event | Output with no usable `python3` |
| --- | --- |
| SessionStart, SubagentStart, PostToolBatch | `hookSpecificOutput` with `hookEventName` and `additionalContext` |
| PreToolUse, matched on `SubagentHandback` | the same, plus `permissionDecision` `"allow"`, so the handback goes through |
| Stop, SubagentStop | a block with `reason`; nothing once `stop_hook_active` is true, so the notice, sent once, does not loop to the harness's cap |
| Any other event, or a payload whose event cannot be read | a block with `reason` |
| PostToolBatch, PreToolUse, Stop, SubagentStop with `enforce` off | nothing on either stream, where the payload is one valid JSON object |

## Independence from every other plugin

`says-who` installs and works alone, which is why it ships its own rule text. It assumes no sibling plugin is installed, imports nothing from one, constructs no path into a home directory, a marketplace cache, or another plugin root, and changes no behavior depending on whether one is present.

Two plugins registering the same start event is no collision: the harness merges hook arrays across plugins, each injects its own context, and neither orders the other.

## Testing

The suites pin delivery and hook wiring (`tests/test_delivery.py`), the guard (`tests/test_run_hook.py`), the 3.9 floor by parsing every shipped module at Python 3.9 (`tests/test_python_floor.py`), the `enforce` setting (`tests/test_mode.py`), the passes (`tests/test_verify_marks.py`, `tests/test_later_passes.py`, `tests/test_turn_boundary.py`, `tests/test_scan_resume.py`), and the record (`tests/test_ledger_content.py`, `tests/test_ledger_location.py`). [CONTRIBUTING.md gives every command](CONTRIBUTING.md), for the suites and for checking an installed copy by hand.
