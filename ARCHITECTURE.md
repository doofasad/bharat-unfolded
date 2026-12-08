# Architecture

Independent stages, each a script + a workflow, chained by files in episodes/NN-name/.
Every stage runs alone (workflow_dispatch) and reads only the episode folder.

```
research -> episodes/NN/{script.json, meta.json}        (by hand, with sources)
1-validate  tools/validate.py          gate: 450-750 chars, 2 sources/fact, photo licences, music credit
2-photos    tools/fetch_photos.py      Commons download + licence re-check -> episodes/NN/photos/
3-voice     tools/voice.py             Sarvam Shubh, one request per line, 0.92x atempo -> audio/segN.wav + durs.json
            gate: approved=YES. never regenerates existing audio unless force=YES
4-render    tools/render/engine.py     base layer: ken burns + subtitles (42px yellow, soft box, white keywords) + credit
            tools/render/overlays.py   HTML/GSAP overlays per scenes.json -> WebM (hyperframes CLI)
            tools/render/build.py      concat + overlay + voice/music mix + 3s silent end card -> final.mp4 (artifact)
5-post      tools/post.py              sends to the Shorts Poster (series=bharat posts public at once)
            gate: post=yes per episode
```

Contracts (per episode folder):
- script.json: list of Hindi lines (~600 chars total). Approved by the owner before 3-voice.
- meta.json: title, facts (2 sources each), photos (author/licence/source/Commons page), music, keywords.
- scenes.json: one entry per line (+ end card): photo, ken-burns, dim, credit, overlay spec.
- photos/: licensed stills. audio/: segN.wav. durs.json: seconds per line. final.mp4: the video.

Overlay types (formats): bars/counters (C), pills/title/stamp (E), route (A), diagram (B). D (timeline) pending.
Secrets (owner adds in repo Settings): SARVAM_API_KEY, SHORTS_DRIVE_URL, SHORTS_DRIVE_TOKEN.
New episode = new folder with the three JSONs, run 1..4, review the artifact, run 5 with post=yes.
