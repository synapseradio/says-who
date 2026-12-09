"""Every string a hook sends to a model.

A message is a tuple of its parts in the order they are sent, named for the
situation that sends it: FIRST_BLOCK, LATER_BLOCK, LATER_BLOCK_WITH_NEW_LINES,
BLOCK_LIMIT_NOTICE and MID_TURN_NOTICE. The parts of one message are joined by
PART_BREAK. A part is a template, and each placeholder is named for what fills
it:

- `{response}`: TOP_LEVEL_RESPONSE or SUBAGENT_RESPONSE
- `{token}`, `{mark_name}`: a mark's token and its name
- `{marked_line}`: one marked line
- `{marked_lines}`: the MARKED_LINE of each line under one mark, joined by LINE_BREAK
- `{mark_listings}`, `{standing_listings}`, `{new_listings}`: one MARK_LISTING per mark
- `{check_acts}`: the RESOLVE part of each mark listed
- `{stay_acts}`: the CARRY part of each mark listed
"""

PART_BREAK = "\n\n"
LINE_BREAK = "\n"

TOP_LEVEL_RESPONSE = "reply"
SUBAGENT_RESPONSE = "report"

MARK_LISTING = "{token}, {mark_name}:\n{marked_lines}"
MARKED_LINE = "- {marked_line}"

MARK_LISTINGS = "{mark_listings}"
STANDING_LISTINGS = "{standing_listings}"
NEW_LISTINGS = "{new_listings}"
CHECK_ACTS = "{check_acts}"
STAY_ACTS = "{stay_acts}"

UNSOURCED_RESOLVE = (
    "Each line under {mark_name} states a claim you reasoned your way "
    "to. Check each one now with the cheapest check that settles it: read the "
    "file the claim describes, run the command that shows it, or open the page "
    "it rests on."
)
UNSOURCED_CARRY = (
    "Below the lines that stay under {mark_name}, state for each one "
    "the evidence its claim waits on, and each route to that evidence you "
    "tried and how it failed."
)

SECONDHAND_RESOLVE = (
    "Each line under {mark_name} states a claim that reached you "
    "without a source, as from a prompt or another agent's report. It is yours "
    "to check, whoever wrote the mark, before you pass the claim on, act on "
    "it, or drop it. Check each one against its own source now. Where an agent "
    "you handed work to made the claim and you can still message that agent, "
    "ask that agent for its source in place of checking the claim yourself. "
    "Where that agent is out of reach, check the claim yourself. Where that "
    "agent marked the claim because it could not reach the source, reach that "
    "source yourself."
)
SECONDHAND_CARRY = (
    "Below the lines that stay under {mark_name}, say for each one "
    "what you did about its claim and why, name the source that would settle "
    "it, and name each route to that source you tried and how it failed."
)

RESTS_ON = (
    "A sentence rests on a claim where the sentence would be false were the "
    "claim false. A step rests on a claim where you would not take the step "
    "were the claim false."
)
HOLD_STEPS = (
    "Hold every step that rests on a listed claim until its check is done, a "
    "task you hand to another agent and a recommendation included."
)
OUTCOMES = (
    "Give each listed line the form its check showed.\n"
    "- Where the source backs the claim, put the source where the mark stood, "
    "as a file path with its line, a URL, or the command you ran.\n"
    "- Where the source backs part of the claim, narrow the claim to that part "
    "and put the source where the mark stood.\n"
    "- Where the source contradicts the claim, remove the claim and every "
    "sentence that rests on it.\n\n"
    "For every listed claim you remove or drop, whatever the reason, say in "
    "one sentence which claim it was, what you did about it, and why."
)
ROUTES = (
    "A route is one way of reaching a source, such as one command or one way "
    "of fetching a page. A route that is denied, blocked, or fails closes that "
    "route alone and leaves the source unread, so reach the same source by "
    "every other route you have. A copy of the source, a local or bundled copy "
    "included, is a different source, so keep reaching for the source itself. "
    "Where a route closed because the user declined a request of yours to use "
    "it, reach that source by no other route until the user agrees to one. "
    "The line then keeps its mark, and below it you ask the user for that "
    "agreement. Where you cannot reach the user, say below the line which "
    "request the user declined, so that whoever reads your {response} can "
    "ask."
)
STAYS_MARKED = (
    "A line keeps its mark only where every route to its source has failed, "
    "where its source waits on the user's agreement to another route, or "
    "where the user told you to leave the claim unchecked. Stop every step "
    "that rests on such a claim. Put each such line at the very top of "
    "your {response}, ahead of every line that carries no mark, with at most a "
    "heading or a label ending in a colon above it. Copy it exactly as listed, "
    'mark included, without the leading "- " this message adds to list it.'
)
KEEP_THE_REST = "Leave every other sentence of the {response} as it was."
ADD_NOTHING_UNCHECKED = (
    "Add no claim you have not checked in this pass, a guess or a likely "
    "cause included: each sentence you add names the source you read for it. "
    "Put a mark's token only at the end of "
    "a clause it marks, and where you write about a mark itself, call it by "
    "the name its listing gives and leave the token out."
)

