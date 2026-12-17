#!/bin/bash
#
# Run a hook script on the python3 already on this machine, or tell the model
# in the event's own JSON that the says-who checks are off. Uses bash builtins
# on the failure path, and installs, downloads and writes nothing.
#
# Stdin is read only where no usable python3 exists, so a found python3 gets
# the payload untouched.

set -euo pipefail

readonly APPLE_PYTHON3="${SAYS_WHO_APPLE_PYTHON3:-/usr/bin/python3}"

readonly LONGEST_JUDGED_BYTES=250000

REASON=''

err() {
  printf '%s\n' "$*" >&2
}

#######################################
# Drop each PATH entry that does not start with a slash, which the shell would
# look up in the folder the session has open. Where none is left, name a folder
# that does not exist, since bash reads an empty PATH as the current folder.
# Globals:
#   PATH
#######################################
keep_absolute_path_entries() {
  local entry kept='' rest="${PATH:-}:"
  while [[ -n "${rest}" ]]; do
    entry="${rest%%:*}"
    rest="${rest#*:}"
    if [[ "${entry}" == /* ]]; then
      kept+="${kept:+:}${entry}"
    fi
  done
  PATH="${kept:-/nonexistent}"
}

#######################################
# Find a python3 that reports version 3.9 or later.
# Globals:
#   APPLE_PYTHON3
#   REASON (set to why none was usable)
# Returns:
#   0 where the python3 on PATH is usable, else 1.
#######################################
find_python3() {
  local found kernel version line major minor
  local -r pattern='^Python ([0-9]+)\.([0-9]+)'

  found="$(command -v python3)" || {
    REASON='no python3 is on PATH'
    return 1
  }

  if [[ "${found}" == "${APPLE_PYTHON3}" ]]; then
    kernel="$(uname -s 2>/dev/null)" || kernel=''
    if [[ "${kernel}" == Darwin ]]; then
      # Apple's python3 is a placeholder that opens an install dialog when run,
      # until the Command Line Tools are installed.
      if ! xcode-select -p >/dev/null 2>&1; then
        REASON="the python3 at ${found} is Apple's placeholder and the Command Line Tools are not installed"
        return 1
      fi
    fi
  fi

  version="$("${found}" --version 2>&1 </dev/null)" || true
  line="${version%%$'\n'*}"
  if [[ "${line}" =~ ${pattern} ]]; then
    major=$((10#${BASH_REMATCH[1]}))
    minor=$((10#${BASH_REMATCH[2]}))
    if ((major > 3 || (major == 3 && minor >= 9))); then
      return 0
    fi
  fi

  REASON="the python3 at ${found} reports '${line}', which is not 3.9 or later"
  return 1
}

#######################################
# Print a string escaped for the inside of a JSON string.
# Arguments:
#   The string.
# Outputs:
#   The escaped string, without a trailing newline.
#######################################
json_escape() {
  local text="$1"
  text="${text//\\/\\\\}"
  text="${text//\"/\\\"}"
  text="${text//$'\n'/\\n}"
  text="${text//$'\r'/\\r}"
  text="${text//$'\t'/\\t}"
  text="${text//[[:cntrl:]]/ }"
  printf '%s' "${text}"
}

#######################################
# Print a string without the ASCII whitespace at its ends. It comes off in
# blocks that double in size and then halve, since bash 3.2 rescans the whole
# run at each character when one pattern strips it.
# Arguments:
#   The string.
# Outputs:
#   The stripped string, without a trailing newline.
#######################################
strip_ascii_whitespace() {
  local LC_ALL=C
  local text="$1" size=1

  while ((size < ${#text})) && [[ "${text:0:size}" != *[![:space:]]* ]]; do
    size=$((size * 2))
  done
  while ((size > 0)); do
    if ((size <= ${#text})) && [[ "${text:0:size}" != *[![:space:]]* ]]; then
      text="${text:size}"
    fi
    size=$((size / 2))
  done

  size=1
  while ((size < ${#text})) && [[ "${text:${#text}-size}" != *[![:space:]]* ]]; do
    size=$((size * 2))
  done
  while ((size > 0)); do
    if ((size <= ${#text})) && [[ "${text:${#text}-size}" != *[![:space:]]* ]]; then
      text="${text:0:${#text}-size}"
    fi
    size=$((size / 2))
  done

  printf '%s' "${text}"
}

#######################################
# Print a string without its leading and trailing whitespace, as the person's
# locale defines it.
# Arguments:
#   The string.
# Outputs:
#   The trimmed string, without a trailing newline.
#######################################
trim() {
  local text
  text="$(strip_ascii_whitespace "$1")"
  text="${text#"${text%%[![:space:]]*}"}"
  text="${text%"${text##*[![:space:]]}"}"
  printf '%s' "${text}"
}

#######################################
# Return 0 where CLAUDE_PLUGIN_OPTION_ENFORCE reads as off: its value, trimmed
# of whitespace and compared without regard to case, is false, 0, no or off.
# Globals:
#   CLAUDE_PLUGIN_OPTION_ENFORCE
# Returns:
#   0 where the option is off, else 1.
#######################################
enforce_is_off() {
  local value
  value="$(trim "${CLAUDE_PLUGIN_OPTION_ENFORCE:-}")"
  case "${value}" in
    [Ff][Aa][Ll][Ss][Ee] | 0 | [Nn][Oo] | [Oo][Ff][Ff]) return 0 ;;
    *) return 1 ;;
  esac
}

#######################################
# Return 0 where the payload may draw silence while the enforce option is off:
# one valid JSON object, or text in braces too long to judge in a hook's time.
# Globals:
#   LONGEST_JUDGED_BYTES
# Arguments:
#   The payload.
# Returns:
#   0 where the payload is accepted, else 1.
#######################################
payload_is_accepted() {
  local payload="$1" folder=. bytes

  bytes="$(
    LC_ALL=C
    printf '%s' "${#payload}"
  )"
  if ((bytes <= LONGEST_JUDGED_BYTES)); then
    if [[ "${BASH_SOURCE[0]}" == */* ]]; then
      folder="${BASH_SOURCE[0]%/*}"
    fi
    # shellcheck source=hooks/json-object.sh
    source "${folder}/json-object.sh"
    json_is_object "$(trim "${payload}")"
    return
  fi
  [[ "${payload}" =~ ^[[:space:]]*\{ && "${payload}" =~ \}[[:space:]]*$ ]]
}

