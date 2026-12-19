# Bharat Unfolded - what a script must have

Most rules on this page are enforced by code: `tools/draft_episode.py` refuses a bad draft
before it writes anything, and `tools/validate.py` (gate 1) refuses the episode again before the
voice stage. Each section says which parts are code and which are instructions to the writer that
no gate checks yet. If this page and the code ever disagree, the code wins and this page gets
fixed. Character counts are characters as written, Devanagari included.

## 1. Shape: nine lines, always in this order

| line | job | rule |
|---|---|---|
| 1 | hook | one surprising sentence, 60 characters or fewer |
| 2 | what it is | plain statement of the thing |
| 3 | where and when | place and opening year |
| 4 | fact | one verified figure |
| 5 | fact | one verified figure |
| 6 | fact | one verified figure |
| 7 | fact | one verified figure |
| 8 | twist | why it matters, or what it cost |
| 9 | closer | fixed sentence, see below |

The gate accepts nine lines, or ten when the writer puts the closer on its own line. If the closer
is missing it is appended, so line 9 is never written by hand. Line 1 must not open with a
question or a greeting: the gate rejects that. One script = one idea. A second idea belongs in
the next episode.

The closer, exactly:

```
कल मिलते हैं Bharat Unfolded की अगली कहानी के साथ। Funda Mentality को फ़ॉलो करें।
```

## 2. Character limits

| what | limit | where it is enforced |
|---|---|---|
| whole script, all lines added together | 450 to 750 characters | `validate.py` and `draft_episode.check_lines` |
| the same total, asked of the writer | 500 to 700 characters | drafting prompt |
| line 1, the hook | 60 characters or fewer | `check_lines` |
| any single line | 130 characters or fewer | `check_lines` |
| the same single line, asked of the writer | under 120 characters | drafting prompt |

Below 450 the Short reads thin and the voice track leaves dead air before the end card. Above
750 the narration runs past the 45 to 60 second slot. A line over 130 characters cannot fit one
subtitle at the size the renderer uses.

## 3. The hook

- One sentence. The surprising part comes first, the explanation second.
- 60 characters or fewer, and the gate rejects a longer hook. This is the rule the four AI
  documents broke worst: Gemini's hooks ran 128 to 187 characters, which is a paragraph, not a hook.
- The gate also rejects a hook that opens with a question ("क्या आप जानते हैं") or a greeting.
- A number is allowed only when a verified fact supplies it.
- No question openings ("क्या आप जानते हैं"), no "इस वीडियो में", no "आज हम जानेंगे", no greeting.
- Name the thing or name the comparison. "बादलों के ऊपर रेलवे पुल" works at 24 characters;
  the same idea with "एफिल टॉवर से पैंतीस मीटर ऊँचा" attached needs 90 and has to be shortened
  or moved to line 8.

## 4. Numbers: digits, never words

- Write figures as digits: `21.8`, `1,340`, `92`, `2020`. Not `पैंतीस`, not `सौ`, not `लाख`.
- The gate fails any line that carries सौ, हज़ार, हजार, लाख, करोड़ or अरब without a digit in
  the same line, and no automated check can verify a number written as a Hindi word. Gemini's
  set used 89 number words and 105 digits, and the words are the half nothing could check.
- Every digit in the script must already appear in the seed: in a fact's `value` or `claim`, in
  the title, or in `allowed_numbers`. Commas and spaces are ignored when matching, so `2.08` and
  `2,08` are the same figure but `2.1` is not `2.08`.
- Do not convert units, do not round differently from the source, do not add a figure "about"
  a fact. If the seed does not carry it, the line does not say it.

## 5. Facts behind the lines

A script can only say what its seed proves. Before drafting:

- Every fact has two sources from two different publishers. Two pages on the same site count once.
  Costs, capacities and any figure the story rests on need both. A date, a timeline or a similar
  identifier may rest on one credible publisher, and the seed records which. Where two publishers
  disagree only slightly, the figure from the original statement - the primary or earliest-published
  source - is the one used, and the seed records that too. A material disagreement holds the episode.
  The full rule, with the rest of the gates, is in `docs/GATES.md`.
