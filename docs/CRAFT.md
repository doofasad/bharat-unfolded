# How we make a Bharat Unfolded episode

One reference, read by the renderer and by anyone writing an episode. It decides how a shot is
chosen, how a cut is made, and how a beat is animated. Everything here is either something the
pipeline **does** or something it **checks**; the rest is marked **taste** so a later reader does
not try to automate a judgement.

Status marks: **[check]** a script enforces it (`tools/craft_check.py`, or the gate named);
**[wired]** the renderer already behaves this way; **[taste]** a human decides, and no script
should pretend to.

Sources are the repos we read in December 2026 plus his own instructions. Where two sources
disagree, §6 says which wins.

---

## 1. Directing

### 1.1 The shot budget is decided before the script is voiced **[check]**

An episode has a fixed number of shots, chosen up front, not however many beats the script
happens to produce. His reference: **eight shots in twenty five seconds** (about one shot every
3.1 s). Scaled to our 45 s cut that is **fourteen shots**. `craft_check` reports the average shot length
against **2.4-3.6 s** and warns when a film misses it; today our episodes run 3.5-4.5 s a shot, so
they are under-shot against his reference by two to four shots. That is a target, not a gate:
blocking a film for being one shot long would be worse than the miss.

Why it is a budget and not an outcome: when the shot count is whatever the sentence count is, the
film has no rhythm to protect and the editor starts stretching stills to fill time. A budget forces
the choice early, while it is still cheap to change.

### 1.2 The asset list is written and owned before a frame is drawn **[check]**

Every character, place and prop the episode needs, in `episodes/NN/meta.json` under `assets`, each
with its licence. The check is that every asset named in the storyboard exists in that list and
that the list carries a licence field; the licence audit itself already lives in
`photos_licences.json` and `source_check.json`.

This is the stage that catches "we cannot show this because we have no rights to it" while there is
still time to write a different beat.

### 1.3 The storyboard is fixed before render, and every beat states what it must land **[check]**

`meta.json` → `storyboard`: one entry per beat with `beat` (its job), `shot` (photo / clip /
diagram), and `understand` (what the viewer must understand by the end of it, in one sentence).

The renderer reads it; `craft_check` fails an episode whose storyboard is missing, short of the
shot budget, or has a beat with no `understand` line. Deciding during render is the failure this
prevents: a beat with no stated job becomes a beat that exists because the script had a sentence.

### 1.4 The hook earns its first two seconds **[check]**

Frame one is the picture, at full brightness, with the first caption words already on screen. No
logo, no title card, no fade from black, no intro animation. `craft_check` asserts: scene 0 is not
a diagram or a card, the first caption words appear within 0.3 s, and the first scene is at least
2.0 s long so the hook is not a flash.

### 1.5 Every beat has one job **[taste]**

Hook, turn, proof, mechanism, consequence, close. A beat that does two jobs reads as neither. The
storyboard's `beat` field names the job; whether the writing actually does that job is taste, and
stays with whoever writes it.

### 1.6 Photo, clip or diagram: the decision rule **[check when a diagram is proposed]**

- **Photo** when the subject is a thing that exists and was photographed: a person, a place, a
  document, a building. This is the default, and it is the spine of the film.
- **Clip** when the motion itself is the evidence: water moving, a machine working, a crowd.
- **Diagram** when the sentence explains a **mechanism**, a **change over time**, or a **number**,
  and no photograph can show the causal link. A diagram is not a decoration and never replaces a
  photo that carries the story.

The card is only allowed if it is **correct** (§1.7). If it cannot be made correct from the sources
we have, that beat keeps its photo. `diagram.validate()` is the gate; an invalid card is dropped at
planning time, not fixed at render time.

### 1.7 A mechanism must be staged so it is understood, not merely shown **[check]**

He has two standing complaints: lame animation, and mechanism motion that is physically wrong. The
rule that answers both: **the card must obey the physics of the thing it draws, and it must show
the causal step, not the result.**

