# How says-who is built

This note records which artifact owns each part of the plugin's behavior: the
list of marks, laying a mark, resolving one, and the setting that switches
enforcement. Read it before changing a mark, a hook message, or the rule
text.

## The problem

An epistemic mark is a short token written at the end of a clause to say the
claim in that clause has no source beside it. `[?]`, the unsourced mark, is
for a claim the model reasoned its way to; `[.?]`, the secondhand mark, is for
a claim that arrived without a source. Two artifacts have to agree about
which tokens exist:

- Hooks scan finished text for marks and block the reply until each one
  resolves. They recognize marks.
- Rule text delivered into the session tells a model when to write a mark
  and which one. It teaches marks.

This plugin ships both. The hooks recognize marks, `rule-text/says-who.md`
teaches them, and `hooks/session-start.py` and `hooks/subagent-start.py`
deliver that file at session start and at subagent start. The two stay
separate files, so they can drift apart. Two failures follow, and both are
quiet. A mark the rule text teaches and the hooks do not check lets every
claim under it leave the session unverified. A mark the hooks block and no
rule text mentions corrects a model against something nothing taught it.

## Where the vocabulary lives

`says_who/marks.py` carries the vocabulary as a tuple of records, each with a
token, a label, a name, and two acts: `resolve`, which checks the marked
claim, and `carry`, for a claim whose check is out of reach and whose line
stands. Every other module reads that tuple and writes no mark as a literal.

The rule text restates the two tokens in prose, because its reader is a
model that receives words in a context window, with no file to open. A hook
receives no rule text, so it cannot read the vocabulary from there. The
duplication is the cost: the rule text and `says_who/marks.py` both state the
two tokens, and whoever changes one changes the other in the same change, by
reading both.

The rule text asks a writer who refers to a mark to name it in words rather
than write the token, so each record's `name` serves two readers: `scan.py`
exempts a line from the scan where it calls a mark by its name beside the
glyph, and each message's listing heads a mark's lines with its token and its
name.

## Laying and resolving

The rule text owns laying: deciding, while writing, whether a claim takes a
mark and which one. It sorts a claim by where its support sits, says how to
cite a source, and holds nothing about a mark once it is laid.

The hook messages own resolving: everything the model does about a mark
after it is laid. That covers holding a step that rests on a marked claim,
checking the claim, the form a checked line takes, reaching a source by every
route before a mark stands, where a mark that stands goes, and what to say
about a claim removed. No instruction sits in both.

The split keeps the rule text the same whatever the `enforce` setting. With
enforcement off, the model still learns to lay marks, and no message asks it
to resolve them.

## The messages

`says_who/templates.py` holds every string a hook sends to a model, as named
parts composed into five messages:

| Message | Sent when |
| --- | --- |
| `FIRST_BLOCK` | a Stop, SubagentStop or handback pass blocks on marks for the first time in a turn |
| `LATER_BLOCK` | a later pass finds lines it already sent back still marked, and the reply does not open on them |
| `LATER_BLOCK_WITH_NEW_LINES` | as `LATER_BLOCK`, and the rewrite also holds marked lines not listed before |
| `BLOCK_LIMIT_NOTICE` | a pass would block, but the turn has drawn `BLOCK_CAP` blocks |
| `MID_TURN_NOTICE` | the PostToolBatch pass finds marked lines in the open turn |

Each message states what the check found, lists each marked line under its
mark's token and name, then gives the acts. It carries the `resolve` act and
the `carry` act of each mark it lists, and only of those, so a reply holding
one mark reads no instruction about the other. `says_who/messages.py`
assembles the parts and fills `{response}` with "reply" for a top-level
session and "report" for a subagent.

A blocking message tells the model that its next response is the whole
earlier reply or report again, with each mark replaced by its source, the
claim narrowed to what the source backs, or the claim removed with every
sentence resting on it. A claim whose every route to a source failed stays
marked at the top of the response, followed by the routes tried.

One constraint governs every generated string. The output is read by an agent
on a machine whose toolset this plugin cannot know, so no generated line names
a tool, and every line phrases the act to perform rather than the call to
make. Each message opens on what it found before what to do, since the
harness warns that `additionalContext` framed as an out-of-band command can
read as an injection. Every output but the rule delivery carries the same
text as a `systemMessage`, which shows it to the user too.

## The enforce setting

