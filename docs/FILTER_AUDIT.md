# The filter audit

Asked for by the owner through the main agent, 31 December 2026: disable or alter anything that would
block an explainer for reasons inherited from the old topics rather than for quality, as an audit and
not a switch-off, with a verdict on each filter and a reason.

The explainer shape is: a mechanism broken into ordered steps, every step that states a fact carrying
its source, no date and no before-and-after required. The subject is now fraud as well as systems, so
each verdict also asks whether the filter holds when the subject is adversarial rather than mechanical.

Verdicts are **kept**, **changed** or **dropped**. A filter that was changed says what it does now; a
filter that was kept says why removing it would cost something real.

## Changed

**2 January 2027, the day nothing shipped and the supply got better.** No episode went out. The owner
had the nine-line script in the app and did not answer, so the slot passed. Read the tank instead of the
day: four seeds sit in it passing every clause - 96 matrimonial investment, 97 WhatsApp account rental,
98 fake e-challan, 99 the thumb copied off a land deed - and three ranked subjects sit behind them in
content/analytics/next-three.json with their demand signal and their case. That is a better supply
position than the channel has had all week, and it is the thing to check first tomorrow rather than
today's silence.

Two of the four were failing a clause they had never been read against until today: 97 and 98 carried no
case statement, and 97's angle was two sentences. Both now state the advisory they are about, because an
advisory subject's case is the advisory and every publisher on it must be reporting that advisory.

**The reviewer's two halves, 2 January 2027.** Its hard flags were right every time it was asked: it
caught an invented cause-and-effect line, and it caught a platform list standing in for a story. Its soft
flags were not. It scored a script 76 with a soft flag for a missing loop on a script whose last line was
character for character its first, and it called a middle flat on a script whose turn is a tax demand.
Treat a hard flag as a finding and a soft flag as a smell, and check the soft flag against the script
before acting on it. The score itself is not a measure of anything the viewer will feel.

**2 January 2027, a day of refusals that were all real.** The tank had seeds and no episode came out
of it, and the reason was never the content bar. In order: four seeds written as statements about a
fraud - "People scan a QR code for an advertisement that promises easy money" - were refused by both
approved writers, gemini answering NO_CHANGE and groq producing first lines of twelve to fourteen
words with no physical act. Rewritten as acts, one person doing one thing per fact in order, groq
cleared the hook rule on its first try. It then wrote a figure into its angle that no fact carried,
and the title gate refused it - the right refusal, because putting that figure into the seed to make
the gate pass would have made the seed agree with the model instead of with the source. The Hindu
states the figure, the fact now carries it with the quote, and the last refusal was the writer
writing a rupee sign into an ASCII angle. Every one of those is a real refusal and none of them is
the content bar. The lesson is in the tools, not here: a green run that did nothing is worse than a
red one, and the end-of-chain guard in `0a-draft.yml` now fails a run that produced no script, no
recorded refusal and no parked subject.

**The ending beat.** Was: a seed could enter the tank with no countermeasure, and `fuel_seed_check`
said so in a note. Now, from 2 January 2027: a seed added on or after that date with no sourced
countermeasure is refused (`ENDING_FROM` in `tools/fuel_seed_check.py`). The seventeen seeds already in
the tank keep the note, because they were written under the older rule and refusing them now would empty
it. Main's ruling, 2 January 2027: grandfathering the old ones is fair, letting new ones in without an
ending is not. The reason behind it is the owner's of 31 December 2026, that every episode ends on one
sourced action rather than a list of hotlines.

**The arc rule.** Was: a seed must document a dated change, before and after, or it is not a seed.
Now: `gate_spec.steps_problem` accepts a seed with two or more ordered steps, three or more facts and
two sources on every fact, with no arc at all. Spec 2026-12-31.1. Reason: the channel explains how a
thing works now, not only when it changed, and ten verified fraud seeds sat outside the factory behind
this rule. What did not move: corroboration, independence, the primary classes, the refusals. A step
that states a fact without a source still refuses the seed.

