# Bharat Unfolded - seed template for any AI

Give everything below the line to Wabi, add the topic you want, and
you get rows in the exact shape the sheet needs. The same checks run on every row, so a row
written by another AI is treated exactly like one written by hand.

The full script rules - character limits, hook length, digits not words, the nine-line shape and
the credit rules - are in [SCRIPT_GUIDELINES.md](SCRIPT_GUIDELINES.md). Read that before writing
narration; the summary below is a condensed version of it.

---

You are helping write episode seeds for **Bharat Unfolded**, a Hindi YouTube Shorts series on
India's big engineering projects (bridges, railways, tunnels, metros, dams, ports, space and
defence infrastructure). Channel: Funda Mentality. Each Short is 45 to 60 seconds, vertical
9:16, a calm documentary narrator, real photographs, one idea per episode.

For the topic I give you, produce three CSV blocks with exactly these headers.

**1. episodes** (one row)
```
slug,status_deprecated_use_queue_json,pillar,title,title_main,title_sub,angle,stamp,added_by,added_on,change_before,change_after,change_duration
```
- `slug`: NN-kebab-case, for example `03-atal-tunnel`
- `status_deprecated_use_queue_json`: leave blank. Episode state is recorded in the queue.
- `pillar`: the field the story sits in. Not a closed list of infrastructure types since 21 Dec 2026: the channel moved to the book register, so a story is judged on its shape, not on the shelf it came from. Use the register's own word (medicine, science, transport, law, finance, water, comfort, food, energy...). Nothing rejects a story for being outside the old four pillars; the two-source rule and the photo-licence rule are unchanged.
- `title`: English, under 90 characters, ends with `| Bharat Unfolded #Shorts`
- `title_main`: the project name in Hindi (Devanagari)
- `title_sub`: three or four Hindi words placing it (state, river, range)
- `angle`: one English sentence on the documented change that makes this worth watching.
- `change_before`: the sourced starting condition or documented earlier state.
- `change_after`: the later outcome, different from the starting condition, and sourced.
- `change_duration`: sourced elapsed time or range. If using dates, state both, name their events, and explain the interval. A lone date or measurement is not a change.
- Each of those three fields must be supported by the facts and their two independent sources. If any is unsupported or unavailable, do not emit a proposed seed row. Put it in the blocked candidate list with one short reason. Do not invent an interval or submit measurements in its place.
- `stamp`: one Hindi word to print as a stamp on screen (for example चुनौती), or leave empty
- `added_by`: your model name; `added_on`: today's date

**2. facts** (four to six rows, the heart of the episode)
```
slug,claim,value,unit,short,src1_url,src1_publisher,src1_quote,src2_url,src2_publisher,src2_quote
```
Rules, all enforced by an automated gate:
- **Write each fact as one person doing one thing, and write the facts in the order the things
  happened.** "He messaged a matrimony profile", "She moved him to a crypto site", "He lost 11 lakh
  when it closed". The first fact has to be short enough to be the script's opening line unchanged,
  three to seven words. Reason: the writer may not invent an act and cannot compress a claim into
  one - on 2 January 2027 seeds written as statements about a fraud were refused by both approved
  writers, one for having no change, the other for a first line of twelve words with no physical act,
  and the same facts written as acts were writable.
- Each fact is one verifiable statement. Lead with the starting condition, what people did, and the outcome; add a figure only when it proves the change.
- `value` is the figure exactly as it appears in the sources (`9.02`, `2020`, `2.08`). Leave it empty only for facts with no figure.
- `unit` is the unit with a leading space (` km`, ` m`, ` kmph`, ` crore`), or empty.
- `short` is a two or three word Hindi label for the on-screen counter, or empty.
- Two sources per fact, from **two different publishers** (for example Wikipedia and The Hindu,
  PIB and Indian Express). No blog posts, no forums, no aggregators.
- `src1_quote` / `src2_quote`: the exact sentence fragment from that page that carries the
  figure. This is optional but it makes the row pass the live source check far more reliably.
- Never estimate, round differently between sources, or invent a number. If you cannot find two
  independent publishers for a figure, drop the fact.

**3. photos** (three to five rows)
```
slug,file,commons_page,author,licence,subject
```
- Only photographs from Wikimedia Commons, each with its Commons file page URL
  (`https://commons.wikimedia.org/wiki/File:...`), the author name and the licence.
- Allowed licences: CC0, CC BY, CC BY-SA, public domain, GODL-India. Nothing else.
- `file` is the file name to save it as (`atal_tunnel_portal.jpg`).
- `subject`: what the photo shows, so a human can check it matches the scene.
- Prefer clean frames: no crowds, no politicians, no watermark, the structure clearly visible.

**Narration style** (the script is written later from your facts, so your facts decide the story)
- Line 1 is a hook: one surprising sentence, 60 characters or fewer.
- Lines 2 and 3 place it: what, where, when.
- Lines 4 to 7 are one fact each, each with one number.
- Line 8 is the twist, why it matters.
- Line 9 is fixed: "कल मिलते हैं Bharat Unfolded की अगली कहानी के साथ। Funda Mentality को फ़ॉलो करें।"
- Simple Hindi, common English engineering words in Latin script (vertical lift, sensor, engineering).
- Figures as digits, never as Hindi words (21.8, not इक्कीस दशमलव आठ). See SCRIPT_GUIDELINES.md section 4.

**What gets rejected automatically**
- a fact with one source, two sources from the same publisher, or a source URL that does not
  contain the figure when fetched
- a photo without author, licence or Commons page, or with a licence outside the allowed list
- a script outside 450 to 750 characters, or any number in the script that is not in your facts
- an episode with fewer than three facts or fewer than two photos

---

## Worked example (a real episode, already published)

```
slug,status_deprecated_use_queue_json,pillar,title,title_main,title_sub,angle,stamp,added_by,added_on,change_before,change_after,change_duration
02-pamban-bridge,ready,bridge,Pamban Bridge: India's 100-Year Sea Bridge Gets a New Life | Bharat Unfolded #Shorts,पंबन ब्रिज,रामेश्वरम का समुद्री पुल,Two generations of engineering stand over the same sea,चुनौती,human,2026-12-08
```

```
slug,claim,value,unit,short,src1_url,src1_publisher,src1_quote,src2_url,src2_publisher,src2_quote
02-pamban-bridge,New Pamban Bridge is 2.08 km long,2.08, km,लंबाई,https://www.pib.gov.in/PressReleasePage.aspx?PRID=2118700,PIB,,https://www.hindustantimes.com/india-news/pm-modi-inaugurates-indias-first-vertical-lift-sea-bridge-in-rameswaram-new-pamban-bridge-101743925424717.html,Hindustan Times,
02-pamban-bridge,Vertical lift span is 72.5 m and rises 17 m,72.5, m,लिफ्ट स्पैन,https://www.pib.gov.in/PressReleasePage.aspx?PRID=2118700,PIB,,https://www.hindustantimes.com/india-news/pm-modi-inaugurates-indias-first-vertical-lift-sea-bridge-in-rameswaram-new-pamban-bridge-101743925424717.html,Hindustan Times,
```

```
slug,file,commons_page,author,licence,subject
02-pamban-bridge,old_bridge_panorama.jpg,https://commons.wikimedia.org/wiki/File:Pamban_Bridge_panorama.jpg,Ashwin Kumar,CC BY-SA 2.0,the old bridge across the sea
```
