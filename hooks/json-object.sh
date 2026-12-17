# shellcheck shell=bash
#
# Judge whether a string is one valid JSON object, on bash builtins alone.

#######################################
# Return 0 where the string is one valid JSON object.
#
# One regular expression checks every token and which token may follow which.
# What it cannot see is nesting: which bracket closes which, and whether a
# comma sits in an array or an object. For that the text is cut down to its
# brackets, commas and colons, then walked in short windows, since bash 3.2
# copies or rescans the whole string on each expansion.
# Arguments:
#   The string, already trimmed.
# Returns:
#   0 where the string is a JSON object, else 1.
#######################################
json_is_object() {
  local LC_ALL=C
  local text="$1"
  local -r backslash=$'\\'
  local -r delete=$'\177'
  local -r space='[[:space:]]*'
  local -r hex='[0-9a-fA-F]'
  local -r string='"([^"[:cntrl:]'"${backslash}"']|'"${delete}"'|'"${backslash}${backslash}"'(["'"${backslash}"'/bfnrt]|u'"${hex}"'{4}))*"'
  local -r scalar='-?(0|[1-9][0-9]*)(\.[0-9]+)?([eE][+-]?[0-9]+)?|true|false|null'
  local -r key="${string}${space}:${space}"
  local -r openers="(\\[${space}|\\{${space}${key})*"
  local -r value="(${string}|${scalar}|\\[${space}\\]|\\{${space}\\})"
  local -r closers="(${space}[]}])*"
  local -r items="^((${key})?${openers}${value}${closers}${space},${space})+\$"

  # The added comma lets one repeated group cover the last item too.
  if [[ "${text}" != '{'*'}' || ! "${text}," =~ ${items} ]]; then
    return 1
  fi

  # Split at the quotes and keep the parts outside strings. A part that ends in
  # an odd number of backslashes ends at an escaped quote.
  local -a parts outside
  local part tail place=outside count=0
  IFS='"' read -r -d '' -a parts <<<"${text}" || true
  for part in "${parts[@]}"; do
    case "${place}:${part}" in
      outside:*)
        outside[count++]="${part}"
        place=inside
        ;;
      *"${backslash}")
        tail="${part##*[!"${backslash}"]}"
        if ((${#tail} % 2 == 0)); then
          place=outside
        fi
        ;;
      *) place=outside ;;
    esac
  done

  # Split at whitespace and at each character a number, true, false or null
  # holds, then join on nothing, which leaves only brackets, commas and colons.
  local -r fillers=$' \t\n\v\f''+-.0123456789Eaeflnrstu'
  local IFS=' '
  text="${outside[*]}"
  IFS="${fillers}" read -r -d '' -a parts <<<"${text}" || true
  IFS=''
  text="${parts[*]}"

  # `expected` holds the closers still owed, innermost first. `deeper` holds
  # the rest of them in blocks, so a deep nest is not copied at each bracket.
  local -a deeper
  local window run held='' expected='' blocks=0
  while IFS= read -r -n 128 window; do
    window="${held}${window}"
    held=''
    if [[ "${window}" == *, ]]; then
      window="${window%,}"
      held=','
    fi
    # A comma before a colon separates members, so it becomes a semicolon.
    window="${window//,:/;}"
    window="${window//:/}"
    window="${window//\[\]/}"
    window="${window//\{\}/}"

    while [[ -n "${window}" ]]; do
      case "${window}" in
        '['*)
          expected="]${expected}"
          window="${window:1}"
          ;;
        '{'*)
          expected="}${expected}"
          window="${window:1}"
          ;;
        ','*)
          if [[ "${expected}" != ']'* ]]; then
            return 1
          fi
          window="${window#"${window%%[!,]*}"}"
          ;;
        ';'*)
          if [[ "${expected}" != '}'* ]]; then
            return 1
          fi
          window="${window#"${window%%[!;]*}"}"
          ;;
        *)
          run="${window%%[!]\}]*}"
          if ((${#expected} <= ${#run} && blocks > 0)); then
            expected+="${deeper[--blocks]}"
          fi
          if [[ "${expected}" != "${run}"* ]]; then
            return 1
          fi
          expected="${expected:${#run}}"
          window="${window:${#run}}"
          ;;
      esac
    done

    if ((${#expected} > 512)); then
      deeper[blocks++]="${expected:256}"
      expected="${expected:0:256}"
    fi
  done <<<"${text}"

  [[ -z "${expected}" ]]
}