FIRST_BLOCK_FOUND = (
    "A check of your {response} found the lines listed below. Each ends a "
    "clause on a mark, a token saying the claim before it has no source beside "
    "it. The {response} is blocked until each mark is settled."
)
FIRST_BLOCK_NEXT = (
    "Your next {response} is this whole {response} again, written as the "
    "{response} itself for the reader it was first written for, with every "
    "listed line in the form its check showed and every line that stays marked "
    "at the top with what belongs below it."
)
FIRST_BLOCK = (
    FIRST_BLOCK_FOUND,
    MARK_LISTINGS,
    RESTS_ON,
    CHECK_ACTS,
    OUTCOMES,
    ROUTES,
    STAYS_MARKED,
    STAY_ACTS,
    FIRST_BLOCK_NEXT,
    KEEP_THE_REST,
    ADD_NOTHING_UNCHECKED,
)

LATER_BLOCK_FOUND = (
    "A check of your rewritten {response} found the lines listed below still "
    "marked. Each was sent back to you once already, and the {response} does "
    "not open on them. Each ends a clause on a mark, a token saying the claim "
    "before it has no source beside it. The {response} is blocked until each "
    "one is settled or opens the {response}."
)
LATER_BLOCK_NEW_LINES_FOUND = (
    "The rewritten {response} also ends a clause on a mark in the lines below, "
    "listed now for the first time."
)
LATER_BLOCK_NEXT = (
    "Your next {response} is the whole {response} once more, written as the "
    "{response} itself for the reader it was first written for. Every listed "
    "line either takes the form its check showed or sits unchanged at the very "
    "top, ahead of every line that carries no mark, with what belongs below "
    "it."
)
LATER_BLOCK = (
    LATER_BLOCK_FOUND,
    STANDING_LISTINGS,
    RESTS_ON,
    CHECK_ACTS,
    OUTCOMES,
    ROUTES,
    STAYS_MARKED,
    STAY_ACTS,
    LATER_BLOCK_NEXT,
    KEEP_THE_REST,
    ADD_NOTHING_UNCHECKED,
)
LATER_BLOCK_WITH_NEW_LINES = (
    LATER_BLOCK_FOUND,
    STANDING_LISTINGS,
    LATER_BLOCK_NEW_LINES_FOUND,
    NEW_LISTINGS,
    RESTS_ON,
    CHECK_ACTS,
    OUTCOMES,
    ROUTES,
    STAYS_MARKED,
    STAY_ACTS,
    LATER_BLOCK_NEXT,
    KEEP_THE_REST,
    ADD_NOTHING_UNCHECKED,
)

BLOCK_LIMIT_NOTICE_FOUND = (
    "This turn's block limit is reached, so this notice does not block and "
    "your {response} stands as written. A check of it found the lines listed "
    "below. Each ends a clause on a mark, a token saying the claim before it "
    "has no source beside it, and each check is still owed."
)
BLOCK_LIMIT_NOTICE_NEXT = (
    "Your next {response} opens with this whole {response} again, ahead of "
    "anything new, with every listed line in the form its check showed and "
    "every line that stays marked at its top with what belongs below it."
)
BLOCK_LIMIT_NOTICE = (
    BLOCK_LIMIT_NOTICE_FOUND,
    MARK_LISTINGS,
    RESTS_ON,
    HOLD_STEPS,
    CHECK_ACTS,
    OUTCOMES,
    ROUTES,
    STAYS_MARKED,
    STAY_ACTS,
    BLOCK_LIMIT_NOTICE_NEXT,
    KEEP_THE_REST,
    ADD_NOTHING_UNCHECKED,
)

MID_TURN_FOUND = (
    "Text you wrote earlier in this turn holds the lines listed below. Each "
    "ends a clause on a mark, a token saying the claim before it has no source "
    "beside it."
)
MID_TURN_NEXT = (
    "The {response} that ends this turn states every listed claim in the form "
    "its check showed: with its source, narrowed to what the source backs, or "
    "named as removed with the reason. A line that stays marked opens that "
    "{response}, with what belongs below it."
)
MID_TURN_NOTICE = (
    MID_TURN_FOUND,
    MARK_LISTINGS,
    RESTS_ON,
    HOLD_STEPS,
    CHECK_ACTS,
    OUTCOMES,
    ROUTES,
    STAYS_MARKED,
    STAY_ACTS,
    MID_TURN_NEXT,
    ADD_NOTHING_UNCHECKED,
)
