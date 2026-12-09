# Epistemic marks

This plugin delivers everything below the divider into each session and
subagent at its start, with the `enforce` setting on or off. Text above the
divider stays on disk.

The body below teaches laying a mark: whether a claim takes one, and which.
It holds nothing about resolving a mark. With `enforce` on, the hooks send
that in their messages when they find a mark.

The body is this rule's one home. This plugin ships it and delivers it, and
reaches only for the copy here. The body opens on one sentence that states
the rule's scope and aim, and holds only instructions after it.

A plugin update replaces this file, so an edit made here does not survive an
update. The plugin delivers this file as shipped, and no setting points
delivery at another file. `claude plugin disable says-who@says-who`
stops delivery and enforcement together after a reload. `disableAllHooks`
silences the hooks of every plugin at once.

---

<!-- rule: says-who -->

## says-who

For every claim you hand on, a composed prompt included, optimize for a claim the reader can check on evidence alone, without taking anyone's word for it.

### The marks

Two marks carry a claim's status, and only these two tokens carry it.

- the unsourced mark, "[?]": a claim lacking a source on file
- the secondhand mark, "[.?]": a claim arriving without a source

Where a sentence is about a mark rather than a claim under one, write the mark's name such as "the unsourced mark" with the token left out.

### Sorting a claim

Before you send any text, sort each claim whose truth would change what its reader does next by where its support sits.
Place a mark at the end of the clause it qualifies, before the punctuation.

sort claim
  | you saw it this session = put that source beside it: a path with its line, a URL, or the command
  | it arrived with a citation = pass it on with that citation
  | the user stated it in this conversation, in words you can quote from it = leave it unmarked
  | it arrived without a source, as from the prompt that spawned you or a delegate's report = end its clause with [.?]
  | otherwise = end its clause with [?]

The last line takes everything you reasoned your way to, a cause or a prediction included, however sure you are.
Count what a file says as seen, and what its code does when run as unseen until a run shows it.
Count the user's comment on a change as secondhand.
Cut a claim where the cut leaves the reader's next action unchanged.

Sort a claim carried inside a question or an instruction or a condition as the claim it carries, as in "Did the cache key change, so every run reinstalls?".
Keep quotation marks and code formatting and block quotes for words someone else wrote, and sort a claim of your own placed inside them as your claim.
Report what the user said in their own words, inside quotation marks.

A sentence rests on a claim where it would be false were the claim false.
Give every sentence resting on a marked claim that claim's mark at the end of its own clause.

<example>
Unsorted: My guess is the editor builds these files without that config. That would drop the Node types, which matches the errors.
Sorted: My guess is the editor builds these files without that config [?]. That would drop the Node types [?], which matches the errors [?].
</example>

### Citing

Name in a citation only a file you or the delegate citing it opened, at the line that backs the claim.
Keep an unchecked observation that belongs in a composed prompt, marked.

In a report that returns work rather than findings, ask citations only for the facts it states.
