# Where the mark vocabulary lives

This note records the decisions about ownership: which artifact owns the list
of epistemic marks, which owns what a mark means, which owns what to do about
one, and what this plugin is allowed to reach for. Read it before changing a
mark, adding one, or removing one.

## The problem

An epistemic mark is a short token written at the end of a clause to say the
claim in that clause is not yet known. `[?]` says no source is on file. Two
artifacts have to agree about which tokens exist:

- Hooks scan finished text for marks and block the reply until each one
  resolves. They recognize marks.
- Rule text delivered into the session tells a model which mark to write and
  what each one obliges. It teaches marks.

This plugin ships both. The hooks recognize marks, `rule-text/says-who.md`
teaches them, and `hooks/session-start.py` and `hooks/subagent-start.py` deliver that
file at session start and at subagent start. The two stay separate files, so they can drift apart.
Two failures follow, and both are quiet. A mark the rule text teaches and the
hooks do not check lets every claim under it leave the session unverified. A
mark the hooks block and no rule text mentions corrects a model against
something nothing taught it.

Someone could falsify the problem by finding a check that fails when one side
gains or loses a mark: a shared import, a generator, a test, a lint rule.

## Options

**Stand still.** Both sides keep stating the vocabulary independently. This
costs nothing on the day the tokens agree. It leaves both quiet failures in
place.

**Make the rule text the source and have the hooks read it.** The vocabulary
would be stated once, in the artifact a model actually reads. A hook receives
no rule text, so it would have to open the shipped file and parse prose
written for a model. That prose gives each mark's meaning and carries neither
a label nor an act, so the hooks would still need a second statement of both,
and a rewording of the prose would change what they enforce.

**Make the plugin the source and have the rule text cite it.** The vocabulary
would be stated once, in a data file the hooks load and the rule text points
at. Rule text reaches a model as words in a context window, with nothing to
follow and no file to open, so a citation there would leave the model unable
to learn what the marks are.

**Make the plugin the source and let the rule text restate.** The plugin
holds one machine-readable statement of the vocabulary. Rule text goes on
teaching the marks in prose, because its reader needs the meaning on the
page. Whoever changes one side changes the other in the same change.

## The choice

The fourth option holds. `says_who/marks.py` carries the vocabulary as
a tuple of records, each with a token, a label, a name, and the two acts that
close the mark. Every other module reads that tuple and writes no mark as a
literal. The message builders branch on nothing: they look each detected
mark's act up on its own record, so a reply carrying one mark reads one
instruction.

The rule asks a writer who refers to a mark to name it in words rather than
write the token, so each record's `name` serves one reader: `scan.py` exempts
a line from the scan where it calls a mark by its name beside the glyph, which
is how a reply can document the vocabulary without blocking on itself. No
message prints a name.

The hooks enforce the vocabulary, which settles the ownership question: the
plugin owns it. The rule text ships beside it as prose, and
`hooks/session-start.py` and `hooks/subagent-start.py` deliver it, so the enforced vocabulary is readable
and checkable from here without reaching into anything outside the plugin.

`tests/test_delivery.py` covers delivery. It copies the plugin's code into a
temp folder beside a sample rule file, runs the real `hooks/session-start.py`
and `hooks/subagent-start.py` there, and checks three outcomes: the part of the file below the divider
reaches the model's context, the part above it stays out, and no
`systemMessage` is sent, so the user's transcript never prints the rule text.
The test needs no path from anyone and takes no setting.

**What it buys.** A change to delivery turns into a red test. The check runs
identically for everyone, since there is no configuration for an installation
to get wrong or leave unset.

**What it sacrifices.** The duplication survives. The rule text and
`says_who/marks.py` both state the four tokens, and whoever changes one
changes the other in the same change, by reading both.

## The division of labour

The rule owns meaning. The plugin owns the act. A gloss says what a mark
means; an instruction says what to do about one. A sentence stating a mark's
meaning in both places is a defect, because the two are then free to move
apart and only one of them reaches a reader who can act.

