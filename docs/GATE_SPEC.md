# The source and change rule, version 2026-12-31.1

Approved by the owner on 24 December 2026 ("Yes to all three", relayed through the Instinct main
agent). `content/gate_spec.json` holds the same rule for machines and is the only place a threshold
lives. `tools/gate_spec_selftest.py` fails if the two versions differ or if the gate code stops
matching a value here.

Two principles sit above every line below. A gate is not loosened to make a subject pass. And the
gate stays with the pipeline: a producer reads this spec, it never writes it.

## 1. Corroboration is tiered

A fact passes when **either** path holds.

**Path A: one authoritative primary plus one independent secondary.**
- The primary is one of: a peer-reviewed paper or DOI, an official archive or government record, a
  court or parliament record, or a museum or institutional record.
- The primary must corroborate the fact on its live page: the page carries the source's quoted
  sentence, or the fact's figure, after case-folding and whitespace normalisation.
- The secondary must be live, independent of the primary, and carry the fact's subject anchor. It does
  not have to repeat the figure. This is the whole point of the path: an archive or a paper often holds
  the detail while the summaries around it do not repeat it.
- The asymmetry is deliberate, and a reader should not assume otherwise: on Path A the primary must
  carry the claim and the secondary need only name the subject. Path B is the only path where both
  sources must carry the claim. Tightening Path A was considered on 2 January 2027 and left alone,
  because it would refuse more sourced seeds than it would catch unsourced ones.

**Path B: two independent secondary publishers.**
- Each must corroborate the fact on its live page, by quote or figure.

**Independence** means a different registrable domain, a different publisher string, and not both on
the wire list (`reuters`, `associated press`, `ap`, `afp`, `pti`, `ians`). The same story re-published
under two mastheads is one publisher, not two.

**A page that refuses this machine** is `blocked`, which proves nothing either way. A recorded
hand-check may stand in for one source; it can never be both, so two hand-checks and nothing readable
still fails.

## 2. The change is an arc, not a year gap

The former requirement, two dated facts at least one year apart, is dropped. It would have refused
`09-broad-street-pump`, whose arc runs from 31 August to 8 September 1854.

A seed carries an arc: `before` and `after`, each a claim with its own sources and its own event year.
A `turning_point` may sit between them. The arc is accepted when all of these hold:

1. Both ends carry an event year under section 3, stated or derived.
2. `after` is strictly later than `before` on the best date the two ends carry: year first, then month
   and day where both ends state them.
3. Both ends name the same subject anchor.
4. A **state change** is present: at least one of
   - a change verb from the grammar in the spec file (`became`, `dropped`, `fell`, `switched`,
     `replaced`, `removed`, `banned`, `allowed`, `ruled`, `settled`, `compensated`, `doubled`, `halved`,
     `no longer`, and the rest of the list there),
   - a differing figure: a number in `after`, with its unit, that does not appear in `before`,
   - a negation flip: one end negates what the other asserts.

A model may propose the arc. Its acceptance is decided in code by the four tests above, not by the
model's confidence.

### 2a. A mechanism with no history is a seed too

The owner set the channel to explaining mechanisms as well as recording changes, 31 December 2026. A
mechanism is an ordered set of steps, and a step that states a fact carries its source. It needs no
before and no after, because the story is how the thing works rather than when it changed.

A seed with no arc is accepted when all of these hold:

1. It carries at least two ordered `steps`.
2. It carries at least three facts, as any seed does.
3. Every fact names two sources, `src1_url` and `src2_url`.

The sourcing bars do not move for it. Corroboration, independence, the primary classes, the refusals
and the staleness rule are the same code on the same facts. A mechanism built on a plausible mechanism
nobody documented is worse than a history built on a bad date, so a step that states a fact without a
source refuses the seed exactly as a dated claim without a source does.

### 2b. A fact is a person doing one thing

