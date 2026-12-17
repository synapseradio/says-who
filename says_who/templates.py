"""Every string a hook sends to a model or shows the user.

A message is a tuple of its parts in the order they are sent, named for the
situation that sends it: BLOCK_MESSAGE and MID_TURN_NOTICE. The parts of one
message are joined by PART_BREAK. A part is a template, and each placeholder
is named for what fills it:

- `{response}`: TOP_LEVEL_RESPONSE or SUBAGENT_RESPONSE
- `{token}`, `{mark_name}`: a mark's token and its name
- `{marked_line}`: one marked line
- `{marked_lines}`: the MARKED_LINE of each line under one mark, joined by LINE_BREAK
- `{mark_listings}`: one MARK_LISTING per mark

The PERSON strings are the one line a hook shows the user, where `{count}` is
the number of marked lines a pass found, `{lines}` is PERSON_ONE_LINE or
PERSON_MANY_LINES, and `{cap}` is the turn's block limit.
"""

PART_BREAK = "\n\n"
LINE_BREAK = "\n"

TOP_LEVEL_RESPONSE = "reply"
SUBAGENT_RESPONSE = "report"

MARK_LISTING = "{token}, {mark_name}:\n{marked_lines}"
MARKED_LINE = "- {marked_line}"

MARK_LISTINGS = "{mark_listings}"

PERSON_ONE_LINE = "line"
PERSON_MANY_LINES = "lines"
PERSON_SENT_BACK = "says-who: {count} marked {lines} sent back for sources"
PERSON_UNSOURCED = "says-who: {count} marked {lines} left unsourced"
PERSON_AT_LIMIT = "says-who: {count} marked {lines} left unsourced after {cap} redos"
PERSON_MID_TURN = "says-who: {count} marked {lines} noted mid-turn"

BLOCK_FOUND = (
    'These lines of the {response} end on a mark, so each states a claim with no source beside it:'
)
BLOCK_LOOK_UP = (
    'Look each claim up and put its source where the mark stood: a path with\n'
    'its line, a URL, or the command that shows it. A lookup that fails\n'
    'closes only the route it took, so try another. For a line under the\n'
    'secondhand mark, ask whoever stated the claim for its source, where you\n'
    'can still reach them.'
)
BLOCK_SEND_AGAIN = (
    'Cut a claim no source backs. Add a claim only with its source beside it.\n'
    'Then send the {response} again, with every cut and change left\n'
    'unmentioned.'
)
BLOCK_MESSAGE = (
    BLOCK_FOUND,
    MARK_LISTINGS,
    BLOCK_LOOK_UP,
    BLOCK_SEND_AGAIN,
)

MID_TURN_FOUND = (
    'Text earlier in this turn holds these lines, and each ends on a mark, so each states a claim with no source beside it:'
)
MID_TURN_NEXT = (
    'The {response} that ends this turn states each listed claim with its source beside it, or leaves the claim out.'
)
MID_TURN_NOTICE = (
    MID_TURN_FOUND,
    MARK_LISTINGS,
    MID_TURN_NEXT,
)
