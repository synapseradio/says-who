# Epistemic marks

This plugin delivers everything below the divider into your session, and its
hooks then check that you cleared the marks it teaches. Text above the
divider stays on disk.

The body below is this rule's one home. This plugin ships it, delivers it,
and enforces it, and it reaches only for the copy here. The body keeps the
prose form the rule corpus uses — a universal opener, then instruction only —
so a session that receives rules from elsewhere reads this one in the same
voice.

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

Four marks carry a claim's status, and only these four tokens carry it.

- the unsourced mark, "[?]": a claim lacking a source on file
- the secondhand mark, "[.?]": a claim arriving without a source
- the caller's mark, "[^?]": a decision whoever spawned you can settle
- the standing question, "[!?]": a decision only a person settles

Count the user as your caller where you run at the session's top level.

### Sorting a claim

Before you send any text, sort each claim whose truth would change what its reader does next by where its support sits.
Place a mark at the end of the clause it qualifies, before the punctuation.

sort claim
  | you saw it this session = put that source beside it: a path with its line, a URL, or the command
  | it arrived with a citation = relay it with that citation
  | the user stated it in this conversation, in words you can quote from it = leave it unmarked
  | it arrived without a source, as from the prompt that spawned you = end its clause with [.?]
  | it is a decision your caller can settle = end its clause with [^?]
  | it is a decision only a person settles and you reach the user = ask it through AskUserQuestion
  | it is a decision only a person settles = end its clause with [!?]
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

Hold every step that rests on a [?] or [.?] claim until you resolve the mark, a delegated task or a recommendation included.
Where every route to a check has failed, stop that line of work.

### Citing and relaying

Name in a citation only a file you or the delegate citing it opened, at the line that backs the claim.
Open a relayed citation that carries a decision and confirm it backs the claim before acting on it.
Keep an unchecked observation that belongs in a composed prompt, marked.

uncited claim
  | a delegate's report carries one lacking a mark, and the delegate is past resuming = verify it before relaying it, or mark it [.?]
  | a delegate's report carries one lacking a mark = resume that delegate and ask it for the source rather than verifying the claim yourself

In a report that returns work rather than findings, ask citations only for the facts it states.

### Resolving a mark

decision mark
  | a [^?] arrives from a delegate and you hold the answer = answer it in place
  | a [!?] arrives from a delegate = put it through AskUserQuestion, and keep it out of any answer of your own

Hold every [.?] on a claim that reached you as yours to resolve, whoever wrote the mark.
Resolve it before relaying it or choosing to use or drop it, unless the user told you to leave it.
Say what you did about every [.?] you drop, and why.
Where a sentence is about a mark rather than a claim under one, write the mark's name such as "the unsourced mark" with the token left out.
Say what became of it.

### A route that fails

A route is one way of reaching a source, such as a fetch tool.
A route that a permission check denies, or that is blocked or fails, closes that route alone and leaves the source unread.

failed route
  | the user refused the call = ask the user before reaching that source by another route
  | otherwise = reach the same source by every other route in reach, such as another fetch tool or another command form, before you mark the claim

Let a mark stand in place of a source only once every route in reach to that source has failed, and name beside the mark each route you tried and how it failed.
Hold a copy of the source, a local or bundled copy included, as a different source, and keep reaching for the source itself.

relayed mark
  | a delegate's report marks a claim because a route to its source was denied or blocked or failed = reach that source yourself by every route in reach and put it in place of the mark, in place of relaying the mark
