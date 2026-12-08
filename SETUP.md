# Set up says-who

Install says-who for a person by running the commands below in order. After each command, compare its output with the text given here. If the output differs, stop, and tell the person which step failed and what it printed.

Some steps happen inside the person's Claude Code session, which you cannot type into. Hand those steps to the person.

## 1. Check the requirements

1. Run `claude --version`.

   The output must show `2.1.268` or a later version. If the version is earlier, run `claude update`.

2. Run this command:

   ```sh
   uv --version
   ```

   The output must start with `uv `. If the command is not found, continue: the hooks install uv into the plugin's data directory on their first run, and uv provisions the Python 3.14 the hooks run on, in that directory too. The first run needs the network.

## 2. Install

1. Run this command:

   ```sh
   claude plugin marketplace add synapseradio/says-who
   ```

   The output ends with `Successfully added marketplace: says-who (declared in user settings)`. On a repeat run it says `already on disk`, which is not an error.

   If the clone over SSH fails, run this command instead:

   ```sh
   CLAUDE_CODE_PLUGIN_PREFER_HTTPS=1 claude plugin marketplace add synapseradio/says-who
   ```

2. Run this command:

   ```sh
   claude plugin install says-who@says-who
   ```

   The output ends with `Successfully installed plugin: says-who@says-who (scope: user)`. On a repeat run it says `is already installed`, which is not an error.

## 3. Check the install

1. Run `claude plugin list`.

   The section for `says-who@says-who` contains `Status: ✔ enabled`.

2. Run `claude plugin details says-who@says-who`.

   The output contains `Hooks (6)  SessionStart, SubagentStart, PostToolBatch, PreToolUse, Stop, SubagentStop`.

## 4. Hand over to the person

Tell the person which checks passed, then ask them to:

1. Run `/reload-plugins` in the open session, or restart Claude Code.
2. Run `/hooks`, and look for the says-who hooks in its list.

The commands above write every setting the plugin needs, so edit no settings file by hand.

## Turn it off

Run `claude plugin disable says-who@says-who`. The output ends with `Successfully disabled plugin: says-who (scope: user)`. Then ask the person to reload, as in section 4.
