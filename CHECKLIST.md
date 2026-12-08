# Bharat Unfolded — defect registry & pre-flight checklist

Every defect caught during Pamban v1–v7, what caused it, and how it is now
caught automatically (or flagged for manual review) on every future video.
Gates run in CI on every render: `1-validate` → `3-voice` → `4-render`
(engine → overlays → **motion check** → build → **quality gate** → **frame gate**).
A video is not deliverable while any gate is blocked.

## Automated checks

| # | Defect (where it bit us) | Root cause | Automated guard | Where |
|---|---|---|---|---|
| 1 | Grey veil / low contrast, worst on sepia scenes (v5) | Old sepia photos lost contrast under the dim layer | Engine boosts contrast (2.0 sepia / 1.2 photos); gate fails a washed-out scene (low std, high mean) | `tools/render/engine.py`, `tools/frame_gate.py` |
| 2 | Captions overflowing frame edges (v4) | Single-line captions wider than the frame | Engine wraps to two balanced lines when wider than W-160; safe-margin constants asserted | `tools/render/engine.py`, `tools/quality_gate.py` |
| 3 | Devanagari shaping broken — dotted-circle placeholders, split combining marks (v6) | Caption chunks were strings; drawing char-by-char killed raqm shaping | `chunks()` asserts word lists only; frame gate checks subtitle presence/legibility; full-res caption audit stays manual (item 12) | `tools/render/engine.py`, `tools/frame_gate.py` |
| 4 | Static-hold scenes (v3–v5) | Long stills with no motion | Per-scene frozen-hold metric; >55% frozen = WEAK = render blocked | `tools/frame_gate.py` |
| 7 | Overlays frozen on their last frame past scene 0 — EOF repeat (all renders up to v6, incl. delivered Chenab v3) | Composite fed overlay .mov without a time offset, so every overlay repeated its final frame | `build.py` applies `-itsoffset {scene_start}` per overlay input; animated scenes must show motion energy or the render blocks; overlay-level motion re-verified pre-composite | `tools/render/build.py`, `tools/frame_gate.py`, `tools/motion_check.py` |
| 8 | Partial overlay re-run clobbered `overlays.json` (v6 CI) | Overlay runner overwrote the manifest with only the scenes it rendered | Manifest is merged (previous ∪ newly rendered) | `tools/render/overlays.py` |
| 9 | Blocked render uploaded no artifact, so the failure couldn't be inspected (v6 CI) | Upload step only ran on success | Artifact uploads `if: always()` | `.github/workflows/4-render.yml` |
| 10 | Diagram clashed with a busy photo backdrop; headline pill hid the raised span (v6) | Lift diagram drawn over a real photo | Lift scenes must not carry a photo (validate blocks); diagrams sit on a plain dark backdrop | `tools/validate.py`, `scenes.json` |
| 11 | Factual figures not tied to sources (16 workers, 58 km/h wind limit, 1914 date caveat) | Claims without distinct publishers | Every fact needs 2 distinct publishers or validation blocks; 1914 date carries an on-screen caveat by design | `tools/validate.py`, `meta.json` |
| 13 | Animation motion physically wrong — Scherzer leaf swung DOWN below the waterline like a falling plank, and only ONE half of the span moved (v7, two owner reports) | Rotation sign error (leaf rotated the wrong way about its heel); diagram drew a single leaf instead of both halves opening mirrored from the centre gap | Per-scene motion asserts: tracked colour may not cross a forbidden line (no span colour below the waterline y) at any sampled timestamp; `mirror_motion` assert requires the left AND right halves of the overlay to each show real motion; overlay must show real frame-to-frame motion. Multi-timestamp frame strip audit stays manual (item 12) | `tools/motion_check.py`, `scenes.json` `overlay.asserts` |

## Manual checks (run before every delivery; owner wants zero errors)

| # | Check | Rule |
|---|---|---|
| 5 | People in frame / wrong-theme photo | Rejected a ship-deck crew photo (v6→v7). Prefer clean no-people frames; no PM/minister/political footage; official railway/PIB media first |
| 6 | Outline / callout sits on the intended element | S1 outline missed the truss (v6). Highlights are frame-fixed: use static Ken Burns framing (or zoom-to-focus) when a callout must sit on a target; verify at full res |
| 12 | Full-res audit of every scene, several timestamps | People, captions (shaping, wrap, overflow), outlines, overlaps, motion plausibility. Check the COMPOSITE, not parts — v6's frozen overlays were masked by photo motion and looked fine standalone |
| 14 | Media sourcing priority | Official video footage first, photos second (owner rule, Dec 8). Free licence per item, credit on screen + in description, licence evidence in `photos_licences.json`. Credit alone is not permission. No news-site scraping, no YouTube downloads, no outside contact |

## Delivery gates (unchanged)

- Script approved by the owner before any voice generation (one Sarvam generation per approved script).
- Final video approved by the owner before posting; posting = explicit yes per episode, public at once.
- Re-renders reuse the same audio: zero Sarvam calls, local test first, one CI run.