A fact is written as one person doing one thing, and the facts are written in the order the things
happened: "He messaged a matrimony profile", "She moved him to a crypto site", "He lost 11 lakh when
it closed". The first fact must be short enough to be the script's opening line unchanged, three to
seven words, because the writer may not invent an act and cannot compress a claim into one.

The reason is measured, not stylistic. On 2 January 2027 four seeds written as statements about a
fraud - "People scan a QR code for an advertisement that promises easy money" - were refused by both
approved writers: one answered NO_CHANGE on every attempt, the other produced four drafts whose first
line was twelve to fourteen words with no physical act in it. Rewriting the same facts as acts is what
made them writable. Nothing in the sourcing bars moves: two publishers, a quote each, as before.

This rule is in code as `gate_spec.steps_problem`, and `tools/fuel_seed_check.py` asks for the arc
first and the mechanism second. It arrived with version 2026-12-31.1, which re-stamps the whole tank in the same
commit: the owner's call, 31 December 2026, because a stale-stamp window protects nothing at this size.

### 2c. Two publishers are not corroboration when they report two incidents

A seed states the case it is about, in one line, naming the place, the window and the loss, and it
lists the publishers reporting that case. Every fact must trace to a source on that list. A fact that
cites an article about a different incident is refused before any model call, whatever the two
articles have in common.

The clause exists because on 2 January 2027 a seed about a matrimony crypto fraud cited The Hindu's
report of a Hyderabad man who lost 11,04,000 rupees and the Indian Express's report of a Bengaluru man
who sent 30,000 USDT. Different city, different platform, different websites, different year, different
police station - two separate frauds. Every fact carried both URLs, the loss figure belonged to only
one of them, and nothing in the spec or the code asked which case the seed was about. A script built on
it would have shipped one victim who does not exist, with a real figure attached to the wrong man.

This is the general form of the rule the whole spec rests on: a number that traces is not a sentence
that is true. Two publishers agreeing that a fraud happened is not two publishers agreeing that *this*
fraud happened. The case statement is the cheapest possible test, and it is in code as the `case`
block that `draft_episode.precheck` requires: an id, an `identifiers` line, and at least two
publishers, with every fact's sources drawn from that list.

## 3. A year comes from the event, never from a count

The year is taken from the fact's own `event_year` field when it states one. Otherwise it is read from
date context: `in|by|since|until|from|during|of|after|before` followed by a four-digit year, or a month
name adjacent to a four-digit year.

It is never the first number printed in a claim, never a count, an amount or a measurement, and never a
year with no date context around it.

The defect this removes: a sentence like "119 residents brought a class-action lawsuit" has no event
year, and taking the 119 for a year put the wrong anchor at one end of an arc.

## 4. What a seed carries

Added to the seed schema, and owned by the pipeline side:

- each source: `tier`, either `primary` or `secondary`, beside `url`, `publisher`, `quote`;
- each fact: `event_year`, an integer or null, kept separate from `value` and `unit`;
- each seed: `arc` with `before`, optional `turning_point`, and `after`, each carrying `claim`,
  `event_year` and `sources`; and `gate_spec_version`, for example `2026-12-24.1`.

Seeds written before this spec carry none of it. When a field is absent the gate derives it by the same
rules here and records in `source_check.json` whether each value was stated or derived. A refusal says
which. A seed that states its fields is checked on what it states.

## 5. Staleness

A seed whose `gate_spec_version` is not the current version is stale. It is refused with
`built against spec X, the pipeline is on Y`. That refusal burns no attempt and parks no subject: a
version bump costs rebuilds, never subjects. A producer re-checks its own buffer against the current
spec on every run and marks a stale seed for rebuild rather than shipping it.

## 6. What this spec does not change

Licence policy, photo supply, the two-facts-about-people floor, the reviewer, the shape and duration
bands, the one-post-per-day guard, the upload ledger and the posting window all stay exactly as they
are. This spec changes how a fact is corroborated, how a change is proven, and how a year is read.
Nothing else.