The rule keeps what each mark means, how to sort a claim and cite it,
holding a step until its mark resolves, trying every route before a mark is
written, and every act on a mark that arrives in a delegate's report or a
prompt, since no pass reads those. The messages own the act on a mark a
check found in the agent's own text. No instruction sits in both.

A record therefore carries no gloss. It carries a per-mark instruction in two
forms: `resolve` for the case where this pass can settle the mark, `carry` for
the case where it cannot and the mark travels in the report instead. A block
message holds one act per mark, emitted only for a mark the pass actually
found.

Every group an agent reads carries its act, including the notice's groups:
a surviving mark is listed under its carry act. A bare list reports the state and leaves the agent
with nothing to do about it. Each output states what it found, then what to
do now, in plain terms rather than as an out-of-band command, since the
harness warns that `additionalContext` framed that way can read as an
injection. Every output reaches the model, and every output but the rule
delivery carries the same text as a `systemMessage` that shows it to the user
too, so no output informs the user alone and every group, a second pass's
included, states the act for the agent.

One constraint governs every generated string. The output is read by an agent
on a machine whose toolset this plugin cannot know, so no generated line names
a tool, and every line phrases the act to perform rather than the call to
make.

## What the hooks read

The plugin checks mark tokens in the model's own text, and nothing else.
`says_who/scan.py` finds each mark and each line that names a mark in
words, and every hook pass acts on what it finds. The rule text governs a
claim that carries no mark. Detecting a claim by word presence would deny
sound text and pass a flat claim with no source, because whether a claim
rests on evidence is a fact about the writer's session, and the page does not
show it.

### Where each case is held

**The rule text sorts by evidence, never by wording.** A claim is sorted by
where its support sits: seen this session, arrived with a citation, stated by
the user, arrived without a source, a decision for someone else, and
otherwise the unsourced mark. The last arm is the default, so a claim takes
the mark because the writer saw no evidence for it, whether or not a word of
doubt is on it. Only the writer knows what they saw, which is why this layer
alone holds a claim stated flat. The rule text also says that only the four
tokens carry a claim's status, that a sentence resting on a marked claim
takes the mark, and that a step resting on a marked claim waits for the
check.

**The hooks hold what a token makes visible.** The Stop and SubagentStop
passes block on a mark, a PreToolUse pass on `SubagentHandback` denies a
subagent's handed-back report that carries one, and the PostToolBatch pass hands a mark back
mid-turn with its act, only after a batch holding a write call (an edit, a file
write, a spawn, or a message to another agent). A batch of reads, searches and
commands stays silent, since the claim has not left the agent's hands. Inside a delegate (the payload carries an `agent_id`)
that pass gives a relaying mark its carry act, as SubagentStop does, since a
delegate reaches its caller only through its report. No pass reads a
delegate's prompt. A marked claim in a prompt is how the rule asks an
unchecked observation to travel, and an unmarked one is the rule text's: it
reaches every delegate as it starts, and its secondhand arm names the prompt
that spawned the delegate.

**No hook calls a model.** A prompt-type hook on Stop would read every reply
with a second model call, which doubles what a session spends.
`test_every_hook_is_a_local_command_and_no_hook_calls_a_model` in
`tests/test_delivery.py` pins it.

### Decisions

**A line naming a mark in words is a mention.** It is not a claim under the
mark, and no hook reports it, since a notice continues the turn and the
reply that answers one tends to name the mark again. A glyph in quotes of its own, or straight after its own name, on a line that
names the mark, reads as pointing at the mark.

