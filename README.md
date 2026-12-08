# says-who

says-who gives you replies from Claude Code where you can see what Claude checked and what it is still guessing. Each statement Claude has not checked carries a small mark, and before a reply reaches you, Claude checks the statement, cuts it, or moves it to the top where you meet it first.

It suits anyone who acts on what Claude tells them: a diagnosis, an answer from research, a review of a change.

> **An AI agent installing this plugin for someone?** Follow [SETUP.md](SETUP.md). It gives each command with its expected output, and names the steps to hand to the person.

## What you get

- **Sources beside findings.** A statement Claude checked comes with where it found the answer, such as the file and line it read.
- **Guesses in plain sight.** A statement Claude has not confirmed carries a mark, so you can tell a guess from a finding.
- **Open questions up front.** Whatever Claude could not settle sits at the top of the reply, ahead of everything else.
- **Your decisions stay yours.** A choice only you can make comes to you as a question.
- **Helpers held to the same standard.** Claude can hand part of a task to a helper agent, a second Claude it starts. Each helper gets the same instructions, and its report is checked before it comes back, whether the helper ends with a closing message or hands the report back through Claude Code's handback tool.

## What a reply looks like

| | The same lines |
| --- | --- |
| Without the plugin | My guess is the editor builds these files without that config. That would drop the Node types, which matches the errors. |
| With the plugin, before checking | The editor builds these files without that config [?]. That drops the Node types [?], which matches the errors [?]. |

Claude then works through the marks. A statement it confirms gets its source beside it. A statement it cannot confirm is narrowed to what it found, or cut.

## The marks

| Mark | What it tells you | What happens to it |
| --- | --- | --- |
| `[?]` | Claude has no source for this statement. | Claude looks for one. |
| `[.?]` | Claude got this from someone else, such as a tool, a person, or a helper agent, without a source. | Claude checks it. |
| `[^?]` | This is a decision for whoever handed Claude the task. | Claude asks you, or a helper agent passes it to the Claude that started it. |
| `[!?]` | Only a person can make this decision. | It reaches you as a question. |

## How it works

Claude receives a short set of instructions at the start of every session and every helper agent. Before a reply reaches you, the plugin reads it. While the reply still holds a mark, it goes back to Claude with each line to fix. A mark Claude cannot clear may stay, at the top of the reply. Between steps of a task, Claude is reminded of each unchecked statement before it builds on one.

The checks run on your computer, read the session's conversation there, and call no AI model. To show each line only once, the plugin keeps a fingerprint of each line it has shown, never the text. [CONFIGURATION.md](CONFIGURATION.md) says where that record lives.

## Good to know

- **Checking takes extra time.** A reply can go back up to two times in a turn, and each rewrite is one more response from Claude. After the second, the plugin shows its findings to you and to Claude without sending the reply back.
- **A mark in code formatting is no claim.** When Claude writes a mark between backticks to talk about it, or right after the mark's name, the hooks leave the line alone.
- **The check reads marks only.** It cannot see a guess written as plain fact or in words such as "probably"; the instructions ask Claude to mark those, and no check backs that up.
- **It runs on the Python already on your computer.** The hooks need a `python3` of version 3.9 or later on your `PATH`, and the plugin installs and downloads nothing. A Mac has one once Apple's Command Line Tools are installed; without them, the Mac counts as having none. Where no usable `python3` is found, the plugin runs without instructions or checks and tells you so.

## Install

The plugin needs Claude Code 2.1.268 or later.

```sh
claude plugin marketplace add synapseradio/says-who
claude plugin install says-who@says-who
```

The first command adds this repository as a source of plugins, called a marketplace, named `says-who`. The second installs the plugin from it. Then run `/reload-plugins` in an open session, or restart Claude Code.

If the first command fails with an SSH error, run it again as:

```sh
CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1 claude plugin marketplace add synapseradio/says-who
```

## Turn it off

```sh
claude plugin disable says-who@says-who
```

Then reload, as after installing. `claude plugin enable says-who@says-who` turns the plugin back on, and `claude plugin uninstall says-who@says-who` removes it.

## More detail

- [DESIGN.md](DESIGN.md): how the checks work and why.
- [CONFIGURATION.md](CONFIGURATION.md): where the plugin keeps its record, and the setting that moves it.
- [rule-text/says-who.md](rule-text/says-who.md): the instructions Claude receives, word for word.