- Each source URL actually contains the figure or the quoted sentence when fetched live
  (`tools/verify_sources.py`). A URL that loads but does not carry the number fails.
- No blog posts, no forums, no aggregators, no news-site scraping. Official and PIB first.
- A fact that fails is dropped from the seed. It is never softened into "about" or "nearly".

## 6. Language and voice

- Devanagari Hindi, calm documentary narrator, short sentences, one thought per line.
- Common English engineering words stay in Latin script: vertical lift, sensor, cable-stayed,
  engineering, tunnel boring machine.
- Speakable words only. The voice is a Hindi text-to-speech engine and every line is read aloud:
  plain Hindi words, no long compound words (nothing over 18 characters), no unusual
  transliterations of names, and no English phrase sitting inside a Hindi sentence. A word the voice
  garbles costs the episode its clarity, so it counts against the reviewer score.
- No markdown, no numbering, no emojis, no hashtags, no em dash, no "नमस्कार दोस्तों".
- Do not repeat the same sentence shape twice in a row. Four fact lines that all start with
  "यह पुल" read as a list, not a story.

## 7. Credits and design rules that travel with the script

- Every photo carries author, licence and Commons page. Allowed: CC0, CC BY, CC BY-SA, public
  domain, GODL. Share-alike is allowed with no manual approval; the credit and the licence URL go
  into the description. Non-commercial, no-derivatives and unclear licences are refused.
- The photo credit is printed on screen as `फ़ोटो: <author> (<licence>)` and repeated in the
  description with the licence URL and the Commons page.
- No political figure in any frame, ever, whatever the licence says.
- Music credit is required (currently "Documentary" by AtlasAudio, Pixabay Content License).
- A lift or diagram overlay sits on a plain dark backdrop, never on a photograph.
- No AI-generated footage is ever presented as real. No YouTube downloads, no news-site video.

## 8. How a script is produced

- The writer is Sarvam-105B, temperature 0.5, asked for a JSON array of nine strings and nothing
  else. The seed's facts are the only numbers it is given.
- `FAKE_LINES=/tmp/lines.json` skips the model for local tests.
- A drafted episode is written to `episodes/<slug>/{script.json,meta.json,scenes.json}` and added
  to `content/queue.json` as `ready`. Gate 1 runs on it before any voice is generated.

## 9. Checklist before a script is committed

1. Nine lines, closer last and exact.
2. Total between 450 and 750 characters.
3. Hook 60 characters or fewer, no question, no greeting.
4. Every line 130 characters or fewer.
5. Every figure in digits, and every digit traceable to a seed fact.
6. No claim, name or date that the seed does not carry.
7. No repeated sentence shape.
8. Photos with author, licence and Commons page; music credit present.

## 10. Rejected by the owner: four hook candidates

The owner was shown these four hooks and said "skip them" (10 December 2026). They are not in the
pipeline, they are not to be offered again, and no episode is rewritten for them. Kept here only so a
future run does not rediscover them and propose the same thing. Each one also breaks the 60 character
hook limit as written and would need shortening or moving to line 8.

| topic, seed | from | the line | why it is good |
|---|---|---|---|
| Chenab bridge, `01-chenab-bridge` (published) | Gemini | बादलों के ऊपर एक रेलवे पुल, एफिल टॉवर से पैंतीस मीटर ऊँचा | the comparison does the work in one image |
| Atal Setu, `04-mumbai-trans-harbour-link` | Wabi | 21.8 km bridge cuts 90 minutes to 20 | cleanest numeric hook in any set, under 40 characters |
| Bogibeel bridge, `05-bogibeel-bridge` | ChatGPT | नदी के ऊपर सड़क, नीचे रेल | five words, visual, no number needed |
| Atal Tunnel, `03-atal-tunnel` | Grok | a 9 km tunnel that kept a pass open all year | before and after in one sentence |

## 11. What the scorecard measured

| source | script length, characters | hooks, characters | numbers written as words |
|---|---|---|---|
| Wabi | 299 to 390, under the floor | short | few |
| Grok | 264 to 492, under the floor | tightest | few |
| ChatGPT | 7 of 10 inside 450 to 750 | mixed | few |
| Gemini | 9 of 10 over 750 | 128 to 187 | 89 |