**A mark in code formatting is never a claim.** Every inline code span is
blanked from the prose a claim can sit in, whatever it holds. A span follows
the CommonMark rule: a run of backticks closes at the next run of the same
length on the line (<https://spec.commonmark.org/0.31.2/#code-spans>), so a
double-backtick span can hold a single-backtick mark. A span holding a mark
alone is a mention of that mark, and draws no output.

**A mark blocks until the reply opens on it.** A mark may stand after its
pass, because the check it waits on can be out of reach, and the block
message tells the writer to open the reply on it. The loop ends when the reply does
that or resolves the mark. The only other end is the harness's own: after
eight consecutive continuations it overrides the next block and ends the turn
(<https://code.claude.com/docs/en/hooks>). No hook output prevents that
override, so a block cannot be the only way a finding reaches the model.
`BLOCK_CAP = 2` in `says_who/passes.py` is the most blocks one turn draws,
well short of the override. Once a turn holds that many, a Stop,
SubagentStop or handback pass that would block returns the same findings as
`additionalContext`, with a `systemMessage` mirror, and never blocks again
that turn. Where no state directory can be written, no count survives a pass,
so the cap is one block: the first pass blocks, and any pass the harness
reports as continued sends its findings as context.

**A quotation holds no claim.** A block-quoted line and quoted text are
skipped by the mark scan, since the rule text keeps both forms for words
someone else wrote. Quotes around a mark alone still leave
it a claim. A double-quoted run is followed across the
wrapped lines of one paragraph, up to 600 characters and never past a blank
line; a single quote pairs within its line, because it also writes an
apostrophe.

## What a handback pass checks

From Claude Code v2.1.271, a subagent in auto mode delivers its report
through a `SubagentHandback` tool call, and the report is the call's
`tool_input.message`. `last_assistant_message` at SubagentStop then holds
only the subagent's closing text
(<https://code.claude.com/docs/en/hooks>). `hooks/hooks.json` matches
`hooks/subagent-handback.py` as a PreToolUse hook on `SubagentHandback`, and
the pass runs the delegate check of the SubagentStop pass on that message
alone, with the same record and the same cap.

- A finding that blocks at SubagentStop is a `permissionDecision: "deny"`
  here, with the SubagentStop block's message as the reason. Claude Code
  tells the subagent its report was not delivered and to call the tool
  again, up to three times, after which the subagent ends with no report.
- A relaying mark does not deny. Its line travels as `additionalContext`
  on the PreToolUse output, as it does at SubagentStop.
- A deny counts as a block in the turn's record, keyed by the subagent's
  `agent_id`. At the cap the pass allows the handback and carries the
  findings as context, so a report is delivered on the third call at the
  latest. The cap of two keeps every report inside the limit of three.
- Without a state directory that can be written, a handback pass cannot count
  its denials, so it never denies. It allows the report and carries the
  findings as context.

## What a SubagentStop hook can hand back

Nothing a `SubagentStop` hook returns reaches the parent session. The hook
addresses the delegate; the delegate's own report is what carries an item to
the caller. Injecting context into the caller after a delegate returns would
need a `PostToolUse` hook on the `Agent` tool, which this plugin does not use.

The delegate's relay listing travels as `hookSpecificOutput.additionalContext`
with `hookEventName` set to `"SubagentStop"`, not as a block, since a block
would stall a delegate on a question it cannot answer. Like every output, it
also carries the same text as a `systemMessage`, which shows it to the user
and reaches no one else.

`additionalContext` continues the subagent, and it travels the same loop
protections a block does: the `stop_hook_active` input and the harness's cap
of eight consecutive continuations, per
<https://code.claude.com/docs/en/hooks>. Re-sending the listing every pass is
a loop, wasteful for all eight, so a record decides what a later pass sends.

`says_who/passes.py` keeps that record per turn, in a file of its own beside the
batch record: a fingerprint of every line it sent the model since the turn's
first pass. A later pass sends each line once. A line already in the record
returns nothing, and a line first written after a block, or in a turn another
plugin's Stop hook continued, still goes out, since `stop_hook_active` says
only that some hook continued the turn. Where no record can be kept, every
pass sends every line until the harness's cap ends the turn. Silence matters
here beyond cost, since each restart writes a new last message, and the last
message is the report the caller receives.

What a later pass blocks on follows from the same record. A mark already sent
back for its check may stand, if the reply opens on it, as the block
message asks. The check wants every line still marked ahead of every line
that carries no mark, so the carry acts put the question's options after the
marked lines.

A second pass also reads only the reply rewritten after the block. The rest
of the turn still holds the draft the block asked to rewrite, and a line only
that draft carries is one the rewrite already answered.

A first pass reads every message of the turn, and leaves out each line of an
earlier message that the PostToolBatch record holds, since that pass already
sent the model the line. Every line of the final reply counts, including one
an earlier message also carried, so a mark the reply holds still blocks. A
line of an earlier message that the PostToolBatch pass never sent is checked
as before.

The skip runs both ways. The PostToolBatch pass reads the turn record and
leaves out each line a Stop, SubagentStop or handback pass already sent, so a
block's listing is not repeated by the next batch while the model runs the
checks that resolve it. The batch record format stays as it is, and the pass
still records each line it sends there.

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
It still follows the contract that every output reaches the model. A non-zero
exit shows the user a hook error and the model nothing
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

`tests/test_run_hook.py` holds each form.

## Why delivery runs on both start events

Enforcement on its own would correct a model against something nothing taught
it, so the teaching ships with it. `rule-text/says-who.md` holds the
rule text, and `hooks/session-start.py` and `hooks/subagent-start.py` hand it over at every start. It is
the one output with no `systemMessage`: the text is the same at every start,
and a mirror would print the whole rule into the user's transcript each time.
The user reads it in `rule-text/says-who.md`.

On `SessionStart` the delivery entry in `hooks/hooks.json` has no matcher, so
it runs on every source of a session start, compaction included. Injected
context does not outlive a compaction, and each firing restores it, per
<https://code.claude.com/docs/en/hooks>.

It runs on `SubagentStart` too, and that half is not a courtesy. The
verification pass matches literal tokens, so a spawned agent that was never
taught the vocabulary writes no mark, the scan comes back empty, and the pass
is inert. Teaching is what produces the signal enforcement exists to find.
`test_the_wiring_delivers_on_session_start_and_subagent_start` in
`tests/test_delivery.py` reads `hooks/hooks.json` and fails if delivery is
wired to only one of the two starts.

## Independence from every other plugin

`says-who` installs and works alone. It assumes no sibling plugin is
installed, imports nothing from one, constructs no path into a home
directory, a marketplace cache, or another plugin root, and changes no
behavior depending on whether one is present.

This constraint is the reason the plugin ships its own rule text at all. Were
a rule corpus elsewhere allowed to carry the stem, delivery would be someone
else's job and this plugin would enforce a vocabulary it does not own.

Two plugins registering the same start event independently is the correct end
state, not a collision: the harness merges hook arrays across plugins, each
injects its own context, and neither orders the other.

**What it buys.** The plugin installs and works on a machine that has never
seen a rule corpus. There is no install order, no optional dependency, and no
behavior that differs between two machines because of what else is on them.

**What it sacrifices.** This plugin ships and maintains its own copy of a rule
written in the corpus prose form. The two can drift, and whoever changes one
reads the other. `tests/test_delivery.py` checks delivery with a sample file.

## What this leaves to whoever changes the plugin

`says_who/marks.py` holds the tokens the hooks enforce, and
`rule-text/says-who.md` names the same four marks. Whoever changes
either side changes the other in the same change, so the rule text teaches
exactly the tokens the hooks enforce. The rule text's wording and structure
are otherwise free.

A new mark takes a label, two instructions, and a place inside or outside
`RELAYING`. `RELAYING` is the set a delegate's Stop and PostToolBatch passes leave
standing for the report rather than resolving in place; a label nobody placed reads as
non-relaying by default and strands a delegate on a question only someone
above it can answer. The caller's mark and the standing question are two
tokens because a caller receiving one token for both "my caller can settle
this" and "a person must" could not tell the two apart.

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
prints nothing and exits 0.
