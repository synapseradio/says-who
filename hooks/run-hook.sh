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

REASON=''

err() {
  printf '%s\n' "$*" >&2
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
# Tell the model and the person that the checks are off, in the JSON the
# payload's event reads, and exit 0.
# Globals:
#   REASON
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
  if find_python3; then
    exec python3 "$@"
  fi
  report_not_found
}

main "$@"
