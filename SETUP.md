# Set up says-who

Follow these steps to install, confirm, change or remove says-who. They are written for an AI agent doing this for a person, and a person can follow them too.

Run the commands in order, and compare each output with the text given under it. If the output differs, stop, and tell the person which step failed and what the command printed.

In a person's own terminal, Claude Code shortens its messages: `Successfully installed plugin` appears as `Installed plugin`, and the other messages that start with `Successfully` change the same way.

An agent cannot restart the person's session, so ask the person to restart Claude Code wherever a step calls for it.

## 1. Check the requirements

1. Run `claude --version`.

   The output shows `2.1.271` or a later version. If the version is earlier, run `claude update`.

2. Run `ls /bin/bash`.

   The output is `/bin/bash`. Every hook starts with that program. If it is missing, as on NixOS, stop and tell the person that Claude Code cannot run the plugin's hooks on this system.

3. Run `command -v python3`.

   The output is the path of a `python3`. If the path is `/usr/bin/python3` on macOS, run `xcode-select -p` next, which must exit 0. If it fails, skip step 4: without Apple's Command Line Tools, running that `python3` opens an install dialog on the person's screen.

4. Run `python3 --version`.

   The output shows `Python 3.9` or a later version.

If step 3 or 4 fails, tell the person and ask whether to continue. The plugin still installs, but Claude gets no instructions about marks and nothing is checked. [Read in the README what the person sees in that case](README.md#install). The fix is a `python3` of 3.9 or later on the `PATH`, or on a Mac, Apple's Command Line Tools.

## 2. Install

1. Run this command:

   ```sh
   claude plugin marketplace add synapseradio/says-who
   ```

   The output contains `Successfully added marketplace: says-who`. On a repeat run it contains `already on disk`, which is not an error.

   If the clone over SSH fails, run this command instead:

   ```sh
   CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1 claude plugin marketplace add synapseradio/says-who
   ```

2. Run this command:

   ```sh
   claude plugin install says-who@says-who
   ```

   The output contains `Successfully installed plugin: says-who@says-who (scope: user)`. On a repeat run it contains `is already installed`, which is not an error.

   A line about one `userConfig` option that is not yet set can follow. It refers to `enforce`, which stays on until someone sets it.

If the person wants the marks without the checks, add `--config enforce=false` to the second command.

## 3. Confirm the plugin is active

1. Run `claude plugin list`.

   The entry for `says-who@says-who` contains `Status: ✔ enabled`.

2. Run `claude plugin details says-who@says-who`.

   The output contains `Hooks (6)`, followed by `SessionStart, SubagentStart, PostToolBatch, PreToolUse, Stop, SubagentStop`.

3. Tell the person which steps passed, and ask them to restart Claude Code. Claude Code runs the plugin's hooks from the next session on.

These commands write every setting the plugin needs, so leave the settings files alone.

## Turn the checks off

With `enforce` off, Claude still marks its statements, and no hook sends anything back. [CONFIGURATION.md](CONFIGURATION.md#the-enforce-setting) describes the setting.

A person can type `/plugin configure says-who@says-who` inside Claude Code, change the value, and restart. An agent runs these commands instead:

1. Run `claude plugin uninstall says-who@says-who`.

   The output contains `Successfully uninstalled plugin: says-who (scope: user)`.

2. Run `claude plugin install says-who@says-who --config enforce=false`.

   The output contains `Successfully installed plugin: says-who@says-who (scope: user)`.

3. Ask the person to restart Claude Code.

To turn the checks on again, follow the same steps with `--config enforce=true`.

## Turn the whole plugin off for a while

1. Run `claude plugin disable says-who@says-who`.

   The output contains `Successfully disabled plugin: says-who (scope: user)`.

2. Ask the person to restart Claude Code.

To turn it back on, run `claude plugin enable says-who@says-who`, then ask for another restart.

## Remove the plugin

1. Run `claude plugin uninstall says-who@says-who`.

   The output contains `Successfully uninstalled plugin: says-who (scope: user)`. Claude Code also deletes the `enforce` setting and the files the plugin kept.

2. Run `claude plugin marketplace remove says-who`.

   The output contains `Successfully removed marketplace: says-who`.

3. Ask the person to restart Claude Code.