The limits in section 2 are not arbitrary: they are where the four documents lost points.
Short scripts leave the Short empty, long ones run past the slot, and spelled-out numbers put a
figure in the narration that no gate can check against a source.

## 12. The reviewer: accuracy holds it, style has to score 80

Every script is read again before anything is rendered, by `tools/review_episode.py`. It scores
the script out of 100 and the pipeline only continues at 80 or more. The score is computed in code
from what the reviewer found, so the same script always gets the same number.

Two of its findings are hard holds and are never scored, because they are accuracy rather than
style:

- a line that changes a fact's meaning: a different verb, tense, actor or date (a tunnel
  inaugurated on a date is not "completed" that year);
- a claim no fact backs: a superlative, a name, a date, an added benefit, or a premise the seed
  never gave, such as a route "closed every winter" when no fact says so.

The same is true of a figure that is not in the facts, a magnitude said in words with no figure
behind it, and the shape rules in section 1 and 2.

The 80 threshold covers wording and style only. The score is made of these:

| what it found | costs |
|---|---|
| a line a Hindi narrator would not say | -5, up to 15 |
| a name, compound word or English word the voice will garble | -5, up to 10 |
| English grammar inside a Hindi line ("north of Manali") | -5, up to 10 |
| the same photo used twice within three scenes | -5, up to 10 |
| a script that recites what the thing has instead of telling the story (`model:flat`) | -8, up to 24 |

Under 80 the writer gets the reviewer's notes and rewrites, twice at most. Still short, the
episode is parked instead of posted. The score for every episode sits in
`episodes/<slug>/review.json` and in `content/review_log.jsonl`.

## 13. Reference lines from the AI documents

`content/reference/kept_lines/<slug>.json` carries lines from the owner's AI documents that already passed
the fact check for that episode. Reuse or rephrase them; never add a claim of your own to one. If a line
needs a fact that is not in the seed, it does not belong in the script, and the seed is where it has to be
added first (`content/reference/ai-drafts.md` says which lines were dropped and why).

## 14. Titles stay English

The YouTube title (`title` in the seed, e.g. "Atal Setu: India's Longest Sea Bridge | Bharat Unfolded
#Shorts") is English, always. The on-screen title card is Hindi (`title_main`, `title_sub`). Gate 1 fails a
script whose title carries Devanagari, so a run cannot quietly switch the series to Hindi titles. Video
resolution stays 1080x1920 until the owner says otherwise.

## 15. The style reference: the ten scripts he picked

On 10 December 2026 the owner read the five AI sets and said he liked the Gemini scripts because they are
not about measurements. That set is now the style reference, and both the writer (`tools/draft_episode.py`)
and the reviewer (`tools/review_episode.py`) are told to work to it. Five things make that set different:

1. **They open on the situation, not the subject.** The name of the thing arrives in line 2 or 3, after the
   viewer wants it. The first sentence is a picture or a contrast: a pass shut six months a year, an
   unlit city, a hill that was cut from the top down.
2. **Every script has an obstacle that fought back** - the mountain, the glacier, the wind, the water, the
   rust, the distance - and says what beating it cost. A script with nothing in the way reads as a brochure.
3. **A figure is proof, never a property.** It lands inside the sentence that shows the difficulty or the
   win ("359 मीटर, यानी एफिल टॉवर से भी 35 मीटर ज़्यादा"; "जड़ पकड़ने में 15 से 20 साल"). The same figures
   listed as dimensions are dead weight.
4. **People appear in the middle lines**, doing the hard thing: engineers in the fault zone, workers cutting
   rock, villagers waiting. That is what keeps a viewer watching a documentary about a bridge.
5. **They end on what it means for people**, not on one more fact.

What is not copied from that set, because it breaks a gate: its hooks are questions and 128 to 187
characters long (the gate rejects both), 9 of its 10 scripts run past 750 characters, and it writes 89
figures as Hindi words, which nothing can check. The contrast in those hooks is what is worth taking; write
it as a statement under 60 characters. Its "like and subscribe" endings are replaced by the fixed closer.