- Water in a lift gains height at every stage and the arrows point uphill, because that is what a
  pump does. A lift that ever goes downhill is wrong even if it looks fine.
- A bore advances from its portal, monotonically, at constant section, with the machine at the
  face. A tunnel that grows from both ends at once is a different (and false) claim.
- An arch built from two banks meets at the crown, and the deck hangs below the crown.
- A reservoir that fills in stages never falls between stages, and its last stage equals the level
  the dam actually holds.
- A comparison of two numbers is drawn as two lengths proportional to those numbers, with the unit
  stated, and never as two equal bars with different labels.

`tools/render/diagram.py` implements these as validators over the card's own data, so the check is
about the claim and not about the pixels.

### 1.8 The stages are rules, not people **[check]**

Our pipeline already has the stages; this makes each stage's decisions explicit and checkable,
which is the only part of the reference studio's method that transfers to us:

| Stage | Decides | Writes | Nobody else may |
|---|---|---|---|
| Look | style, palette, accent, type | `production_config.json` | change the palette mid-episode |
| Shot list | the shot budget, the beat jobs, photo/clip/diagram | `meta.json` `storyboard` | add a shot during render |
| Assets | what exists and what it is licensed as | `meta.json` `assets`, `photos_licences.json` | use an asset that is not listed |
| Cut | order, duration, seams, sound | `scenes.json` | retime a beat inside the renderer |

A stage may refuse: an unlicensed asset stops the shot, an invalid diagram falls back to its photo,
a beat over the length ceiling is split. Refusing is the cheap outcome; a plausible-but-wrong beat
is the expensive one.

---

## 2. Editing

### 2.1 Cut rhythm **[check]**

- Floor **1.2 s**, ceiling **7.0 s** per shot. Below the floor the eye cannot land; above the
  ceiling the film stalls. (`craft_check` measures both from `durs.json`.)
- More than two consecutive shots of the same kind is a warning, not a failure: consecutive
  photographs are the spine of an archival film. What must vary is the camera move, so the cut has
  a reason to exist.
- The average shot length must sit inside the budget in §1.1.

### 2.2 The seam rule **[wired in spirit, taste in execution]**

From HyperFrames' motion doctrine: **how a shot exits decides how the next one enters**. The eye
carries momentum across a cut, so a shot that pushes right hands off to a shot that continues right,
and a shot that drifts up hands off to one that keeps rising. Our camera presets already do this
(`push_in`, `drift_out`, `pan_*` alternate rather than repeat), and cards inherit it: every insert
and every diagram enters from below and leaves upward, so the film has one current.

Cut on motion, never on stillness. A held frame that goes still and then cuts reads as a mistake.

### 2.3 Transitions **[taste, with a mechanical default]**

The default is **no transition**: a hard cut on the beat. A transition is allowed only when it
carries meaning (a wipe that follows a river, a match cut between two shapes). Decorative
dissolves, spins and zoom-blurs are what make a film look assembled rather than made, which is the
thing he objects to.

### 2.4 Audio **[check for presence, taste for placement]**

- A cue lands **on** the cut, not before it. A whoosh that arrives early announces the edit; one
  that lands with the picture is the edit.
- **Silence is an instrument**: drop music under the turn, let one line sit dry, then bring it back.
  `build.py` already supports a music drop; the taste is when to use it.
- Density follows the style preset: a quiet archival film gets a boom and a riser, not a hit on
  every cut.

### 2.5 The ending **[check]**

No end card, no outro, no "follow us". The last frame returns to the first picture so the film
loops without a seam. `quality_gate` already asserts the absence of an end card; the loop is
checked by comparing the first and last frames.

---

## 3. Modern motion

The vocabulary worth having. Each item says what it is for and whether we have it.

### 3.1 Word-level captions **[wired]**

One text layer, 72 px, centred on the band, chunked to three words or fewer, with the key word in
the accent. This is his rule and it overrides every caption style in the source repos (§6).

