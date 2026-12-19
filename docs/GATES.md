# The gates, in one place

Every rule that decides whether an episode may be written, built or posted lives here. The code
points at this file; where code and this file disagree, this file is wrong until someone changes
both in the same commit. Last set by the channel owner's answers on 18 December 2026.

## 1. Fact gate

An episode is built on numbered facts, each carrying two sources.

- **Costs, capacities and any figure the story rests on** need two publishers from different
  sources, both readable by the machine or recorded as hand-checked with the exact quote.
- **A slight disagreement does not hold the episode.** Use the figure from the original statement:
  the primary or earliest-published source. The seed records which source that was. Do not average
  the two and do not drop the line.
- **A material disagreement still holds.** Material means the two figures change what the story
  says: a different order of magnitude, a different direction (cost overrun against cost saving),
  or two incompatible dates for the same event.
- **A date, a timeline or a similar identifier** may rest on a single credible publisher, and the
  seed records which one. This is narrow on purpose: it covers a year or a sequence of years, not
  an amount, a distance, a capacity or a cost.
- A claim with no readable source, or a figure that does not match the source it cites, holds the
  episode. A publisher that refuses this machine is recorded in
  `content/seeds/hand_checked_sources.json` with the exact quote and the route that read it; a
  hand-checked source can never be the only evidence.
- Every subject must document a change over time - estimate against later estimate, planned
  against built, or before against after - and that change must be a fact, not a note beside the
  facts. If the facts do not carry it, the writer refuses the subject and it is parked with that
  reason.

## 2. Media gate

- **Allowed automatically:** CC0, CC BY, CC BY-SA, public domain, GODL, and the Government of India
  website policy class where the publishing body's own policy says so.
- **CC BY-SA is allowed with no manual approval.** The credit and the licence URL are written into
  the description like any other photograph. The 12 December 2026 rule requiring the owner's
  approval for each share-alike image is withdrawn.
- **Refused:** non-commercial, no-derivatives, unrecognised or missing licences. An unclear licence
  is never auto-approved.
- **Attribution per asset:** creator, licence name, licence URL and the Commons page for every
  photograph, in the description, whether or not the licence requires it.
- **No political figure in any frame, ever.** Not a photograph, not a logo, not a background. Two
  Ministry of Defence photographs of the Sela Tunnel were removed on 18 December 2026 for this
  reason even though their licence was fine.
- **Video is used where the source genuinely permits reuse**, under the same licence rules as a
  photograph, with the same attribution. All-rights-reserved video is never taken, because a
  strike hits the whole channel. An episode that ends up with no video says so in the report; it is
  not left silent.

## 3. Structure gate

Eight narration lines, each under 120 characters, 500 to 700 characters in total, no closing
question and no sign-off, the first line a question or the wrong thing. A generated script that
cannot meet this is refused before any voice is spent on it.

## 4. Spelling gate

A Devanagari word one character away from a word the channel or the facts use is a misspelling and
blocks. A word the dictionary lacks but the channel has already published is accepted. Future-tense
forms are checked against their infinitive. `tools/spell_check.py` holds the fixtures.

## 5. Build gates

- The first frame carries the video: no black, no title card, motion inside the first second.
- Nothing holds: a visual change at least every 2.5 seconds.
- The last frame is the first frame, so the replay is seamless.
- A photograph with a visible paper edge is cropped, never used as it came.
- 1080x1920, 30 fps. English title on YouTube, Hindi narration.

## 6. The invariants around the gates

These are not gates on an episode; they are what keeps the channel from posting twice or not at all.

- **One post a day.** The day claim in `content/day-claim.json` is taken by a git push, so two runs
  starting in the same second cannot both post. A run that takes the claim and then posts nothing
  gives it back; a stale claim expires.
- **Duplicate-upload guard.** The durable upload ledger in `refs/bharat/upload-ledger` refuses a
  second upload on the same day and a second upload of the same episode, whatever fired.
- **Watchdog.** Scheduled fires are best effort: they arrive late or not at all. A separate nudge
  every quarter hour in the posting window dispatches the post itself when no run has.
- **Never redo the voice.** A voiced episode is never re-voiced to fix a later problem; the end-card
  trim happens before any Sarvam call, not after.
- **Nothing publishes without the gates passing.** A refused gate is a night without a post, which
  is the owner's own position: a wrong video is worse than none.
