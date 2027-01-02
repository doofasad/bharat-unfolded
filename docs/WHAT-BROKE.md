# What broke, and what it looked like from outside

Written on 2 January 2027, after a day in which the pipeline reported success over and over and
produced no episode. None of these faults announced itself. Each one looked like something else from
the outside, and every one of them will look the same next time. This is a checklist, not a blame list:
when a run is green and there is no script, read down this page before reading the writer.

The rule underneath all of it: a green run proves that a job finished, never that it did anything. Read
what the run exercised, not what it reported.

---

## The five instrument failures that reported green

**1. A run that did nothing reported success.**
From outside: a green tick on the Actions page, no error, no episode, no refusal on record. The picker
had nothing eligible, every step exited 0, and the workflow was satisfied.
What it was: nothing in the pipeline could tell "finished" from "did nothing". The end-of-chain guard
(`tools/run_did_something.py`, step 14 of `0a-draft.yml`) now fails a run that produced no script, no
recorded refusal and no parked subject. Commit `2bc367b`.
How to tell next time: read the last step's line. If it does not say what the run produced, the run
proved nothing.

**2. The record step left no record.**
From outside: a refusal in the log, and a refusals file that did not contain it.
What it was: the record step's catch-all was unreachable for the case it existed for - a draft refused
by the line rules - so the refusal was printed and never written. Four of groq's refusals were lost this
way in one morning. The catch-all now records the unnamed gate, and `content/refusals.json` is checked
for the slug before the step claims success.
How to tell next time: after a refusal, open `content/refusals.json` and find the slug. If it is not
there, the refusal did not happen as far as the next run is concerned.

**3. A shell line that failed silently took the write with it.**
From outside: the step ran, the log showed no error worth reading, and the commit did not contain the
file.
What it was: `[ -f x ] && git add x` under `set -euo pipefail`. When the file did not exist, the `&&`
chain returned 1, and the behaviour of that line depended on where it sat in the script. Rewritten as an
if-block (`a48fae4`).
How to tell next time: any `[ ... ] && command` inside a `set -e` script is a step that can vanish.
Read the commit, not the step.

**4. A branch that could never fire, reported as a refusal of the content.**
From outside: "Subject held: supplied facts do not document a change over time", on a seed whose facts
are the ordered steps of a mechanism the owner had already exempted.
What it was: `gate_spec.steps_problem` returns `('', mechanism)` when the seed *is* a mechanism - an
empty problem, not a True. The branch read that as a boolean, so the mechanism path could never run and
every mechanism seed fell through to the dated-change refusal (`9b11634`). The same shape recurred twice
more the same day: `documented_change` reported no arc for a mechanism seed, and then reported it again
for the reduced seed the rewrite path passes in, which carries facts and no shape (`d8d1d86`).
How to tell next time: when a refusal names a rule the seed obviously satisfies, suspect a function
whose "no problem" value is falsy or a dict that lost the fields it was judged on.

**5. A crash wearing a refusal's clothes.**
From outside: "refused: 96 at validate, attempt 1 of 3", and no script.
What it was: a `ZeroDivisionError` in `build_scenes`, `i % len(photos)`, on a seed with no photographs -
the explainer shape is drawn, and photography is optional for it. The script had passed every gate and
was destroyed by the scene builder, and the workflow's exit-code mapping reported it as a content
refusal (`3f43e20`).
How to tell next time: a refusal with a Python traceback above it is not a refusal. Read the exit code
and the traceback before the reason line.

---

## The act list that had no verbs for anything done on a phone

From outside: the hook rule refused "He messaged a matrimony profile." - five words, one person, one
act, under the character limit - with "line 1 has no physical act".
What it was: `channel_locale.HOOK_ACT` was written for the infrastructure subjects. It had dug, poured,
welded, planted, sat, fasted, refused to move. It had never had messaged, typed, scanned, clicked, paid,
sent or installed. The channel had moved to fraud, which happens on a phone, and the rule was refusing
the exact act the facts describe.
What it is now: the screen verbs are in, the bar is unchanged - three to seven words, a person, the
consequence withheld - and a state of mind is still not an act: "He hoped for a refund" is still
refused. `5816795`.
How to tell next time: when a rule refuses three drafts in a row for the same reason, put the refused
sentence in the rule's own function and call it. The answer is in the regex.

---

## Two frauds merged into one seed

From outside: a seed with three facts, each citing two readable publishers, passing every gate.
What it was: The Hindu's report of a man in Punjagutta, Hyderabad who lost 11,04,000 rupees, and the
Indian Express's report of a man in Bengaluru who sent 30,000 USDT, were cited as one story. Different
city, different platform, different websites, different year, different police station. The loss figure
belonged to one of them and was attached to the other's timeline. A script built on it would have
shipped one victim who does not exist, with a real number on the wrong man.
What it is now: a seed states the case it is about in one line - id, place, window, loss - and lists the
publishers reporting that case. `draft_episode.precheck` refuses any fact citing a source outside that
list, before a model call (`b7d39cf`, spec clause 2c). The seed was rebuilt on the Bengaluru case alone,
six acts, and the packet now carries the case block because the sheet is what compiles (`196faac`).
How to tell next time: two publishers agreeing that a fraud happened is not two publishers agreeing
that *this* fraud happened. Read the two articles' cities and dates before the facts.

---

## An aggregator standing in as the second publisher

From outside: two publisher names in the seed, two URLs, both live, both carrying the claim.
What it was: Moneycontrol's report is the Indian Express report - its own body says "Indian Express
reported" three times - so it is one publisher wearing two mastheads. The other candidate, a crypto
content site, tracked the Express sentence for sentence. The real second publisher was TV9 Kannada, a
newsroom with its own byline, reporting the same FIR in Kannada with the same amounts and the same tax
demand.
How to tell next time: open the second article and search its body for the first publisher's name. If it
is there, it is a copy. Independence is a different registrable domain *and* a different newsroom.

---

## What this cost, and the one habit that catches all of it

Every fault above was found by reading what came out: the refused sentence, the rejected draft, the
packet's facts, the second article's body. None was found by reading a green run, a score, or a summary.

The habit: after any run that reports success, name the artefact it should have produced and open it. If
the artefact is missing, the run did nothing and the report is wrong. If the artefact exists, read it,
because a script can pass every gate and still say something no source supports - and the reviewer will
give it 76 out of 100 while it does.