### 3.2 Kinetic type **[taste]**

On the beat that carries the claim, one word can be set at display size in the caption layer, with
the chunk stepping out of the way, so there is still exactly one text layer. Use it where the
sentence has a hero word; never twice in a row.

### 3.3 Counters **[wired]**

A number that matters counts up as it is spoken, in the caption layer's accent, and stops on the
real figure. A counter that overshoots and settles is a lie about the number; it stops where the
number is.

### 3.4 Lower thirds **[wired where needed]**

Names, dates and credits sit in the smallest legible size, in one line, and never compete with the
caption band. Our photo credit does this already.

### 3.5 Diagram animation **[wired behind the switch]**

Three styles ship: **paper collage** (cut shapes, paper ground, ink type), **flat glowing vector**
(dark ground, one bright accent, soft glow), **blueprint** (drafted lines, grid, dimension marks).
A card is 4-8 s, one idea, fixed canvas, and it enters and leaves with the film's current. Cards
are drawn from primitives, never stock.

### 3.6 What makes a video look assembled rather than made **[taste, with a short list]**

- stock transitions and stock whooshes;
- idle wobble: motion that breathes instead of performing (HyperFrames' ban, §6);
- an accent colour that changes between beats;
- type that sits still while the picture moves under it;
- more than one text layer, or a caption that does not change while the sentence runs;
- a card that shows a result without the step that causes it.

---

## 4. What stayed taste

The pipeline does not decide these, and should not: which word is the hero word; whether a beat
earns a diagram at all; the style choice per film (his "wherever necessary"); the transition, if
any; when to drop the music; how long to hold on a face; whether a number is worth a counter. Each
is a judgement made at the shot-list stage and recorded in the storyboard, so a later reader can
see the decision even when they disagree with it.

---

## 5. Sources

- **iart-ai/motion-skills** (MIT): `motion-art-direction`, `animation-principles`,
  `chart-animation`, `animated-infographic`, `explainer-video`. Gives the animation principles and
  the chart/infographic grammar our cards use.
- **heygen-com/hyperframes** (Apache-2.0): `.claude/skills/motion-doctrine`, `cut-the-curve`,
  `captions-overlay`. Gives the seam rule (exit vector decides entry), the ban on idle wobble, and
  the seam gate.
- **kurbaitaev/ghost-editor** (MIT): `references/styles.md` and `recipes/{kinetic-doc,data-story,
  swiss-grid,caption-news}`. Gives the style-preset idea (a style sets look, not beats) and the
  beat grammar.
- **browser-use/video-use** (MIT): edit rules for cutting a recording to its beats.
- **kajisho5/ffmpeg-skill** (MIT): encode mechanics (crf, preset, pix_fmt) that `spec.py` already
  follows.
- **His instructions, Dec 2026**: the caption rules, "wherever necessary", animations between
  photos rather than instead of them, mechanism motion must be physically right, and the
  studio-carousel method (shot budget, asset list, fixed storyboard, stage separation) with its
  tooling ignored.

## 6. Where sources disagree, and who wins

1. **His caption rules win over every caption style in the repos.** HyperFrames' `captions-overlay`
   and ghost-editor's `editorial`/`kinetic` presets both want animated, per-word, sometimes
   multi-element captions. We take their timing and hierarchy ideas and none of their layering: one
   text layer, 72 px, centred, amber key word.
2. **No idle wobble wins over the animation principles' "secondary motion".** The principles allow a
   gentle float to keep a frame alive; the doctrine bans motion that performs nothing. We keep the
   frame alive with a slow push-in on the whole picture (one continuous camera move), not with
   elements breathing in place.
3. **A hard cut wins over a transition.** Both hyperframes and ghost-editor ship transition
   catalogues; both say the cut is the default. We take the seam rule and leave the catalogue.
4. **A photo wins over a diagram** whenever the diagram cannot be made correct from our sources.
   This is his rule and it outranks the explainer repos' preference for a drawn card on every
   abstract beat.
