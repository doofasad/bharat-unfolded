# Reference material for the writer: the five AI documents, filtered

Five documents arrived from the owner's AI batches. Each holds 10 episode ideas with a hook, facts
with source links, a Hindi script and a scene list. This file keeps only what a verified fact backs,
so the writer can reuse phrasing and structure without inheriting an invented claim.

The rule: a line is **kept** only when every claim in it is backed by a fact in that episode's seed
(`content/topics/<slug>.json`), and every seed fact used here passed the live two-publisher check.
A line that is backed but badly worded for the voice is **adapted**. A line with any claim no fact
backs is **dropped**, with the reason.

Only four of the fifty topic sections map to a seeded episode today: Atal Setu (04), Bogibeel (05),
Dhola-Sadiya (06) and Atal Tunnel (03). The Atal Tunnel seed is parked after its last run, so its four
scripts are listed but not judged.

## What was pulled in

| | |
|---|---|
| documents read | 5 (Wabi PDF, Gemini PDF, Grok DOCX, ChatGPT DOCX, Thaura PDF, the fifth batch, added_by thaura) |
| topic sections | 50 |
| topic sections with a seeded episode | 4 |
| scripts judged | 6 |
| narration lines judged | 54 |
| lines kept as written | 46 |
| lines kept with wording changes | 2 |
| lines dropped | 4 |
| hooks kept | 3 of 6 |
| series closers (boilerplate, not judged) | 2 |

The kept lines also sit in `content/reference/kept_lines/<slug>.json`. The writer reads that file
for the episode it is drafting and may reuse or rephrase those lines, which is the reliable way to
reach the 450-character floor without inventing anything.

## 04 Atal Setu: Mumbai Trans Harbour Link

**Hooks.** Thaura: "A bridge so long it halves a two-hour drive", dropped: two hours to 20 minutes is
not halving. Wabi: "21.8 km bridge cuts 90 minutes to 20", dropped: the verified fact says about two
hours, not 90 minutes. Usable hook material: "समुद्र के ऊपर तैरता भारत का सबसे लंबा समुद्री पुल" (Thaura, line 1).

**Thaura script, all 8 content lines kept.** समुद्र के ऊपर तैरता भारत का सबसे लंबा समुद्री पुल / महाराष्ट्र
में यह पुल मुंबई से नवी मुंबई शहर जोड़ता है / कुल लंबाई 21.8 किलोमीटर / 16.5 किलोमीटर हिस्सा समुद्र के ऊपर /
12 जनवरी 2024 को प्रधानमंत्री ने उद्घाटन किया / सफर दो घंटे से घटकर करीब 20 मिनट / भारत का सबसे लंबा सी ब्रिज /
जापान की सहायता एजेंसी के वित्तपोषण से बनाया गया. Its closing praise line (खूबसूरत सफर) is allowed but adds nothing.

**Wabi script.** Kept: lines 1, 2, 3, 6, 7 (location, 21.8 km, 16.5 km over the sea, 12 Jan 2024,
13 Jan 2024 traffic). Adapted: line 5 "यह छह लेन की पुलिया है", छह लेन is backed but पुलिया means a culvert;
use "इस पुल पर छह लेन हैं". Dropped: line 4 (5.5 km on land, no verified fact and it contradicts the
21.8 minus 16.5 arithmetic), line 8 (cost Rs 17,840 crore, not in the seed and both its publishers refused
the live check), line 9 (90 minutes, the fact says about two hours).

**Scene list to copy.** Wabi labels each scene with the script line it covers ("2. Aerial bridge shot,
script line 2, 21.8 km"). Thaura names the actual asset per scene. Wabi's labelling is the better habit:
it keeps a later rewrite from orphaning a scene.

## 05 Bogibeel Bridge

**Hooks.** Wabi "Two decks: train below, road above" kept. ChatGPT "इस पुल पर सड़क भी है और रेलवे लाइन भी!"
kept. Both rest on the two-deck fact.

**Wabi script.** Kept: lines 1 to 7 (Brahmaputra, Dibrugarh-Dhemaji, 4.94 km, 25 December 2018, two rail
tracks below, three-lane road above, cost 5,920 crore). Adapted: line 8 "यह रेल सड़क पुल के रूप में विशेष है"
is vague; the seed now backs the stronger "भारत का सबसे लंबा रेल-सड़क पुल". Line 9 (rail and road run
together) is a plainly implied consequence, allowed.

**ChatGPT script, all 9 lines kept** once construction start was verified: it adds "इसका निर्माण अप्रैल 2002
में शुरू हुआ था", which the seed now carries as a fact (Wikipedia says April 2002; The Hindu and Indian
Express both carry 2002).

## 06 Dhola-Sadiya (Bhupen Hazarika Setu)

**Hooks.** Wabi "Six hours becomes one hour" kept, it is the seed's own figure. Thaura "Nine kilometres of
bridge over a river that floods" dropped: nothing in the facts says the river floods.

**Wabi script, 8 of 9 lines kept.** असम और अरुणाचल को जोड़ने वाला पुल / 9.15 किलोमीटर लंबा / लोहित नदी के ऊपर /
26 मई 2017 को उद्घाटन / पूरी लंबाई 28.50 किलोमीटर / छह घंटे का सफर अब एक घंटे / 165 किलोमीटर दूरी कम /
नाम भूपेन हजारिका सेतु. Dropped: line 9 "अब हर मौसम में आवागमन होता है", no fact says it is all-weather.

**Thaura script, all 8 content lines kept.** Same facts, plus the naming line "इसे भूपेन हजारिका सेतु के नाम से
भी जाना जाता है" and the Lohit as a tributary of the Brahmaputra, both now in the seed.

## 03 Atal Tunnel: parked, not judged

Four documents carry an Atal Tunnel script (Wabi ep 7, Grok ep 1, ChatGPT 1, Thaura 1). None is judged
here because the seed is parked after its last run failed on an unsupported premise. Two of those lines
are exactly the hazard that parked it: Wabi line 4 "सबसे लंबी राजमार्ग टनल मानी जाती है" (the superlative
needs its qualifier and a fact) and Thaura "इसे बॉर्डर रोड्स ऑर्गेनाइजेशन ने बनाया" (who built it is not in
the seed). Do not reuse any of them until the seed's facts are rebuilt and re-checked.

## Structure worth copying

- One scene per narration line, and the scene carries the line's fact. All five documents do this; it is
  why a rewritten script still renders.
- Hook as a statement with a figure or a contrast, never a question. Grok and Wabi both write statements.
- Order: what and where, then when, then the record or the mechanism, then the payoff (time or distance
  saved). Wabi's Bogibeel and Dhola-Sadiya scripts follow it exactly.
- Gemini's format is the most production-like (title, hook, facts, script, visuals, scene list, why it
  works) but its ten topics have no seed yet, so nothing of its prose is kept here.

## Provenance

The five source documents are the owner's, not this repo's: Wabi (`file-4622a6f8.pdf`), Gemini
(`file-7fb44600.pdf`), Grok (`file-0a2cab4c.docx`), ChatGPT (`file-8d284ed2.docx`) and Thaura
(`file-46067904.pdf`, the fifth batch, added_by thaura). They are not committed to the repo. Their facts
were re-checked against the live publishers before any line was kept; where a document's own source was
refused by the live check (PIB, PMO, NDTV and MMRDA refuse this runner), a second publisher had to carry
the fact on its own.