The manifest `.claude-plugin/plugin.json` declares one `userConfig` option,
`enforce`, a boolean that defaults to on. Claude Code passes it to each hook
as `CLAUDE_PLUGIN_OPTION_ENFORCE`, and `says_who/mode.py` reads it.
[CONFIGURATION.md](CONFIGURATION.md) gives the values that turn it off.

- On: the enforcement hooks scan, block and notify as this note describes.
- Off: the delivery hooks still deliver the rule text at every session start
  and subagent start. Each of the four enforcement hooks, `hooks/stop.py`,
  `hooks/subagent-stop.py`, `hooks/subagent-handback.py` and
  `hooks/post-tool-batch.py`, exits before it reads its input or the record,
  and prints nothing.

The guard follows the setting too: with enforcement off and no usable
`python3`, it stays silent on an enforcement event whose payload is one valid
JSON object.

## What the hooks read

The plugin checks mark tokens in the model's own text, and nothing else.
`says_who/scan.py` finds each mark and each line that names a mark in words,
and every hook pass acts on what it finds. The rule text governs a claim that
carries no mark. Detecting a claim by word presence would deny sound text and
pass a flat claim with no source, because whether a claim rests on evidence
is a fact about the writer's session, and the page does not show it.

### Where each case is held

**The rule text sorts by evidence, never by wording.** A claim is sorted by
where its support sits: seen this session, arrived with a citation, stated by
the user, arrived without a source, and otherwise the unsourced mark. The
last arm is the default, so a claim takes the mark because the writer saw no
evidence for it, whether or not a word of doubt is on it. Only the writer
knows what they saw, which is why this layer alone holds a claim stated flat.

**The hooks hold what a token makes visible.** The Stop and SubagentStop
passes block on a mark, a PreToolUse pass on `SubagentHandback` denies a
subagent's handed-back report that carries one, and the PostToolBatch pass
lists a marked line mid-turn with its acts, only after a batch holding a
write call (an edit, a file write, a spawn, or a message to another agent).
A batch of reads, searches and commands stays silent, since the claim has not
left the agent's hands. No pass reads a delegate's prompt: the rule text
reaches every delegate as it starts, and its secondhand arm covers a claim
that arrived in the prompt that spawned it.

**No hook calls a model.** A prompt-type hook on Stop would read every reply
with a second model call, which doubles what a session spends.
`test_every_hook_is_a_local_command_and_no_hook_calls_a_model` in
`tests/test_delivery.py` pins it.

### Decisions

**A line naming a mark in words is a mention.** It is not a claim under the
mark, and no hook reports it, since a notice continues the turn and the
reply that answers one tends to name the mark again. A glyph in quotes of its
own, or straight after its own name, on a line that names the mark, reads as
pointing at the mark.

