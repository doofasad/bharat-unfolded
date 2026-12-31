# The house style

One page, assembled from what is already on disk rather than invented: `docs/STYLE.md` (the seven rules
from the December 2026 style study, each with its licence), the fmtimeline reference he approved on
27 December ("Can all my videos to be like this... From now?"), the design-lessons tracker, the two
treatments built tonight, and the retention constraints set on 31 December. Where two of them disagree,
the choice and the reason are stated rather than blended.

## The style in seven lines

1. **Motion on frame one.** Nothing opens on a still. The first frame is already moving: the card is
   being drawn, the name is being typed, the arrow is travelling. No lead-in, no black, no logo.
2. **One accent, one meaning.** The accent marks the thing the episode is about and nothing else: the
   amount, the name, the word that carries the lie. One accent per film, never two. Everything else is
   ink on ground.
3. **The real thing fills the frame.** A phone screen, a card, a hand, a message. Never a gradient with
   a headline over it. The subject is sized to the frame by arithmetic, roughly 80% of the width, and
   the camera moves by intent (one slow push per beat) instead of re-laying out.
4. **The screen is black, the drawing is bright.** Ground `#0A0C12`, ink `#E2EEFF`, accent amber
   `#FFB214`. No glow on type, no drop shadows, no gradients behind text.
5. **Type is one layer.** Captions are one word at a time, upper case, letter-spaced, centred on the
   caption band. The word that carries the number or the lie takes the accent. A drawn card may carry
   its own labels; nothing else writes on the frame at the same time.
6. **Boundaries are cuts, not dissolves.** Every scene boundary exits fast and enters from the same
   direction, with no crossfade and no dip to black. Two boundary types per film at most.
7. **The loop closes.** The last frame is the first frame. No end card, no sign-off, no follow ask. The
   countermeasure is the last beat and the video returns from it to where it started.

## Retention rules, which outrank the look

- Something is already moving when the video starts.
- No frame is still for more than half a second.
- The title is the fraudster's own sentence, spoken as the first line, over moving content.
- Captions are one word at a time.
- The last frame joins the first.

A title card is the most expensive mistake available here: it spends the only three seconds that decide
whether the video is watched on something that is not the fraud. If a title appears at all it appears
over a moving frame, never on its own.

## What the measured spec adds

The measured spec for @mindblowinganimatedfacts (checked 28 December 2026, from files rather than memory) was
the one source missing from the first version of this page, and it is the one he named. Read against the rules
above, it covers four of them and adds five, and it contradicts this page in two places. Everything below is
measured: 91 storyboard frames at 2 s on one film, 93 at 1 s on the other, and 899 frame-difference samples.

**Already covered:** hard cuts and no dissolves; the loop back to the first frame; one accent word against
plain type; no presenter, subject centred, type upper third and caption at the foot.

**Added, and now rules:**

- **A graphic event every two to six seconds inside a card, while the plate under it barely moves.** Measured:
  the frame-difference over two seconds of a still-with-push-in is 0.03 to 0.05, against 0.13 to 0.19 wherever
  text changes. The text is the edit. A card that shows a drawing and then holds it is not the format.
- **One device may carry a long stretch.** A single 24-hour clock dial with a sweeping arc and a running
  counter runs 56 seconds of a 180-second film. A card does not need a new idea every beat; it needs one idea
  that keeps developing.
- **A full-frame flash to a warm light colour at section breaks, one or two frames, not a dissolve.** This is
  the section marker, and it is also a hard visual change the frame-difference measures can see.
- **Kinetic type as the motion vocabulary:** numbers counting up, words popping in, a glow on the key word,
  and vector sweeps (an arc, an expanding ring, a stair rising). Not camera moves on a static drawing.
- **Metaphor first, number second.** The physical image arrives after the arithmetic, as the thing that makes
  it land, not before it as decoration.

**Contradicted, and what I chose:**

- **Captions.** The spec measures one line, sentence case, white at about 85%, 40 to 46 px on a 1080-high frame,
  at about 83% height, with no box and no scrim, and one word in amber. This page had capitals at 76 px with a
  dark box behind them, sitting at 65% height, because I was solving a caption landing inside a drawing.
  **Chosen: the spec's placement and size, with the owner's one-word-at-a-time rule kept.** One word at a time
  at 83% height, sentence case, no box, one word in the accent. It is lower than the drawing, so it cannot
  collide with it, and the box was a workaround for a placement problem rather than a style.
- **Sound.** That channel is a silent film with captions: three windows analysed, no speech, a continuous music
  bed at -16.7 and -20.9 dB mean, and the words live on screen. This channel has a voice. **Chosen: keep the
  voice.** It is the owner's channel and his episodes have spoken since the first one; the silent format is a
  real option and it removes a whole step, and it is his decision, not a style call I should make in a page.
  What the spec does give us either way is that the words have to work with the sound off, which is a test the
  drawings now have to pass.
- **Headline type.** Its headlines are 3D-extruded with a bevel and a soft shadow, which needs Blender or a paid
  template. **Chosen: flat heavy type.** It is free, it renders on the runner tonight, and the extrusion is the
  one thing in that spec money would buy.

## Where the sources disagreed, and what I chose

**Paper against black.** `docs/STYLE.md` rule 2 sets a paper ground (`#F2ECE1`) with ink and one
terracotta accent, and no glow. The channel's own card ground since December is near-black, tonight's
card is black, and the retention rule asks for one word at a time on black. **Chosen: black for the fraud
series.** A fraud is watched at night on a phone, and the drawn card is a screen inside the viewer's
screen; paper reads as a document, which is the wrong object. Paper stays available for a history card
through the `variant` field, which already exists and has to state why.

**Statement headlines against no title card.** The fmtimeline reference leans on a statement headline and
beat chips. The build rules say no title card, and the retention rule says the first line is the
fraudster's sentence. **Chosen: no headline card.** The quoted sentence is spoken and shown as a chip over
a moving frame; a chip is a label on the action, a headline card is a replacement for it.

**Type size.** `docs/STYLE.md` rule 3 sets 72 px Inter 600 centred with an 800 key word; the treatments
set 58 px letter-spaced caps. **Chosen: the treatments, at the top of their range.** One word at a time
means a word can be set larger than a line can, so the word is 72 px in caps with 3.5 tracking, and the
accented word keeps the accent rather than gaining weight, because weight at this size stops reading as
emphasis and starts reading as a different typeface.

**Stillness before the payoff.** Rule 7 asks for a half second of stillness before the payoff; the
retention rule forbids a still frame for more than half a second. **Chosen: both, by making the still
move.** The beat holds its composition for half a second while something inside it continues: a caret
blinks, a name keeps sliding, an arrow keeps travelling. The composition rests; the frame does not stop.

**Chips, callouts and arrows.** The fmtimeline reference uses all three and the design lessons agree with
them (label the thing, point at the thing). **Kept, with one limit:** a chip or callout may only point at
something drawn on the card. A callout that explains in words what the drawing failed to show is a
caption wearing a box.

## What this means for the renderer

The card is the unit. A card fills the frame (170 to 1500), draws one idea from primitives, labels it in
its own words, and carries its source in the footer. The caption layer owns the spoken words and never
duplicates the card. The treatment decides type and motion. The loop decides the last beat.

Nothing in this page is a new gate. It is the look, written down, so the next twelve cards are drawn to
it instead of to whoever built the last one.