#######################################
# Tell the model and the person that the checks are off, in the JSON the
# payload's event reads, and exit 0. Say nothing, on either stream, for an
# enforcement event while the enforce option is off.
# Globals:
#   REASON
#   CLAUDE_PLUGIN_OPTION_ENFORCE
# Outputs:
#   One line on stderr, and one JSON object on stdout, or nothing on stdout
#   where a stop hook is already active, since a second block would loop.
#   Output forms: https://code.claude.com/docs/en/hooks
# Returns:
#   Does not return.
#######################################
report_not_found() {
  local payload=''
  local event='' active=false text escaped fragment
  local -r event_pattern='"hook_event_name"[[:space:]]*:[[:space:]]*"([A-Za-z]+)"'
  local -r active_pattern='"stop_hook_active"[[:space:]]*:[[:space:]]*true'

  IFS= read -r -d '' payload || true
  if [[ "${payload}" =~ ${event_pattern} ]]; then
    event="${BASH_REMATCH[1]}"
  fi
  if [[ "${payload}" =~ ${active_pattern} ]]; then
    active=true
  fi

  case "${event}" in
    PostToolBatch | PreToolUse | Stop | SubagentStop)
      if enforce_is_off && payload_is_accepted "${payload}"; then
        exit 0
      fi
      ;;
    *) ;;
  esac

  text="the says-who checks are off for this session. They need python3 3.9 or later, and ${REASON}."
  err "${text}"
  escaped="$(json_escape "${text}")"

  case "${event}" in
    SessionStart | SubagentStart | PostToolBatch)
      printf -v fragment '"hookSpecificOutput":{"hookEventName":"%s","additionalContext":"%s"}' \
        "${event}" "${escaped}"
      ;;
    PreToolUse)
      # A block decision on PreToolUse means deny. allow lets the call run,
      # and additionalContext tells the model.
      # https://code.claude.com/docs/en/hooks#pretooluse-decision-control
      printf -v fragment '"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"allow","additionalContext":"%s"}' \
        "${escaped}"
      ;;
    Stop | SubagentStop)
      if [[ "${active}" == true ]]; then
        exit 0
      fi
      printf -v fragment '"decision":"block","reason":"%s"' "${escaped}"
      ;;
    *)
      printf -v fragment '"decision":"block","reason":"%s"' "${escaped}"
      ;;
  esac
  printf '{%s,"systemMessage":"%s"}\n' "${fragment}" "${escaped}"
  exit 0
}

#######################################
# Run the hook script on a usable python3, or report that none exists.
# Arguments:
#   The hook script, then its own arguments.
#######################################
main() {
  keep_absolute_path_entries
  if find_python3; then
    # -I ignores PYTHONPATH and leaves the script's folder off the import path,
    # -S skips sitecustomize and .pth files, and -B writes no bytecode.
    # https://docs.python.org/3/using/cmdline.html
    exec python3 -I -S -B "$@"
  fi
  report_not_found
}

main "$@"