**The five-visual media bar.** Was: `content/fuel/config.json` `need_assets: 5` and `min_photographs: 5`,
enforced by `fuel_media.MIN_VISUALS`, `bar_met()` and `fuel_media.harvest(need=...)`, with illustrations
never counting. Now, for the explainer shape: every beat has to be drawable and every factual claim on
screen has to have a source; real photography is optional support and its absence is not a blocker. The
bar stays at five for a history episode that is built from photographs. Reason: five licensed
photographs of the actual subject was the right bar for a documentary about a dam and is the wrong bar
for how a payment moves. **The code is in, 2 January 2027:** `fuel_media.visuals_needed(shape)` returns
zero for the explainer shape and five for anything else, `bar_met()` and `harvest()` both take `shape`,
and the selftest in `fuel_media` proves the three cases. The shape is read from the seed's `steps`.
What it costs, stated plainly: on an explainer with no photograph the licence gate has nothing to
inspect, so the episode carries no licence risk and no photograph either. That is acceptable only
because the frame gate and the motion check hold the drawn beats instead, and those two are kept and
unmoved below. This change rests on the owner's audit mandate of 31 December 2026 rather than a separate
quote from him on the media bar; his own words of 29 December 2026 ("5 photos or instead animated clips
or videos") still govern a history.

**The shelf.** Was: `shelf_when_empty: true`, with encyclopaedia articles about places as the fallback,
which returned zero seeds six times. Now: the dated-change shelf the researcher uses, PIB and ministry
releases, court orders, company filings and press releases, dated news. Reason: a Wikipedia article
about a place states no dated change and cannot carry an explainer's steps either.

**The book-source spine.** Was: `tools/seed_from_register.py` and the book register as a supply path for
subjects. Now: the tool stays, and it stops deciding which subject runs next. Reason: it belongs to the
phase where the channel was built from books, and it says nothing about whether an explainer is good.
This is a supply decision, not a quality one, so nothing is lost by taking it out of the order.

**The visual director.** Was: it plans which photograph goes where. Now, for an explainer, it has to
plan drawn beats. Reason: a mechanism is drawn, not photographed. This is a change of what the director
is asked for, not a relaxation of a check on the result.

## Kept

**Two independent sources per factual step.** The corroboration rule, the wire list and the independence
test are the same code on the same facts. An explainer built on a plausible mechanism nobody documented
is worse than a history built on a bad date, because it teaches something false and sounds certain doing
it. This is the filter that carries the shape's honesty.

**The photo licence check.** `licence_policy` and `banned_media.banned_text_hit` still fire whenever a
real image is used. Optional photography is not unlicensed photography.

**The language gate.** English only. Unchanged by the shape and unchanged by the subject.

**The duplicate-subject check.** Unchanged. Fraud has more look-alike scenarios than dams did, not fewer.

**The frame gate and the defect checks.** Unchanged. A drawn beat is still checked for what is on the
frame and where it sits.

**The unsourced-claim refusals.** `tools/script_to_seed.py` refuses a line that asserts a number or a name
the sources do not carry, and `review_episode` refuses a line no fact backs. Both stay, and the first is
what makes an explainer safe: the mechanism may be explained, but not invented.

**The banned throat-clearing openers.** "Did you know", "in <year>, a <profession>", "the story of X", a
line that opens on a place or a monument. Unchanged.

**The hook rule.** Line 1 is a person doing a small physical act, three to seven words, no question, no
date, no superlative. Kept, with a false-positive risk on the record: `HOOK_FORBID` in
`tools/channel_locale.py` matches `first`, `longest`, `challenge`, `miracle` and the rest anywhere in
line 1, so an innocent "the first message looks like the second" is refused along with a superlative. It
also refuses any line ending in a question mark, which is the did-you-know rule, not a headline rule. A
question-shaped *title* is not affected: the hook rule reads the spoken first line, and titles are
checked separately. I have not loosened it. For fraud the risk is specific, because a con often has two
parties and a swap, and a line naming both may run past seven words.

## Not found

**Infrastructure-first ordering.** I could not find it as code in the pipeline. No module, config key or
workflow orders candidates by whether the subject is infrastructure; `content/fuel/config.json` has no
such setting. If it exists it lives in the researcher's brief rather than in the repo, so there is
nothing here to disable, and I would rather say that than invent a change to a rule I cannot see.

## Found while auditing

**The spec's own selftest was failing on main and no workflow ran it.** `gate_spec_selftest` failed on
"an eight-day arc passes" from the day the shared-subject test landed, which meant a real short arc,
31 August to 8 September 1854, would have been refused. Fixed at the cause: with exactly two dated facts
there is no pair to choose between, and a same-year pair compares the best date rather than the year. The
selftest now runs inside `9-engine-selftest`.

**A false pass was reachable through the arc rule.** Two unrelated dated facts about the same subject
could be paired to satisfy the arc, which is how the superseded 80 passed and why 65-quebec-bridge only
ever passed by accident. 65 is retired with its reason recorded in `content/fuel/retired/reasons.json`.