**A mark in code formatting is never a claim.** Every inline code span is
blanked from the prose a claim can sit in, whatever it holds. A span follows
the CommonMark rule: a run of backticks closes at the next run of the same
length on the line (<https://spec.commonmark.org/0.31.2/#code-spans>), so a
double-backtick span can hold a single-backtick mark. A span holding a mark
alone is a mention of that mark, and draws no output.

**A mark blocks until the reply opens on it.** A mark may stand after its
pass, because the check it waits on can be out of reach, and the block
message tells the writer to open the reply on it. The loop ends when the
reply does that or resolves the mark. The only other end is the harness's
own: after eight consecutive continuations it overrides the next block and
ends the turn (<https://code.claude.com/docs/en/hooks>). No hook output
prevents that override, so a block cannot be the only way a finding reaches
the model. `BLOCK_CAP = 2` in `says_who/passes.py` is the most blocks one
turn draws, well short of the override. Once a turn holds that many, a Stop,
SubagentStop or handback pass that would block returns the same findings as
`additionalContext` under `BLOCK_LIMIT_NOTICE`, with a `systemMessage`
mirror, and never blocks again that turn. Where no state directory can be
written, no count survives a pass, so the cap is one block: the first pass
blocks, and any pass the harness reports as continued sends its findings as
context.

**A quotation holds no claim.** A block-quoted line and quoted text are
skipped by the mark scan, since the rule text keeps both forms for words
someone else wrote. Quotes around a mark alone still leave it a claim. A
double-quoted run is followed across the wrapped lines of one paragraph, up
to 600 characters and never past a blank line; a single quote pairs within
its line, because it also writes an apostrophe.

## What a handback pass checks

From Claude Code v2.1.271, a subagent in auto mode delivers its report
through a `SubagentHandback` tool call, and the report is the call's
`tool_input.message`. `last_assistant_message` at SubagentStop then holds
only the subagent's closing text
(<https://code.claude.com/docs/en/hooks>). `hooks/hooks.json` matches
`hooks/subagent-handback.py` as a PreToolUse hook on `SubagentHandback`, and
the pass runs the check of the SubagentStop pass on that message alone, with
the same record and the same cap.

- A finding that blocks at SubagentStop is a `permissionDecision: "deny"`
  here, with the same message as the reason. Claude Code tells the subagent
  its report was not delivered and to call the tool again, up to three
  times, after which the subagent ends with no report.
- A deny counts as a block in the turn's record, keyed by the subagent's
  `agent_id`. At the cap the pass allows the handback and carries the
  findings as context, so a report is delivered on the third call at the
  latest. The cap of two keeps every report inside the limit of three.
- Without a state directory that can be written, a handback pass cannot count
  its denials, so it never denies. It allows the report and carries the
  findings as context.

## The record a later pass reads

A block continues the turn, and so does the harness's loop protection: the
`stop_hook_active` input and its cap of eight consecutive continuations, per
<https://code.claude.com/docs/en/hooks>. Re-sending every line on every pass
would repeat the same listing, so a record decides what a later pass sends.

`says_who/passes.py` keeps that record per turn, in a file of its own beside
the batch record: a fingerprint of every line it sent the model since the
turn's first pass, and the blocks drawn. A later pass sends each line once. A
line first written after a block, or in a turn another plugin's Stop hook
continued, still goes out, since `stop_hook_active` says only that some hook
continued the turn. Where no record can be kept, every pass sends every line.

A later pass blocks on a line it already sent only where the rewritten reply
does not open on that line. The check wants every line still marked ahead of
every line that carries no mark.

A second pass also reads only the reply rewritten after the block. The rest
of the turn still holds the draft the block asked to rewrite, and a line only
that draft carries is one the rewrite already answered.

A first pass reads every message of the turn, and leaves out each line of an
earlier message that the PostToolBatch record holds, since that pass already
sent the model the line. Every line of the final reply counts, including one
an earlier message also carried, so a mark the reply holds still blocks.

The skip runs both ways. The PostToolBatch pass reads the turn record and
leaves out each line a Stop, SubagentStop or handback pass already sent, so a
block's listing is not repeated by the next batch while the model runs the
checks that resolve it. The pass records each line it sends in the batch
record.

## The guard and the Python it runs on

The hooks run on the `python3` already on the machine, and the code runs on
Python 3.9 through 3.14. The floor is 3.9, the version of `/usr/bin/python3`
that Apple's Command Line Tools install, so a Mac that has the tools needs
nothing added. The plugin installs no interpreter, downloads nothing and
writes no file to start a hook, so a hook starts offline on first use. The
limit is that the plugin does not choose the interpreter: the hooks run under
whichever usable `python3` the `PATH` names, and the test suite covers the
two ends of the range, 3.9 and 3.14.

Every command in `hooks/hooks.json` has this form, with the event's own file
in place of `<event-file>`:

```sh
bash "${CLAUDE_PLUGIN_ROOT}/hooks/run-hook.sh" "${CLAUDE_PLUGIN_ROOT}/hooks/<event-file>.py"
```

`hooks/run-hook.sh`, the guard, is a short bash file written for bash 3.2,
the `/bin/bash` of macOS. It looks for a usable `python3` and runs the hook
file under it, with stdin and stdout passed through untouched. A `python3` is
usable when:

- the `python3` on `PATH` reports 3.9 or later from `python3 --version`.
- where it resolves to `/usr/bin/python3` on macOS, `xcode-select -p` exits 0.
  On a Mac without Apple's Command Line Tools, `/usr/bin/python3` is a
  placeholder that opens an "install the developer tools" dialog when run, and
  this rule keeps the guard from ever running it.

The guard needs no `CLAUDE_PLUGIN_DATA` to start a hook. The hooks still read
it to place their state directory, where they keep the `verify-marks` record.

## What the guard hands back when there is no usable python3

A machine with none (no `python3` on `PATH`, one older than 3.9, or the macOS
case above) leaves no Python code to shape the output, so the guard shapes it.
A non-zero exit shows the user a hook error and the model nothing
(<https://code.claude.com/docs/en/hooks>), so the guard reads
`hook_event_name` from the payload, exits 0, prints one line on stderr, and
prints on stdout the JSON its event expects. The text says the checks are off,
and names python3 3.9 and the reason. `systemMessage` carries the same text.

- SessionStart, SubagentStart and PostToolBatch carry it as
  `hookSpecificOutput` with `hookEventName` and `additionalContext`.
- PreToolUse, matched on `SubagentHandback`, carries the same and adds
  `permissionDecision` `"allow"`, so the handback goes through.
- Stop and SubagentStop block with `reason`, and say nothing once
  `stop_hook_active` is true, so the notice sent once does not loop to the
  harness's cap.
- Any other event, and a payload whose event cannot be read, blocks with
  `reason`.
- With `enforce` off, PostToolBatch, PreToolUse, Stop and SubagentStop print
  nothing on either stream where the payload is one valid JSON object.

`tests/test_run_hook.py` holds each form.

## Why delivery runs on both start events

A hook that blocked on marks nothing taught would correct a model against
something it never learned, and with enforcement off the rule text is the
whole plugin. `rule-text/says-who.md` holds the rule text, and
`hooks/session-start.py` and `hooks/subagent-start.py` hand it over at every
start, whatever the `enforce` setting. It is the one output with no
`systemMessage`: the text is the same at every start, and a mirror would
print the whole rule into the user's transcript each time. The user reads it
in `rule-text/says-who.md`.

`tests/test_delivery.py` covers delivery. It copies the plugin's code into a
temp folder beside a sample rule file, runs the real `hooks/session-start.py`
and `hooks/subagent-start.py` there, and checks that the part of the file
below the divider reaches the model's context, the part above it stays out,
and no `systemMessage` is sent.

On `SessionStart` the delivery entry in `hooks/hooks.json` has no matcher, so
it runs on every source of a session start, compaction included. Injected
context does not outlive a compaction, and each firing restores it, per
<https://code.claude.com/docs/en/hooks>.

It runs on `SubagentStart` too. The verification pass matches literal tokens,
so a spawned agent that was never taught the vocabulary writes no mark, the
scan comes back empty, and the pass is inert.
`test_the_wiring_delivers_on_session_start_and_subagent_start` in
`tests/test_delivery.py` reads `hooks/hooks.json` and fails if delivery is
wired to only one of the two starts.

## Independence from every other plugin

`says-who` installs and works alone. It assumes no sibling plugin is
installed, imports nothing from one, constructs no path into a home
directory, a marketplace cache, or another plugin root, and changes no
behavior depending on whether one is present. This is why the plugin ships
its own rule text.

Two plugins registering the same start event is no collision: the harness
merges hook arrays across plugins, each injects its own context, and neither
orders the other.

## What this leaves to whoever changes the plugin

`says_who/marks.py` holds the tokens the hooks enforce, and
`rule-text/says-who.md` names the same two marks. Whoever changes either side
changes the other in the same change, so the rule text teaches exactly the
tokens the hooks enforce.

A new mark takes a record in `says_who/marks.py` with a label, a name, and
its `resolve` and `carry` acts as templates in `says_who/templates.py`, and a
line in the rule text's sort saying when to lay it. Anything about resolving
it goes in the templates, not the rule text.

## Testing

From the plugin directory, with uv, a development tool the plugin's hooks never
use:

```sh
uv run --no-project --python 3.9 python -m unittest discover -s tests -q
uv run --no-project --python 3.14 python -m unittest discover -s tests -q
```

`mise run check` runs lint, type check, then the suite under both versions.
To run one file, add `-p '<file>'` after `-s tests`.

The tests need only the standard library and read nothing outside the plugin.
`tests/test_python_floor.py` parses every shipped module at Python 3.9, and
`tests/test_run_hook.py` tests the guard.

To check an installed copy without a session, feed each hook its input by
hand. `PLUGIN_DIR` is the `installPath` from `claude plugin list --json`, or
`readFromFolder` where that key is present.

```sh
printf '%s' '{"hook_event_name":"SessionStart"}' | bash "PLUGIN_DIR/hooks/run-hook.sh" "PLUGIN_DIR/hooks/session-start.py"
```

prints JSON that starts
`{"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "<!-- rule: says-who -->`.

```sh
printf '%s' '{"stop_hook_active":false,"last_assistant_message":"Nobody else calls it [?]."}' | bash "PLUGIN_DIR/hooks/run-hook.sh" "PLUGIN_DIR/hooks/stop.py"
```

prints JSON that starts `{"decision": "block"`. With the mark removed, it
prints nothing and exits 0. With `CLAUDE_PLUGIN_OPTION_ENFORCE=false` set, it
prints nothing either way.
