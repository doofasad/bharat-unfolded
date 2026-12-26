# Bharat Unfolded, animation style spec (v0.1, from the December 2026 style study)

Seven rules, each one something a renderer can implement. Sources are named with their licence.
Nothing here is about tooling: every rule is a decision about motion, timing, type or colour.

| # | Rule | What a renderer does | Where it comes from | Licence |
|---|------|----------------------|---------------------|---------|
| 1 | **One current, one seam** | Pick one axis+direction per film (UP for 9:16). Every scene boundary: exit `power4.in` 0.34 s to −150 px, hard cut, entry `power4.out` 0.43 s from +150 px, opacity never dips. Max two boundary types per film. No crossfades, no dissolves. | HyperFrames `motion-doctrine` + `cut-the-curve` | Apache-2.0 |
| 2 | **One accent, one meaning** | Ground and accent come from the subject, never the default dark-navy/neon: paper `#F2ECE1`, ink `#17130E`, one accent `#C4651B` used only for the causal object and the key word. No glow, no gradients, no shadows. | iArt `motion-skills` ("the look: the chart is the film") + ghost-editor Kinetic doc invariant 9 | MIT |
| 3 | **Type is the emphasis, one layer** | The caption is the only text layer: Inter 600, 72 px, centred, key word Inter 800 in the accent. At most once per film, a key word is promoted to display scale (Oswald 700 caps, ~200 px, accent) for one beat with the caption cleared. Never two text layers at once. | ghost-editor Kinetic doc invariants 2–4 + HyperFrames `captions-overlay` (rail-first, embed scarce) | MIT / Apache-2.0 |
| 4 | **The subject fills the frame; the camera moves by intent** | Size the subject to ~80 % of frame width by arithmetic, not by default sizes. One slow push (1.0 → 1.10 over 0.6 s) per beat instead of a new layout. Never a centred heading over empty ground. | iArt `explainer-video` / `chart-animation` + ghost-editor Swiss Grid invariants 2, 7 | MIT |
| 5 | **Numbers count what is on screen** | Any number is a pure function of the frame, eased `easeOutCubic`, rounded, `tabular-nums`, and it counts something the viewer can see (here: 8 squares melting). No number the story has not established. | iArt `chart-animation` counters + ghost-editor Data Story invariant 3 | MIT |
| 6 | **Carriers, not replacements** | When one idea replaces another the same object changes: the melting square grows into the egg, the egg shrinks into the microwave window, the microwave docks into the middle slot of the row. No fade-to-fade element swaps. | HyperFrames `motion-doctrine` ("carriers") + ghost-editor Kinetic doc | Apache-2.0 / MIT |
| 7 | **Perform, never idle; loop on the last frame** | Beat = 3.6 s (108 frames @30). Arrival stagger ≤ 0.5 s. Through the hold the frame keeps working (drip grows, squares melt, wave fronts travel). One 0.5 s stillness before the payoff. The final frame is the exact first frame so the Short loops. | iArt `animation-principles` + HyperFrames "no idle wobble" + his own loop rule | MIT / Apache-2.0 |

## Left alone, and why

- **remotion-dev/remotion + remotion-dev/skills**, tiered licence: free for individuals and teams of ≤3, paid above (checked 2026-12-25). Fine for Niyaz's own channel, not for a client deliverable without a licence. The skills repo carries no licence file of its own, so its text is not copied either.
- **browser-use/video-use**, the taste is talking-head editing (transcript-driven cuts, filler removal, subtitle rules), not motion design; it also needs an ElevenLabs key. Nothing in it makes a better animation frame.
- **AgriciDaniel/claude-shorts**, TikTok caption presets (72 px uppercase, word-pop, active-word colour). Our caption rule already sits in that genre; its Bounce style (Bangers 84 px, rotating colours) would break rule 2.
- **CloudAI-X/threejs-skills**, a 3D capability, no taste layer. Worth revisiting only when a story needs a 3D object, not for style.
- **kajisho5/ffmpeg-skill**, an ffmpeg wrapper; encoder, not style.
- **iArt gallery films**, made by their hosted model, not reproducible from the skills. Copy the rules, not the films.

## The sample

`out/bharat-animation-sample.mp4`: 18.0 s, 1080×1920, 30 fps, h264, 1.4 MB.
Source: `index.html` (frame-driven: every state is a pure function of the frame number), captured with `render.mjs`.

## Motion inserts in the renderer

The style above was proven as a standalone 18 s piece. It now lives in the real renderer as one
switch, default off, so the daily post renders exactly as it did before.

- Switch: `enable_motion_inserts` in `content/production_config.json` (env override
  `BU_MOTION_INSERTS=1` for a one-off test render).
- Off: `visual_director.py` writes no inserts and `engine.py` draws the still for every scene,
  unchanged.
- On: a scene may be written with `"kind": "motion"` and a `spec`. `engine.py` then draws the
  insert from `tools/render/motion.py` instead of the still, and skips grade, dim and credit for
  that scene. Everything else (voice, music, SFX, captions, gates) is the same path.
- Insert types: `unit_chart` (n of m as counted marks), `word_origin` (a root word and what it
  became), `bar_compare` (two lengths, drawn as lengths and nothing else).
- One text layer holds on inserts too. An insert with a promoted word sets that word in the
  caption layer and draws no type of its own. An insert without one carries its own type and the
  caption steps out for that scene. Never both.
- Photos and clips stay the spine. An insert earns its place only where it explains a mechanism,
  a change over time, or a number. At most two per episode, never on the hook or the last line,
  never consecutive.
