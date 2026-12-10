# The 50 scripts in the five AI documents

Every topic and its complete Hindi script, exactly as written in the document it came from, grouped by the AI that wrote it. Topics are in each document's own order and keep its own numbering. The scripts themselves are untouched: not corrected, shortened or rewritten.

Under each script is the judge's verdict: the score, whether it passes the pipeline's rules, the lines that failed, and what each judge said about it.

Totals: 5 documents, 50 topics, 50 scripts, 370 script lines, 22,040 characters of Hindi.

- ChatGPT - Bharat Unfolded, 10 Verified Episode Ideas (PDF, 14 pages): 10 topics, 10 scripts, 90 lines
- Grok - Bharat_Unfolded_10_Episode_Ideas (Word): 10 topics, 10 scripts, 90 lines
- Gemini - Bharat Unfolded: Production Blueprint (PDF, 19 pages): 10 topics, 10 scripts, 90 lines
- Wabi - 10 Hindi Documentary Shorts Ideas (Word): 10 topics, 10 scripts, 90 lines
- Thaura - Bharat Unfolded 10 Episode Ideas (PDF, 9 pages): 10 topics, 10 scripts, 10 lines

How the text was taken out of the files. The Word documents were read directly. The three PDFs needed care: their Hindi is a text layer that different extractors break differently, so each PDF's text was pulled with two independent extractors and checked against the document's own claim about itself. ChatGPT and Wabi say "9 lines" for each script and every one has exactly 9; Thaura states each script's character count and the extraction reproduces all ten to the character; Gemini's scripts are numbered 1 to 9 and every one has 9. Five ChatGPT lines where one extractor had dropped a letter were taken from the other. Nothing was typed by hand.

How the scripts were judged. Each one went to two free models, Groq and Gemini, with the pipeline's own reviewer instructions, and the score is computed by the same code the pipeline uses: the shape rules (nine lines, the series closer, 450 to 750 characters, a hook of 60 or fewer), figures in digits traceable to a verified fact, one measurement-only line at most, and the hard rule that a claim no fact backs, or a line that changes a fact's meaning, holds the script whatever its style score. 11 of the 50 scripts have a seed with verified facts behind them and were judged against those facts; 0 have no seed in the pipeline (none), so those are marked style only and no accuracy verdict is claimed for them.

The tally. 11 judged: 0 passed and 11 were held. Of the held, 11 fail the shape rules, 10 carry an accuracy hold, 11 read as a specification sheet, and 11 fall under the 80 style mark. Mean score Groq 57.3, Gemini 43.6. A pass means the pipeline would render it as it stands.

## ChatGPT

ChatGPT: 14-page PDF, sent 9 Dec 23:42

Numbered fields per episode (TITLE, HOOK, FACTS, SCRIPT, VISUALS, SCENE LIST, WHY IT WORKS).

### 1. Atal Setu — Sea Bridge in 20 Minutes

Hindi title: अटल सेतु: समंदर पर पुल

Hook: 21.8 km bridge cuts 90 minutes to 20.

In the document: SCRIPT(Hindi, 9 lines):

```
मुंबई और नवी मुंबई के बीच अब समंदर पर पुल है।
यह अटल सेतु 21.8 किलो मीटर लंबा है।
इसका 16.5 किलो मीटर हिस्सा समंदर के ऊपर है।
इसका 5.5 किलो मीटर हिस्सा जमीन पर है।
यह छह लेन की पुलिया है।
इसका उद्घाटन 12 जनवरी 2024 को हुआ।
यातायात के लिए यह 13 जनवरी 2024 को खुली।
इसकी लागत लगभग 17840 करोड़ रुपये बताई गई है।
अब 90 मिनट का सफर लगभग 20 मिनट में होता है।
```

The document's own note: The time saving from 90 to 20 minutes is instantly visual and surprising.

Judge: held, 55/100 (Groq 55/100, Gemini 55/100). Seed: 04-mumbai-trans-harbour-link (5 verified facts).
Held on: shape, accuracy, spec sheet, style score.
Checked in code, the same checks the pipeline runs:
- line 9 [structure] the last line is not the series closer
- line - [structure] script is 344 characters, the gate needs 450 to 750
- line 4 [unsupported_number] figure 5.5 is not in the facts: इसका 5.5 किलो मीटर हिस्सा जमीन पर है।
- line 8 [unsupported_number] figure 17840 is not in the facts: इसकी लागत लगभग 17840 करोड़ रुपये बताई गई है।
- line 9 [unsupported_number] figure 90 is not in the facts: अब 90 मिनट का सफर लगभग 20 मिनट में होता है।
- line 2 [spec_line] this line only delivers a measurement: यह अटल सेतु 21.8 किलो मीटर लंबा है।
- line 3 [spec_line] this line only delivers a measurement: इसका 16.5 किलो मीटर हिस्सा समंदर के ऊपर है।
- line 4 [spec_line] this line only delivers a measurement: इसका 5.5 किलो मीटर हिस्सा जमीन पर है।
- line 5 [spec_line] this line only delivers a measurement: यह छह लेन की पुलिया है।
- line 6 [spec_line] this line only delivers a measurement: इसका उद्घाटन 12 जनवरी 2024 को हुआ।
- line 7 [spec_line] this line only delivers a measurement: यातायात के लिए यह 13 जनवरी 2024 को खुली।
- line 8 [spec_line] this line only delivers a measurement: इसकी लागत लगभग 17840 करोड़ रुपये बताई गई है।
- line - [spec_sheet] the script reads as a specification sheet: 7 measurement-only line(s) including a run of them
- line - [dry_script] nothing is at stake anywhere in the script: no problem, obstacle, surprise, person or change for people
Groq's read: Several lines add unsupported numbers (land length, cost, travel time).
Groq would change: Remove or correct the unsupported figures—especially the 5.5 km land segment—to align with verified facts.
- line 4 [model:unsupported] land length 5.5 km not provided by any fact
- line 8 [model:unsupported] cost figure has no supporting fact
- line 9 [model:unsupported] states original travel time 90 min, fact says about 2 hours (≈120 min)
Gemini's read: The script contains unsupported claims regarding the land portion length and cost, and drifts on the original travel time.
Gemini would change: Remove the unverified land portion length and cost, and correct the previous travel time to two hours.
- line 4 [model:unsupported] no fact gives the length of the land portion
- line 8 [model:unsupported] no fact mentions the cost of 17840 crore rupees
- line 9 [model:drift] facts state it cuts the journey from about 2 hours (120 minutes), not 90 minutes, to roughly 20 minutes

### 2. Tehri Dam — India's High Dam

Hindi title: टिहरी बांध: भागीरथी पर दीवार

Hook: 260.5 metres of earth and rock.

In the document: SCRIPT(Hindi, 9 lines):

```
भागीरथी नदी पर टिहरी बांध बना है।
यह बांध 260.5 मीटर ऊंचा है।
यह मिट्टी और चट्टान से बना बांध है।
इसकी चोटी की लंबाई 575 मीटर है।
इससे 1000 मेगावाट बिजली बनती है।
बिजली के लिए चार मशीनें हैं।
हर मशीन 250 मेगावाट देती है।
इसका निर्माण 2005 में पूरा हुआ।
परियोजना 2007 में पूरी तरह चालू हुई।
```

The document's own note: A wall higher than many known landmarks, built from earth and rock, holds the viewer.

Judge: held, 39/100 (Groq 45/100, Gemini 39/100). Seed: 12-tehri-dam (5 verified facts).
Held on: shape, accuracy, spec sheet, style score.
Checked in code, the same checks the pipeline runs:
- line 9 [structure] the last line is not the series closer
- line - [structure] script is 281 characters, the gate needs 450 to 750
- line 4 [unsupported_number] figure 575 is not in the facts: इसकी चोटी की लंबाई 575 मीटर है।
- line 8 [unsupported_number] figure 2005 is not in the facts: इसका निर्माण 2005 में पूरा हुआ।
- line 9 [unsupported_number] figure 2007 is not in the facts: परियोजना 2007 में पूरी तरह चालू हुई।
- line 2 [spec_line] this line only delivers a measurement: यह बांध 260.5 मीटर ऊंचा है।
- line 4 [spec_line] this line only delivers a measurement: इसकी चोटी की लंबाई 575 मीटर है।
- line 5 [spec_line] this line only delivers a measurement: इससे 1000 मेगावाट बिजली बनती है।
- line 6 [spec_line] this line only delivers a measurement: बिजली के लिए चार मशीनें हैं।
- line 7 [spec_line] this line only delivers a measurement: हर मशीन 250 मेगावाट देती है।
- line - [spec_sheet] the script reads as a specification sheet: 5 measurement-only line(s) including a run of them
- line - [dry_script] nothing is at stake anywhere in the script: no problem, obstacle, surprise, person or change for people
Groq's read: Several lines lack factual support and the script misses the brief's angle about being the tallest dam in an earthquake‑prone zone.
Groq would change: Add a line stating that Tehri Dam is India's tallest dam and is located in a high‑seismic zone.
- line 2 [model:off_angle] Correct height but fails to state it is India's tallest dam as required by the angle
- line 4 [model:unsupported] Length of 575 m not provided in facts
- line 8 [model:unsupported] Completion year 2005 not in facts
- line 9 [model:unsupported] Operational year 2007 not in facts
Gemini's read: The script includes unsupported dates and measurements while missing the brief's angle on earthquake-prone risks.
Gemini would change: Add the brief's angle about the seismic vulnerability of building India's tallest dam in a high-risk earthquake zone.
- line 2 [model:spec] The line is purely a measurement spec.
- line 4 [model:unsupported] No fact provides the crest length of 575 meters.
- line 7 [model:spec] The line is entirely a capacity specification.
- line 8 [model:unsupported] No fact mentions the completion year as 2005.
- line 9 [model:unsupported] No fact mentions the year 2007 for full operation.

### 3. Chandrayaan-3 — Moon Landing

Hindi title: चंद्रयान-3: चांद पर उतरान

Hook: India landed near Moon's south pole.

In the document: SCRIPT(Hindi, 9 lines):

```
चंद्रयान-3 14 जुलाई 2023 को रॉकेट से छूटा।
वह चांद की ओर लंबी उड़ान पर गया।
23 अगस्त 2023 को विक्रम चांद पर उतरा।
यह उतरान चांद के दक्षिण ध्रुव क्षेत्र में हुआ।
इसके साथ रोवर प्रज्ञान भी चांद पर था।
रोवर ने लगभग 100 मीटर दूरी तय की।
हर दिन लगभग 14 पृथ्वी दिन के बराबर होता है।
दोनों को एक चंद्र दिवस तक काम करना था।
भारत पहला देश बना जो दक्षिण ध्रुव क्षेत्र में उतरा।
```

The document's own note: A first-ever south-polar landing gives a clear payoff at the end.

Judge: held, 55/100 (Groq 55/100, Gemini 55/100). Seed: 28-chandrayaan-3 (3 verified facts).
Held on: shape, accuracy, spec sheet, style score.
Checked in code, the same checks the pipeline runs:
- line 9 [structure] the last line is not the series closer
- line - [structure] script is 359 characters, the gate needs 450 to 750
- line 1 [unsupported_number] figure 14 is not in the facts: चंद्रयान-3 14 जुलाई 2023 को रॉकेट से छूटा।
- line 3 [unsupported_number] figure 23 is not in the facts: 23 अगस्त 2023 को विक्रम चांद पर उतरा।
- line 6 [unsupported_number] figure 100 is not in the facts: रोवर ने लगभग 100 मीटर दूरी तय की।
- line 7 [unsupported_number] figure 14 is not in the facts: हर दिन लगभग 14 पृथ्वी दिन के बराबर होता है।
- line 1 [spec_line] this line only delivers a measurement: चंद्रयान-3 14 जुलाई 2023 को रॉकेट से छूटा।
- line 3 [spec_line] this line only delivers a measurement: 23 अगस्त 2023 को विक्रम चांद पर उतरा।
- line 6 [spec_line] this line only delivers a measurement: रोवर ने लगभग 100 मीटर दूरी तय की।
- line 8 [spec_line] this line only delivers a measurement: दोनों को एक चंद्र दिवस तक काम करना था।
- line - [spec_sheet] the script reads as a specification sheet: 4 measurement-only line(s)
- line - [dry_script] nothing is at stake anywhere in the script: no problem, obstacle, surprise, person or change for people
Groq's read: All lines lack factual support or contain incorrect details.
Groq would change: Replace the script with statements that match the verified facts, e.g., correct launch date, hop on 3 Sept, apogee raise on 9 Oct, and plasma density numbers.
- line 1 [model:unsupported] Launch date not in facts
- line 2 [model:unsupported] No fact about a 'long flight'
- line 3 [model:drift] Hop date is 3 Sept, not 23 Aug
- line 4 [model:unsupported] No fact that hop was at south pole
- line 5 [model:unsupported] Rover Pragyan not mentioned in facts
- line 6 [model:unsupported] Distance travelled not in facts
- line 7 [model:unsupported] Lunar day length not given; claim is incorrect
- line 8 [model:unsupported] No fact about work duration
- line 9 [model:unsupported] Superlative claim not backed by facts
Gemini's read: The script relies heavily on dates and mission details not present in the verified facts.
Gemini would change: Add the verified facts regarding the landing dates, rover distance, and mission duration to support the script's chronological claims.
- line 1 [model:unsupported] no fact mentions the launch date of July 14, 2023
- line 3 [model:unsupported] no fact mentions the landing date of August 23, 2023
- line 5 [model:unsupported] no fact mentions the Pragyan rover being on the moon
- line 6 [model:unsupported] no fact mentions the rover covering 100 meters
- line 7 [model:unsupported] no fact mentions the lunar day length in earth days
- line 8 [model:unsupported] no fact mentions the planned working duration of one lunar day

### 4. Statue of Unity — 182 Metres

Hindi title: एकता की मूर्ति: 182 मीटर

Hook: 182 metres tall, on an island.

In the document: SCRIPT(Hindi, 9 lines):

```
नर्मदा के पास एकता की मूर्ति खड़ी है।
यह मूर्ति 182 मीटर ऊंची है।
यह सरदार वल्लभभाई पटेल को समर्पित है।
इसका उद्घाटन 31 अक्टूबर 2018 को हुआ।
यह मूर्ति केवडिया, गुजरात में है।
इसे 33 महीनों में बनाया गया।
इसकी लागत 2989 करोड़ रुपये बताई गई है।
यह दुनिया की सबसे ऊंची मूर्ति मानी जाती है।
देखने वालों की भीड़ से इसका आकार समझ आता है।
```

The document's own note: The height and the 33-month build make the scale feel impossible.

Judge: held, 52/100 (Groq 70/100, Gemini 52/100). Seed: 33-statue-of-unity (5 verified facts).
Held on: shape, accuracy, spec sheet, style score.
Checked in code, the same checks the pipeline runs:
- line 9 [structure] the last line is not the series closer
- line - [structure] script is 323 characters, the gate needs 450 to 750
- line 4 [unsupported_number] figure 31 is not in the facts: इसका उद्घाटन 31 अक्टूबर 2018 को हुआ।
- line 4 [unsupported_number] figure 2018 is not in the facts: इसका उद्घाटन 31 अक्टूबर 2018 को हुआ।
- line 6 [unsupported_number] figure 33 is not in the facts: इसे 33 महीनों में बनाया गया।
- line 7 [unsupported_number] figure 2989 is not in the facts: इसकी लागत 2989 करोड़ रुपये बताई गई है।
- line 2 [spec_line] this line only delivers a measurement: यह मूर्ति 182 मीटर ऊंची है।
- line 4 [spec_line] this line only delivers a measurement: इसका उद्घाटन 31 अक्टूबर 2018 को हुआ।
- line 6 [spec_line] this line only delivers a measurement: इसे 33 महीनों में बनाया गया।
- line 7 [spec_line] this line only delivers a measurement: इसकी लागत 2989 करोड़ रुपये बताई गई है।
- line - [spec_sheet] the script reads as a specification sheet: 4 measurement-only line(s) including a run of them
Groq's read: Several lines add unsupported details about dedication, opening date, build time, and cost.
Groq would change: Remove or replace lines 3, 4, 6, and 7 with information that is backed by the verified facts.
- line 3 [model:unsupported] Dedication not in facts
- line 4 [model:unsupported] Opening date not provided
- line 6 [model:unsupported] Construction duration not in facts
- line 7 [model:unsupported] Cost figure not supported by facts
Gemini's read: The script relies too heavily on unsupported details like dates and costs while missing the brief's specific angle about visibility from the dam.
Gemini would change: Add a line describing how the statue's height lets it be seen from the Sardar Sarovar Dam, matching the brief's angle.
- line 2 [model:spec] line consists entirely of a measurement
- line 3 [model:unsupported] no fact mentions Sardar Vallabhbhai Patel
- line 4 [model:unsupported] no fact mentions the inauguration date of 31 October 2018
- line 6 [model:unsupported] no fact mentions a construction time of 33 months
- line 7 [model:unsupported] no fact mentions a cost of 2989 crore rupees
- line 9 [model:off_angle] the script relies on standard specs instead of delivering the brief's angle about being tall enough to be seen from a dam

### 5. INS Vikrant — First Indigenous Carrier

Hindi title: आईएनएस विक्रांत: स्वदेशी वाहक

Hook: 262.5 metres, built in India.

In the document: SCRIPT(Hindi, 9 lines):

```
कोच्चि में नया जहाज विक्रांत आया।
यह भारत का पहला स्वदेशी विमानवाहक है।
यह जहाज 262.5 मीटर लंबा है।
इसकी चौड़ाई 61.6 मीटर है।
इसका वजन लगभग 43000 टन है।
इसकी अधिकतम गति 28 नॉट है।
यह 7500 समुद्री मील तक चल सकता है।
इसमें 76 प्रतिशत स्वदेशी सामान है।
यह 2 सितंबर 2022 को नौसेना में शामिल हुआ।
```

The document's own note: A floating city that is 76% indigenous gives a strong reveal.

Judge: held, 31/100 (Groq 55/100, Gemini 31/100). Seed: 30-ins-vikrant (3 verified facts).
Held on: shape, accuracy, spec sheet, style score.
Checked in code, the same checks the pipeline runs:
- line 9 [structure] the last line is not the series closer
- line - [structure] script is 283 characters, the gate needs 450 to 750
- line 6 [unsupported_number] figure 28 is not in the facts: इसकी अधिकतम गति 28 नॉट है।
- line 7 [unsupported_number] figure 7500 is not in the facts: यह 7500 समुद्री मील तक चल सकता है।
- line 9 [unsupported_number] figure 2 is not in the facts: यह 2 सितंबर 2022 को नौसेना में शामिल हुआ।
- line 9 [unsupported_number] figure 2022 is not in the facts: यह 2 सितंबर 2022 को नौसेना में शामिल हुआ।
- line 3 [spec_line] this line only delivers a measurement: यह जहाज 262.5 मीटर लंबा है।
- line 4 [spec_line] this line only delivers a measurement: इसकी चौड़ाई 61.6 मीटर है।
- line 5 [spec_line] this line only delivers a measurement: इसका वजन लगभग 43000 टन है।
- line 6 [spec_line] this line only delivers a measurement: इसकी अधिकतम गति 28 नॉट है।
- line 7 [spec_line] this line only delivers a measurement: यह 7500 समुद्री मील तक चल सकता है।
- line 8 [spec_line] this line only delivers a measurement: इसमें 76 प्रतिशत स्वदेशी सामान है।
- line 9 [spec_line] this line only delivers a measurement: यह 2 सितंबर 2022 को नौसेना में शामिल हुआ।
- line - [spec_sheet] the script reads as a specification sheet: 7 measurement-only line(s) including a run of them
- line - [dry_script] nothing is at stake anywhere in the script: no problem, obstacle, surprise, person or change for people
Groq's read: Most lines lack factual support; only length, width, displacement, and indigenous content are verified.
Groq would change: Remove or replace all unsupported statements (lines 1,2,6,7,9) with only the verified facts.
- line 1 [model:unsupported] No fact confirms the ship arrived in Kochi
- line 2 [model:unsupported] Fact does not state it is the first indigenous carrier
- line 6 [model:unsupported] Speed not provided in facts
- line 7 [model:unsupported] Range not provided in facts
- line 9 [model:unsupported] Commission date not provided in facts
Gemini's read: The script relies heavily on specification lists and includes unsupported operational details like speed and commissioning date.
Gemini would change: Remove the unsupported specs and commissioning date, and focus on the engineering milestone of building an aircraft carrier in an Indian shipyard.
- line 3 [model:spec] line is nothing but length measurement
- line 4 [model:spec] line is nothing but width measurement
- line 5 [model:spec] line is nothing but weight measurement
- line 6 [model:unsupported] no fact provides maximum speed
- line 7 [model:unsupported] no fact provides range in nautical miles
- line 9 [model:unsupported] no fact provides the commissioning date

### 6. Dhola Sadiya Bridge — 9.15 km

Hindi title: ढोला सदिया सेतु: 9.15 किलो मीटर

Hook: Six hours becomes one hour.

In the document: SCRIPT(Hindi, 9 lines):

```
असम और अरुणाचल को जोड़ने वाला पुल है।
यह ढोला सदिया सेतु 9.15 किलो मीटर लंबा है।
यह लोहित नदी के ऊपर बना है।
इसका उद्घाटन 26 मई 2017 को हुआ।
इस project की पूरी लंबाई 28.50 km है।
पहले छह घंटे का सफर अब एक घंटे में होता है।
इससे 165 किलो मीटर दूरी कम होती है।
इसका नाम भूपेन हजारिका सेतु रखा गया।
अब हर मौसम में आवागमन होता है।
```

The document's own note: The six-hours-to-one-hour contrast is the hook viewers wait to see proven.

Judge: held, 46/100 (Groq 70/100, Gemini 46/100). Seed: 06-dhola-sadiya-bridge (5 verified facts).
Held on: shape, accuracy, spec sheet, style score.
Checked in code, the same checks the pipeline runs:
- line 9 [structure] the last line is not the series closer
- line - [structure] script is 318 characters, the gate needs 450 to 750
- line 8 [vague_magnitude] a magnitude in words with no figure behind it: इसका नाम भूपेन हजारिका सेतु रखा गया।
- line 2 [spec_line] this line only delivers a measurement: यह ढोला सदिया सेतु 9.15 किलो मीटर लंबा है।
- line 4 [spec_line] this line only delivers a measurement: इसका उद्घाटन 26 मई 2017 को हुआ।
- line 5 [spec_line] this line only delivers a measurement: इस project की पूरी लंबाई 28.50 km है।
- line - [spec_sheet] the script reads as a specification sheet: 3 measurement-only line(s) including a run of them
Groq's read: One line unsupported (season claim).
Groq would change: Replace line 9 with a statement supported by facts, e.g., “अब तेज़ और सुगम यात्रा संभव है।”
- line 9 [model:unsupported] no fact about all‑season travel
Gemini's read: The script relies too heavily on specification numbers and includes an unsupported claim about weather conditions.
Gemini would change: Remove the consecutive measurement lines and replace them with the human impact of the shortened journey.
- line 2 [model:spec] The line is solely a measurement specification without narrative context.
- line 5 [model:spec] The line exists only to deliver a measurement specification.
- line 7 [model:spec] The line is solely a measurement specification.
- line 9 [model:unsupported] No fact supports the claim about weather conditions or all-season transit.

### 7. Atal Tunnel — Under Rohtang

Hindi title: अटल टनल: रोहतांग के नीचे

Hook: 9.02 km under 10,000 feet.

In the document: SCRIPT(Hindi, 9 lines):

```
रोहतांग दर्रे के नीचे टनल बनी है।
यह अटल टनल 9.02 किलो मीटर लंबी है।
यह 3000 मीटर ऊंचाई पर बनी है।
यह 10000 फीट से ऊपर की सबसे लंबी राजमार्ग टनल मानी जाती है।
यह मनाली को लाहौल स्पीति से जोड़ती है।
इसका समर्पण 3 अक्टूबर 2020 को हुआ।
इससे मनाली लेह दूरी 46 किलो मीटर कम होती है।
इससे सफर का समय 4 से 5 घंटे कम होता है।
अब हर मौसम में रास्ता खुला रहता है।
```

The document's own note: Driving under a 10,000-foot pass in winter is a striking image.

Judge: held, 37/100 (Groq 55/100, Gemini 37/100). Seed: 03-atal-tunnel (6 verified facts).
Held on: shape, accuracy, spec sheet, style score.
Checked in code, the same checks the pipeline runs:
- line 9 [structure] the last line is not the series closer
- line - [structure] script is 345 characters, the gate needs 450 to 750
- line 3 [unsupported_number] figure 3000 is not in the facts: यह 3000 मीटर ऊंचाई पर बनी है।
- line 4 [unsupported_number] figure 10000 is not in the facts: यह 10000 फीट से ऊपर की सबसे लंबी राजमार्ग टनल मानी जाती है।
- line 7 [unsupported_number] figure 46 is not in the facts: इससे मनाली लेह दूरी 46 किलो मीटर कम होती है।
- line 8 [unsupported_number] figure 5 is not in the facts: इससे सफर का समय 4 से 5 घंटे कम होता है।
- line 2 [spec_line] this line only delivers a measurement: यह अटल टनल 9.02 किलो मीटर लंबी है।
- line 3 [spec_line] this line only delivers a measurement: यह 3000 मीटर ऊंचाई पर बनी है।
- line 6 [spec_line] this line only delivers a measurement: इसका समर्पण 3 अक्टूबर 2020 को हुआ।
- line - [spec_sheet] the script reads as a specification sheet: 3 measurement-only line(s) including a run of them
- line - [dry_script] nothing is at stake anywhere in the script: no problem, obstacle, surprise, person or change for people
Groq's read: Several lines contain unsupported quantitative claims.
Groq would change: Replace the inaccurate altitude, superlative, distance‑reduction and time‑saving figures with the verified numbers (9.02 km length, inauguration 3 Oct 2020, and note that travel now takes about 2 hours).
- line 3 [model:unsupported] no fact given for 3000 m elevation
- line 4 [model:unsupported] superlative claim not backed by any fact
- line 7 [model:unsupported] distance reduction of 46 km not supported
- line 8 [model:unsupported] time saving of 4‑5 hours not supported
Gemini's read: The script contains multiple unsupported claims about altitude, connections, and time reductions, along with specification-heavy lines.
Gemini would change: Remove the unsupported altitude and distance claims and focus strictly on the verified length, inauguration date, and total travel time.
- line 2 [model:spec] line is entirely a measurement
- line 3 [model:unsupported] no fact backs the altitude of 3000 meters
- line 4 [model:unsupported] no fact states this is the longest highway tunnel above 10000 feet
- line 5 [model:unsupported] no fact mentions connecting Manali to Lahaul Spiti
- line 6 [model:drift] inaugurated on 3 October 2020, not described as dedicated or समर्पण
- line 7 [model:unsupported] no fact states distance to Leh is reduced by 46 km
- line 8 [model:unsupported] facts state the entire journey takes about 2 hours with a reduction of 3 to 4 hours, but not a time reduction of 4 to 5 hours
- line 9 [model:off_angle] the script relies on a standard hook about weather that is not backed by the verified facts

### 8. Bogibeel Bridge — Rail + Road

Hindi title: बोगीबील सेतु: रेल और सड़क

Hook: Two decks: train below, road above.

In the document: SCRIPT(Hindi, 9 lines):

```
ब्रह्मपुत्र नदी पर बोगीबील पुल बना है।
यह डिब्रूगढ़ और धेमाजी को जोड़ता है।
यह पुल 4.94 किलो मीटर लंबा है।
इसका उद्घाटन 25 दिसंबर 2018 को हुआ।
नीचे दो रेल पटरी हैं।
ऊपर तीन लेन की सड़क है।
इसकी लागत 5920 करोड़ रुपये बताई गई है।
यह रेल सड़क पुल के रूप में विशेष है।
अब रेल और सड़क दोनों एक साथ चलते हैं।
```

The document's own note: Two transport systems stacked on one bridge is easy to remember.

Judge: held, 21/100 (Groq 55/100, Gemini 21/100). Seed: 05-bogibeel-bridge (5 verified facts).
Held on: shape, spec sheet, style score.
Checked in code, the same checks the pipeline runs:
- line 9 [structure] the last line is not the series closer
- line - [structure] script is 294 characters, the gate needs 450 to 750
- line 3 [spec_line] this line only delivers a measurement: यह पुल 4.94 किलो मीटर लंबा है।
- line 4 [spec_line] this line only delivers a measurement: इसका उद्घाटन 25 दिसंबर 2018 को हुआ।
- line 5 [spec_line] this line only delivers a measurement: नीचे दो रेल पटरी हैं।
- line 6 [spec_line] this line only delivers a measurement: ऊपर तीन लेन की सड़क है।
- line 7 [spec_line] this line only delivers a measurement: इसकी लागत 5920 करोड़ रुपये बताई गई है।
- line - [spec_sheet] the script reads as a specification sheet: 5 measurement-only line(s) including a run of them
- line - [dry_script] nothing is at stake anywhere in the script: no problem, obstacle, surprise, person or change for people
Groq's read: All lines are factually accurate.
Groq would change: Mention that Bogibeel Bridge is India’s longest rail‑road bridge to strengthen the angle.
Gemini's read: The script relies too heavily on raw specifications instead of engaging narrative, and misses the brief's angle about the dual-deck design.
Gemini would change: Rewrite the script to emphasize the dual-deck engineering where trains run below and cars run above, removing the dry listing of measurements.
- line 5 [model:spec] line consists entirely of a measurement specification
- line 6 [model:spec] line consists entirely of a measurement specification
- line 7 [model:spec] line consists entirely of a measurement specification
- line 8 [model:off_angle] the script merely lists numbers and features without capturing the human stake or the brief's angle about dual-deck transport

### 9. Brihadeeswara Temple — Granite Peak

Hindi title: बृहदीश्वर मंदिर: ग्रेनाइट शिखर

Hook: 80 tonnes on a single stone.

In the document: SCRIPT(Hindi, 9 lines):

```
तंजावुर में विशाल मंदिर खड़ा है।
यह मंदिर राजराज चोल ने बनवाया।
यह 1003 से 1010 के बीच बना।
इसका शिखर 13 मंजिला है।
शिखर पर 80 टन का अखंड पत्थर है।
यह मंदिर ग्रेनाइट से बना है।
इसका उद्घाटन 1009-10 में हुआ।
यह 1987 में यूनेस्को सूची में शामिल हुआ।
सैकड़ों साल बाद भी यह खड़ा है।
```

The document's own note: A single 80-tonne stone on top is a memorable visual mystery.

Judge: held, 37/100 (Groq 55/100, Gemini 37/100). Seed: 37-brihadeeswara-temple (4 verified facts).
Held on: shape, accuracy, spec sheet, style score.
Checked in code, the same checks the pipeline runs:
- line 9 [structure] the last line is not the series closer
- line - [structure] script is 270 characters, the gate needs 450 to 750
- line 7 [unsupported_number] figure 1009 is not in the facts: इसका उद्घाटन 1009-10 में हुआ।
- line 7 [unsupported_number] figure 10 is not in the facts: इसका उद्घाटन 1009-10 में हुआ।
- line 3 [spec_line] this line only delivers a measurement: यह 1003 से 1010 के बीच बना।
- line 4 [spec_line] this line only delivers a measurement: इसका शिखर 13 मंजिला है।
- line 5 [spec_line] this line only delivers a measurement: शिखर पर 80 टन का अखंड पत्थर है।
- line 7 [spec_line] this line only delivers a measurement: इसका उद्घाटन 1009-10 में हुआ।
- line - [spec_sheet] the script reads as a specification sheet: 4 measurement-only line(s) including a run of them
- line - [dry_script] nothing is at stake anywhere in the script: no problem, obstacle, surprise, person or change for people
Groq's read: One line (7) makes an unsupported claim about inauguration.
Groq would change: Remove or replace line 7 with a fact‑supported statement, e.g., “यह 1010 में पूरा हुआ।”
- line 7 [model:unsupported] No fact about an inauguration; only construction dates are given
Gemini's read: The script is mostly accurate to the facts but includes an unsupported inauguration date and lacks narrative engagement and focus on the brief's angle.
Gemini would change: Remove the unsupported inauguration date and center the narration around the incredible engineering challenge of placing the 80-tonne stone atop the 13-storey tower.
- line 7 [model:unsupported] no fact mentions an inauguration in 1009-10.
- line 9 [model:dry] the script lacks any human element, obstacle, or narrative tension making it dry.
- line - [model:off_angle] the script misses the brief's specific angle focusing on the engineering feat of the 80-tonne capstone.

### 10. Vizhinjam Port — India's First Transshipment Port

Hindi title: विऴिंजम बंदरगाह: पहला ट्रांसशिपमेंट पोर्ट

Hook: Nearly 20 metres of natural depth.

In the document: SCRIPT(Hindi, 9 lines):

```
केरल में विऴिंजम बंदरगाह बना है।
यह भारत का पहला समर्पित ट्रांसशिपमेंट पोर्ट है।
इसकी प्राकृतिक गहराई लगभग 20 मीटर है।
यह बड़े जहाजों को बिना भारी ड्रेजिंग बुला सकता है।
इसकी व्यावसायिक सेवाएं 3 दिसंबर 2024 को शुरू हुईं।
पहला बड़ा जहाज 12 जुलाई 2024 को आया।
इसका नाम एमवी सैन फर्नांडो था।
यह 2 मई 2025 को राष्ट्र को समर्पित हुआ।
इसकी लागत 8800 करोड़ रुपये बताई गई है।
```

The document's own note: India's first dedicated transshipment port explains why cargo will stop going abroad.

Judge: held, 55/100 (Groq 55/100, Gemini 55/100). Seed: 09-vizhinjam-port (5 verified facts).
Held on: shape, accuracy, spec sheet, style score.
Checked in code, the same checks the pipeline runs:
- line 9 [structure] the last line is not the series closer
- line - [structure] script is 359 characters, the gate needs 450 to 750
- line 3 [unsupported_number] figure 20 is not in the facts: इसकी प्राकृतिक गहराई लगभग 20 मीटर है।
- line 5 [unsupported_number] figure 3 is not in the facts: इसकी व्यावसायिक सेवाएं 3 दिसंबर 2024 को शुरू हुईं।
- line 5 [unsupported_number] figure 2024 is not in the facts: इसकी व्यावसायिक सेवाएं 3 दिसंबर 2024 को शुरू हुईं।
- line 6 [unsupported_number] figure 12 is not in the facts: पहला बड़ा जहाज 12 जुलाई 2024 को आया।
- line 6 [unsupported_number] figure 2024 is not in the facts: पहला बड़ा जहाज 12 जुलाई 2024 को आया।
- line 8 [unsupported_number] figure 2 is not in the facts: यह 2 मई 2025 को राष्ट्र को समर्पित हुआ।
- line 8 [unsupported_number] figure 2025 is not in the facts: यह 2 मई 2025 को राष्ट्र को समर्पित हुआ।
- line 9 [unsupported_number] figure 8800 is not in the facts: इसकी लागत 8800 करोड़ रुपये बताई गई है।
- line 3 [spec_line] this line only delivers a measurement: इसकी प्राकृतिक गहराई लगभग 20 मीटर है।
- line 5 [spec_line] this line only delivers a measurement: इसकी व्यावसायिक सेवाएं 3 दिसंबर 2024 को शुरू हुईं।
- line 6 [spec_line] this line only delivers a measurement: पहला बड़ा जहाज 12 जुलाई 2024 को आया।
- line 8 [spec_line] this line only delivers a measurement: यह 2 मई 2025 को राष्ट्र को समर्पित हुआ।
- line 9 [spec_line] this line only delivers a measurement: इसकी लागत 8800 करोड़ रुपये बताई गई है।
- line - [spec_sheet] the script reads as a specification sheet: 5 measurement-only line(s) including a run of them
- line - [dry_script] nothing is at stake anywhere in the script: no problem, obstacle, surprise, person or change for people
Groq's read: Several lines contain unsupported specifics; line 3 misstates depth.
Groq would change: Correct line 3 to state the natural depth as 24 metres.
- line 3 [model:drift] gives 20 m depth while fact says 24 m
- line 5 [model:unsupported] no fact about commercial services starting on 3 Dec 2024
- line 6 [model:unsupported] no fact about first big ship arrival date
- line 7 [model:unsupported] no fact naming the ship MV San Fernando
- line 8 [model:unsupported] no fact about dedication on 2 May 2025
- line 9 [model:unsupported] no fact stating total cost of 8800 crore rupees
Gemini's read: The script contains multiple unsupported claims regarding dates, names, costs, and depth, while completely missing the brief's angle of the natural deep water.
Gemini would change: Replace the unsupported dates, names, and incorrect depth with the verified 24-metre natural depth and focus on the deep water right off the shore.
- line 2 [model:unsupported] pehla samarpit transshipment port is not backed by the provided facts
- line 3 [model:unsupported] natural depth of 20 meters contradicts the verified fact of 24 meters
- line 5 [model:unsupported] commercial services starting on 3 december 2024 has no backing in the facts
- line 6 [model:unsupported] first big ship arrival date is not present in the facts
- line 7 [model:unsupported] mv san fernando is not mentioned in the verified facts
- line 8 [model:unsupported] dedicated to the nation on 2 may 2025 is not supported by the facts
- line 9 [model:unsupported] cost of 8800 crore rupees has no support in the facts

## Grok

Grok: Word document, sent 9 Dec 23:44

Starts with a summary table of the 10 titles, then one block per episode: English title, Hindi title, HOOK, FACTS, SCRIPT, VISUALS, SCENE LIST.

### 1. Atal Tunnel: World’s Longest Highway Tunnel Above 10,000 Feet

Hindi title: अटल सुरंग: 10,000 फीट से ऊपर दुनिया की सबसे लंबी हाईवे सुरंग

Hook: 9 किमी सुरंग ने रोहतांग को साल भर खोला।

In the document: SCRIPT (Hindi)

```
अटल सुरंग 9.02 किलोमीटर लंबी है।
यह 10,000 फीट ऊंचाई पर बनी दुनिया की सबसे लंबी हाईवे सुरंग है।
3 अक्टूबर 2020 को इसका उद्घाटन हुआ।
यह मनाली से लेह की दूरी 46 किलोमीटर कम करती है।
समय भी 4 से 5 घंटे बचता है।
पहले लाहौल-स्पीति साल में 6 महीने कट जाता था।
अब साल भर सड़क खुली रहती है।
सुरंग घोड़े की नाल जैसी है।
इसमें दो लेन हैं।
```

The document's own note: Viewers stay for the altitude record and the dramatic before/after connectivity story in extreme terrain.

Judge: held, 52/100 (Groq 60/100, Gemini 52/100). Seed: 03-atal-tunnel (6 verified facts).
Held on: shape, accuracy, spec sheet, style score.
Checked in code, the same checks the pipeline runs:
- line 9 [structure] the last line is not the series closer
- line - [structure] script is 320 characters, the gate needs 450 to 750
- line 4 [unsupported_number] figure 46 is not in the facts: यह मनाली से लेह की दूरी 46 किलोमीटर कम करती है।
- line 5 [unsupported_number] figure 5 is not in the facts: समय भी 4 से 5 घंटे बचता है।
- line 6 [unsupported_number] figure 6 is not in the facts: पहले लाहौल-स्पीति साल में 6 महीने कट जाता था।
- line 1 [spec_line] this line only delivers a measurement: अटल सुरंग 9.02 किलोमीटर लंबी है।
- line 3 [spec_line] this line only delivers a measurement: 3 अक्टूबर 2020 को इसका उद्घाटन हुआ।
- line 9 [spec_line] this line only delivers a measurement: इसमें दो लेन हैं।
- line - [spec_sheet] the script reads as a specification sheet: 3 measurement-only line(s)
Groq's read: Several lines contain unsupported claims; line 2 uses an unverified superlative, line 4‑5‑7‑9 lack factual backing, and line 6 fails to deliver the brief’s angle.
Groq would change: Replace line 2 with a factual statement about the tunnel’s altitude without claiming it’s the world’s longest.
- line 2 [model:unsupported] claims world’s longest superlative not in facts
- line 4 [model:unsupported] distance reduction 46 km not provided
- line 5 [model:unsupported] time saved 4‑5 hrs not in facts
- line 6 [model:off_angle] should convey winter closure angle but does not
- line 7 [model:unsupported] year‑round opening not backed by facts
- line 9 [model:unsupported] lane count not mentioned in facts
Gemini's read: The script relies heavily on unverified claims about distance reduction, time saved, and structural features not present in the facts.
Gemini would change: Remove the unverified specifications, shape details, and unsupported time/distance claims, keeping only the facts about length, cost, and inauguration date.
- line 1 [model:spec] The line is solely a measurement specification.
- line 4 [model:unsupported] No fact backs the 46 km reduction in distance to Leh.
- line 5 [model:unsupported] No fact backs saving 4 to 5 hours.
- line 6 [model:off_angle] The brief's angle of winter isolation is brought in here as an unverified premise.
- line 7 [model:unsupported] No fact backs the round-the-year opening claim.
- line 8 [model:unsupported] No fact mentions the horseshoe shape of the tunnel.
- line 9 [model:unsupported] No fact mentions the number of lanes.

### 2. Statue of Unity: World’s Tallest Statue

Hindi title: स्टैच्यू ऑफ यूनिटी: दुनिया की सबसे ऊंची प्रतिमा

Hook: 182 मीटर ऊंची प्रतिमा एक द्वीप पर खड़ी है।

In the document: SCRIPT (Hindi)

```
स्टैच्यू ऑफ यूनिटी 182 मीटर ऊंची है।
यह दुनिया की सबसे ऊंची प्रतिमा है।
यह गुजरात में नर्मदा नदी के साधु बेट द्वीप पर है।
31 अक्टूबर 2018 को इसका उद्घाटन हुआ।
इसे लार्सन एंड टुब्रो ने बनाया।
यह सरदार वल्लभभाई पटेल की प्रतिमा है।
आधार सहित कुल ऊंचाई 240 मीटर है।
कांस्य की परत चढ़ी है।
यह इंजीनियरिंग का बड़ा उदाहरण है।
```

The document's own note: Scale and location make the height tangible; viewers watch to grasp the real size.

Judge: not scored yet.

### 3. Bogibeel Bridge: India’s Longest Rail-cum-Road Bridge

Hindi title: बोगीबील ब्रिज: भारत का सबसे लंबा रेल-सड़क पुल

Hook: ब्रह्मपुत्र पर 4.94 किमी का दो मंजिला पुल।

In the document: SCRIPT (Hindi)

```
बोगीबील ब्रिज 4.94 किलोमीटर लंबा है।
यह ब्रह्मपुत्र नदी पर बना है।
नीचे दो रेल लाइन हैं।
ऊपर तीन लेन सड़क है।
25 दिसंबर 2018 को इसका उद्घाटन हुआ।
यह भारत का सबसे लंबा रेल-सड़क पुल है।
यह डिब्रूगढ़ और धेमाजी को जोड़ता है।
भूकंप क्षेत्र के लिए मजबूत बनाया गया।
यह पूर्वोत्तर की कनेक्टिविटी बढ़ाता है।
```

The document's own note: Dual-use length over a major river is visually impressive and practical.

Judge: not scored yet.

### 4. Pir Panjal Railway Tunnel: India’s Long Transportation Tunnel

Hindi title: पीर पंजाल रेलवे सुरंग

Hook: 11 किमी सुरंग ने कश्मीर रेल को जोड़ा।

In the document: SCRIPT (Hindi)

```
पीर पंजाल रेलवे सुरंग करीब 11.2 किलोमीटर लंबी है।
यह बनिहाल और काजीगुंड को जोड़ती है।
जून 2013 में खुली।
यह उस समय भारत की सबसे लंबी रेल सुरंग थी।
यह पीर पंजाल पहाड़ के अंदर से गुजरती है।
यह कश्मीर घाटी की रेल कनेक्टिविटी का हिस्सा है।
दूरी कम हो गई।
यह ऑल-वेदर रूट देती है।
यह इंजीनियरिंग की बड़ी उपलब्धि है।
```

The document's own note: Mountain tunnel length and all-weather impact keep viewers engaged.

Judge: not scored yet.

### 5. Tehri Dam: India’s Tallest Dam

Hindi title: टिहरी बांध: भारत का सबसे ऊंचा बांध

Hook: 260 मीटर ऊंचा बांध भागीरथी पर।

In the document: SCRIPT (Hindi)

```
टिहरी बांध 260.5 मीटर ऊंचा है।
यह भारत का सबसे ऊंचा बांध है।
यह उत्तराखंड में भागीरथी नदी पर है।
2006 में पूरा हुआ।
यह मिट्टी और चट्टान से बना है।
लंबाई 575 मीटर है।
यह बिजली, सिंचाई और पानी देता है।
यह बहुउद्देशीय परियोजना है।
यह हिमालय की इंजीनियरिंग है।
```

The document's own note: Sheer height against mountains is cinematic.

Judge: not scored yet.

### 6. Bandra-Worli Sea Link: Mumbai’s Cable-Stayed Landmark

Hindi title: बांद्रा-वर्ली सी लिंक

Hook: 5.6 किमी समुद्री पुल ने मुंबई को जोड़ा।

In the document: SCRIPT (Hindi)

```
बांद्रा-वर्ली सी लिंक 5.6 किलोमीटर लंबा है।
यह 8 लेन का केबल-स्टे ब्रिज है।
2009-2010 में खुला।
यह बांद्रा को वर्ली से जोड़ता है।
महिम खाड़ी के ऊपर बना है।
यात्रा का समय काफी कम हो गया।
यह मुंबई का आइकॉनिक पुल है।
पाइलॉन ऊंचे हैं।
यह समुद्र पर इंजीनियरिंग का उदाहरण है।
```

The document's own note: Iconic Mumbai skyline + sea bridge aesthetics hold attention.

Judge: not scored yet.

### 7. Bhupen Hazarika Setu: Long Bridge Over Water

Hindi title: भूपेन हजारिका सेतु

Hook: 9.15 किमी पुल ने असम-अरुणाचल जोड़ा।

In the document: SCRIPT (Hindi)

```
भूपेन हजारिका सेतु 9.15 किलोमीटर लंबा है।
यह लोहित नदी पर बना है।
26 मई 2017 को उद्घाटन हुआ।
यह असम के ढोला को सादिया से जोड़ता है।
यह उस क्षेत्र का पहला स्थायी सड़क पुल है।
यह अरुणाचल प्रदेश की कनेक्टिविटी बढ़ाता है।
यह पानी पर लंबा पुल है।
यह बीम ब्रिज है।
यह पूर्वोत्तर के लिए महत्वपूर्ण है।
```

The document's own note: Extreme length over water is simple and striking.

Judge: not scored yet.

### 8. Kailasa Temple, Ellora: Carved from One Rock

Hindi title: कैलास मंदिर, एलोरा

Hook: एक चट्टान से ऊपर से नीचे काटा गया मंदिर।

In the document: SCRIPT (Hindi)

```
कैलास मंदिर एलोरा की गुफा 16 है।
यह एक ही बेसाल्ट चट्टान से काटा गया है।
यह आठवीं शताब्दी के आसपास बना।
राष्ट्रकूट राजा कृष्ण प्रथम से जुड़ा है।
ऊपर से नीचे की ओर खुदाई हुई।
यह एलोरा कॉम्प्लेक्स का हिस्सा है।
यह यूनेस्को विश्व धरोहर है।
यह रॉक-कट वास्तुकला का शिखर है।
यह प्राचीन इंजीनियरिंग का चमत्कार है।
```

The document's own note: The single-rock top-down method is inherently astonishing.

Judge: not scored yet.

### 9. Iron Pillar of Delhi: 1,600-Year Corrosion Resistance

Hindi title: दिल्ली का लौह स्तंभ

Hook: 1600 साल पुराना लोहा जंग नहीं खाता।

In the document: SCRIPT (Hindi)

```
दिल्ली का लौह स्तंभ करीब 7.2 मीटर ऊंचा है।
यह लगभग 400 ईस्वी का है।
यह कुतुब कॉम्प्लेक्स में खड़ा है।
1600 साल बाद भी जंग कम है।
इसमें फॉस्फोरस अधिक है।
यह सुरक्षा परत बनाता है।
यह प्राचीन धातु विज्ञान का प्रमाण है।
वजन 6 टन से ज्यादा है।
यह वैज्ञानिक रहस्य रहा है।
```

The document's own note: The rust mystery is a perfect short-form science hook.

Judge: not scored yet.

### 10. Chand Baori: Deep Geometric Stepwell

Hindi title: चंद बावड़ी

Hook: 13 मंजिल, 3500 सीढ़ियां पानी तक।

In the document: SCRIPT (Hindi)

```
चंद बावड़ी राजस्थान के अभानेरी में है।
यह 13 मंजिल गहरी है।
इसमें करीब 3500 सीढ़ियां हैं।
गहराई करीब 30 मीटर है।
यह 8वीं-9वीं शताब्दी की है।
राजा चंद से जुड़ी है।
यह उल्टे पिरामिड जैसी है।
शुष्क क्षेत्र में पानी के लिए बनी।
यह ज्यामितीय इंजीनियरिंग का नमूना है।
```

The document's own note: Perfect symmetry and depth create an instant visual puzzle that viewers finish.

Judge: not scored yet.

## Gemini

Gemini: 19-page PDF, sent 9 Dec 23:48

Numbered fields per episode, titled "Production Blueprint". Scripts are numbered lines 1 to 9.

### 1. The Bridge Higher Than The Eiffel Tower

Hindi title: एफिल टॉवर से भी ऊँचा भारतीय रेलवे का अजूबा

Hook: कश्मीर को भारत के बाकी हिस्सों से जोड़ने के लिए इंजीनियर्स ने बादलों के ऊपर एक ऐसा रेलवे पुल खड़ा कर दिया, जो एफिल टॉवर से भी पैंतीस मीटर ऊँचा है।

In the document: SCRIPT (numbered, as written)

```
क्या आप जानते हैं कि दुनिया का सबसे ऊँचा रेलवे आर्च ब्रिज अब भारत में मौजूद है?
यह है जम्मू-कश्मीर के रियासी ज़िले में चिनाब नदी पर बना विशाल स्टील आर्च ब्रिज।
नदी की तलहटी से इसकी कुल ऊँचाई तीन सौ उनसठ मीटर है।
यानी यह पेरिस के मशहूर एफिल टॉवर से भी पैंतीस मीटर ज़्यादा ऊँचा है।
हिमालय की दुर्गम घाटियों में इसे बनाना दुनिया के सबसे कठिन इंजीनियरिंग प्रोजेक्ट्स में से एक था।
यह पुल दो सौ छियासठ किलोमीटर प्रति घंटे की भयानक तूफ़ानी हवाओं को भी आसानी से झेल सकता है।
भूकंप के सबसे ख़तरनाक ज़ोन फाइव और चालीस किलो तक के टीएनटी ब्लास्ट का इस पर कोई असर नहीं होगा।
इस ऐतिहासिक पुल की बदौलत अब कश्मीर घाटी हर मौसम में सीधे कन्याकुमारी से रेल नेटवर्क से जुड़ चुकी है।
भारतीय इंजीनियरिंग के इस अद्भुत चमत्कार के लिए एक लाइक और सब्सक्राइब तो बनता है!
```

The document's own note: Massive visual scale contrast (clouds, abyss, Eiffel Tower comparison) instantly arrests scrolling thumbs. Strong national engineering pride coupled with tangible scientific stats (Zone V, wind ratings). Fast-paced delivery (under 60 seconds) with continuous visual momentum.

Judge: not scored yet.

### 2. The Impossible Mountain Temple Carved From Top to Bottom

Hindi title: ऊपर से नीचे तराशा गया दुनिया का एकमात्र रहस्यमयी मंदिर

Hook: दुनिया की हर इमारत नीचे से ऊपर बनती है, लेकिन बारह सौ साल पहले भारत में एक पूरा पहाड़ ऊपर से नीचे काटकर एक दिव्य मंदिर बना दिया गया।

In the document: SCRIPT (numbered, as written)

```
कल्पना कीजिए एक ऐसी इमारत की, जिसे ईंट या गारे से नहीं, बल्कि पूरा पहाड़ काटकर बनाया गया हो!
यह है महाराष्ट्र के एलोरा में स्थित कैलाश मंदिर, जिसे गुफा क्रमांक सोलह भी कहते हैं।
इसे राष्ट्रकूट राजा कृष्ण प्रथम के काल में आठवीं शताब्दी में तराशा गया था।
दुनिया के सभी निर्माण नीचे से ऊपर होते हैं, लेकिन इसे चट्टान के शिखर से नीचे की ओर काटा गया।
पत्थरों को जोड़ने में न कोई सीमेंट इस्तेमाल हुआ, न कोई जोड़, सिर्फ़ ठोस बेसाल्ट चट्टान।
अनुमान है कि केवल छेनी और हथौड़े से दो से चार लाख टन ठोस पत्थर बाहर निकाला गया था।
एक भी गलत चोट पूरे मंदिर के संतुलन और नक्काशियों को हमेशा के लिए बर्बाद कर सकती थी।
आज के आधुनिक 3D आर्किटेक्ट्स भी इस प्राचीन परिशुद्धता और गणितीय सटीकता को देखकर हैरान हैं।
भारत के इस बेजोड़ इतिहास के बारे में क्या आप पहले जानते थे? कमेंट्स में ज़रूर बताएं!
```

The document's own note: Taps into architectural intrigue: the reverse construction method (top-down) defies conventional intuition. Visual grandeur of high stone trenches and immense carved depth holds viewer focus. High engagement potential from history and heritage enthusiasts.

Judge: not scored yet.

### 3. When ISRO Broke Space History With 104 Satellites

Hindi title: जब इसरो ने एक ही रॉकेट से 104 सैटेलाइट्स भेजकर रचा इतिहास

Hook: पंद्रह फ़रवरी दो हज़ार सत्रह को भारत की स्पेस एजेंसी इसरो ने एक ही रॉकेट से इतने सैटेलाइट्स अंतरिक्ष में दागे कि पूरी दुनिया दंग रह गई।

In the document: SCRIPT (numbered, as written)

```
क्या कोई एक अकेला रॉकेट एक साथ एक सौ चार उपग्रहों को अंतरिक्ष में भेज सकता है?
पंद्रह फ़रवरी दो हज़ार सत्रह को भारतीय स्पेस एजेंसी इसरो ने ठीक यही चमत्कार कर दिखाया।
श्रीहरिकोटा से उड़ान भरकर पीएसएलवी-सी सैंतीस मिशन ने अंतरिक्ष इतिहास में नया विश्व रिकॉर्ड बनाया।
इससे पहले रूस ने एक साथ सैंतीस उपग्रह भेजने का रिकॉर्ड अपने नाम किया था।
इसरो ने उस पुराने रिकॉर्ड को लगभग तीन गुना बड़े अंतर से ध्वस्त कर दिया।
इनमें अमेरिका, जर्मनी और इज़राइल जैसे देशों के उपग्रह शामिल थे, जिनमें अकेले छियानवे अमेरिका के थे।
सबसे बड़ा कमाल था इनकी रिलीज टाइमिंग, ताकि अंतरिक्ष में वे आपस में कभी न टकराएं।
मात्र बारह मिनट के भीतर सभी उपग्रहों को अपनी सटीक कक्षाओं में अलग कर दिया गया।
भारत की इस अंतरिक्ष शक्ति पर गर्व है तो चैनल को ज़रूर सब्सक्राइब करें!
```

The document's own note: High adrenaline launch visuals combined with a clear numeric milestone (104 satellites). International validation angle (US payloads aboard an Indian launcher) drives high shareability. Clean orbital mechanics graphics explain complex space operations simply.

Judge: not scored yet.

### 4. India’s Mysterious Pink Meteor Lake

Hindi title: महाराष्ट्र की रहस्यमयी झील जो उल्कापिंड के टकराने से बनी

Hook: पचास हज़ार साल पहले अंतरिक्ष से आई एक विशाल चट्टान ने महाराष्ट्र के बुलढाणा में टक्कर मारी, और जन्म हुआ धरती के सबसे अनोखे गड्ढे का।

In the document: SCRIPT (numbered, as written)

```
क्या भारत में कोई ऐसी झील हो सकती है जिसका निर्माण किसी उल्कापिंड की टक्कर से हुआ हो?
जी हाँ, यह है महाराष्ट्र के बुलढाणा ज़िले में स्थित रहस्यमयी लोणार क्रेटर लेक।
करीब पचास हज़ार साल पहले अंतरिक्ष से आया एक भारी-भरकम उल्कापिंड यहाँ टकराया था।
उस टक्कर की ताक़त से बेसाल्ट चट्टान में लगभग पौने दो किलोमीटर चौड़ा गहरा गड्ढा बन गया।
यह दुनिया का एकमात्र ऐसा गड्ढा है जो पूरी तरह बेसाल्टिक चट्टान पर बना हुआ है।
इस झील का पानी एक साथ खारा और क्षारीय दोनों तरह के दुर्लभ गुण दिखाता है।
जून दो हज़ार बीस में यह पूरी झील अचानक कुछ ही दिनों में चमकदार गुलाबी रंग में बदल गई।
वैज्ञानिकों ने पाया कि नमक पसंद करने वाले 'हेलोआर्किया' सूक्ष्मजीवों के कारण यह रंग बदला था।
प्रकृति के ऐसे अविश्वसनीय रहस्यों के लिए भारत अनफोल्डेड को फ़ॉलो और सब्सक्राइब करें!
```

The document's own note: Visually striking mystery: the sudden pink transformation acts as a powerful retention magnet. Bridges astronomy, geology, and biology within a single accessible Indian location. Strong curiosity hook suitable for nature and science discovery audiences.

Judge: not scored yet.

### 5. India’s Cold War Under The Rohtang Pass

Hindi title: पीर पंजाल के सीने में बनी दुनिया की सबसे लंबी हाइवे टनल

Hook: जिस बर्फीले रोहतांग दर्रे को पार करने में पहले घंटों खतरनाक रास्तों पर जान का जोखिम होता था, आज भारत ने पहाड़ को चीरकर वहाँ से सुपरहाइवे गुज़ार दिया है।

In the document: SCRIPT (numbered, as written)

```
समुद्र तल से दस हज़ार फीट की ऊँचाई पर नौ किलोमीटर लंबी टनल बनाना क्या मुमकिन है?
भारतीय बॉर्डर रोड्स ऑर्गनाइजेशन ने मनाली-लेह मार्ग पर यह कारनामा कर दिखाया है।
यह है सामरिक रूप से बेहद अहम रोहतांग के नीचे बनी अटल टनल।
पहले सर्दियों के भारी बर्फबारी में रोहतांग दर्रा छह महीनों के लिए पूरी तरह बंद हो जाता था।
सुरंग की खुदाई के दौरान सेरी नाला फ़ॉल्ट ज़ोन में प्रति सेकंड एक सौ चालीस लीटर पानी का रिसाव हुआ।
भारी मलबे और दलदल के बावजूद इंजीनियर्स ने मॉडर्न न्यू ऑस्ट्रि यन टनलिंग मेथड का इस्तेमाल किया।
आज यह टनल मनाली और केलांग के बीच का सफ़र चार से पाँच घंटे कम कर देती है।
हर अस्सी मीटर पर इमरजेंसी एग्ज़िट और मॉडर्न फायर सेफ्टी सिस्टम से यह पूरी तरह सुरक्षित है।
हमारे देश के जांबाज इंजीनियर्स की मेहनत को सलाम करने के लिए एक लाइक ज़रूर करें!
```

The document's own note: Extreme survival and engineering adversity (freezing cold, cave-ins, water hazards). Immediate everyday relevance to travelers visiting Himachal Pradesh and Ladakh. Strong national defense and border infrastructure significance.

Judge: not scored yet.

### 6. The Living Bridges of Meghalaya That Grow Stronger With Time

Hindi title: मेघालय के जीवित पुल जो वक्त के साथ और भी मज़बूत होते हैं

Hook: जहाँ आधुनिक कंक्रीट और लोहे के पुल नमी से सड़ जाते हैं, वहीं भारत के खासी जनजातियों ने जीवित पेड़ों की जड़ों से ऐसे पुल बनाए जो सदियों तक जिंदा रहते हैं।

In the document: SCRIPT (numbered, as written)

```
क्या आपने कभी ऐसे पुल के बारे में सुना है जो लोहे या सीमेंट का नहीं, बल्कि जिंदा पेड़ का हो?
मेघालय के घने जंगलों में खासी और जयंतिया जनजाति के लोग सदियों से यह चमत्कार करते आ रहे हैं।
वे रबर के पेड़ यानी फाइकस इलास्टिका की हवाई जड़ों को बांस के सहारे नदी के पार दिशा देते हैं।
जड़ों को दूसरी तरफ की ज़मीन में जड़ पकड़ने में पंद्रह से बीस साल का वक्त लगता है।
कंक्रीट और स्टील के पुल जहां पानी से धीरे-धीरे कमज़ोर होते हैं, यह पुल समय के साथ और मज़बूत होते हैं।
इनमें सबसे विख्यात चेरापूंजी का उम्शियांग डबल-डेकर ब्रिज है।
यह जीवित पुल एक साथ पचास से अधिक लोगों का वजन आसानी से संभाल सकते हैं।
यह दुनिया में इंसान और प्रकृति के सह-अस्तित्व का सबसे अद्भुत उदाहरण है।
भारत की इस अनूठी धरोहर को दुनिया तक पहुँचाने के लिए वीडियो शेयर और चैनल सब्सक्राइब करें!
```

The document's own note: Highly organic, visually mesmerizing green aesthetic stands out in busy feeds. Introduces indigenous environmental technology, appealing to eco-conscious and cultural viewers. "Living architecture" is an evergreen viral concept globally.

Judge: not scored yet.

### 7. India’s 45,000-Ton Atmanirbhar Giant

Hindi title: 45,000 टन का स्वदेशी तैरता हुआ शहर: आईएनएस विक्रांत

Hook: पैंतालीस हज़ार टन वजनी, दो फुटबॉल मैदानों से बड़ा और समंदर पर भारत का सबसे अभेद्य किला! यह है हमारा पहला स्वदेशी विमानवाहक पोत—आईएनएस विक्रांत।

In the document: SCRIPT (numbered, as written)

```
समंदर में तैरता एक ऐसा शहर जो एक साथ दर्जनों लड़ाकू विमानों को लेकर चल सकता है!
यह है आईएनएस विक्रांत, भारत में बना पहला स्वदेशी एयरक्राफ्ट कैरियर।
दो सौ बासठ मीटर लंबा यह युद्धपोत दो बड़े फुटबॉल मैदानों से भी बड़ा है।
इसके निर्माण में छियाहत्तर प्रतिशत से अधिक उपकरण और तकनीक पूरी तरह भारतीय हैं।
इसमें लगा विशेष डीएमआर स्टील भारत की अपनी सेल कंपनी ने तैयार किया है।
इसके अंदर चौदह डेक हैं और लगभग सत्रह सौ नौसैनिकों के रहने का इंतज़ाम है।
इसकी चार गैस टर्बाइन मिलकर अठासी मेगावाट से ज्यादा बिजली पैदा करती हैं।
इस पर मौजूद स्की-जंप रनवे से फाइटर जेट्स पलक झपकते ही उड़ान भर सकते हैं।
भारत की इस महाशक्तिशाली नौसेना के लिए एक सैल्यूट और सब्सक्राइब ज़रूर दबाएं!
```

The document's own note: High-octane military and defense theme with exceptional visual production values. Focus on self-reliance (Atmanirbhar Bharat) sparks strong community interaction. Fighter jet launch and arrested landing footage provides intense kinetic stimulation.

Judge: not scored yet.

### 8. The 1,600-Year-Old Pillar That Refuses to Rust

Hindi title: सोलह सौ साल पुराना रहस्य: दिल्ली का लौह स्तंभ जिस पर जंग नहीं लगता

Hook: सोलह सौ सालों से आंधी, धूप और लगातार मानसूनी बारिश में खड़े रहने के बाद भी इस लोहे के खंभे पर जंग का एक निशान तक नहीं लगा।

In the document: SCRIPT (numbered, as written)

```
अगर आप लोहे को खुले में छोड़ दें, तो कुछ ही महीनों में उसमें जंग लग जाती है।
लेकिन दिल्ली के कुतुब परिसर में खड़ा यह लौह स्तंभ सोलह सौ सालों से जंग को चुनौती दे रहा है!
गुप्त साम्राज्य के राजा चंद्रगुप्त द्वितीय के समय स्थापित यह खंभा छह टन से ज्यादा वजनी है।
भयंकर गर्मी, सर्दी और सैकड़ों मानसूनी बारिशों के बावजूद यह आज भी बिल्कुल बेदाग है।
आधुनिक वैज्ञानिकों ने जब इस पर शोध किया, तो एक चौंकाने वाला सच सामने आया।
प्राचीन भारतीय धातुकर्मियों ने लोहे में फॉस्फोरस की मात्रा अधिक रखी थी।
इससे खंभे की बाहरी सतह पर एक अदृश्य सुरक्षा कवच 'मिसावाइट' बन गया।
यह कवच हवा और नमी को लोहे के सीधे संपर्क में आने ही नहीं देता।
हमारे पूर्वजों के इस उन्नत धातु विज्ञान के लिए चैनल को सब्सक्राइब ज़रूर करें!
```

The document's own note: Universal frame of reference: everyone understands that iron rusts, creating an immediate paradox. Demystifies "ancient magic" using clear, verifiable metallurgical science. Short, punchy historical explanation that respects intellectual curiosity.

Judge: not scored yet.

### 9. The Desert Metropolis With Advanced Plumbing 4,500 Years Ago

Hindi title: 4500 साल पहले रेगिस्तान में पानी रोकने का बेजोड़ हड़प्पा सिस्टम

Hook: साढ़े चार हज़ार साल पहले, जब दुनिया के कई हिस्सों में लोग बुनियादी झोपड़ियों में रहते थे, तब कच्छ के रेगिस्तान में भारतीयों ने दुनिया का सबसे उन्नत जल संचयन नेटवर्क बना लिया था।

In the document: SCRIPT (numbered, as written)

```
क्या साढ़े चार हज़ार साल पहले रेगिस्तान के बीच एक हाइ-टेक शहर बस सकता था?
यह है गुजरात के कच्छ में स्थित धोलावीरा, जो सिंधु घाटी सभ्यता का एक प्रमुख केंद्र था।
जहाँ बंजर रेगिस्तान में बारिश की एक-एक बूंद के लिए तरसना पड़ता था, वहाँ हड़प्पा के लोगों ने कमाल कर दिया।
उन्होंने पूरे शहर के चारों तरफ सोलह विशाल पत्थर-तराशे जलाशय बनाए।
मनहर और मानसर मौसमी नदियों पर बांध बनाकर बरसात के बाढ़ के पानी को रोक लिया जाता था।
भूमिगत नालियों और फिल्टर चैंबरों से होकर पानी साफ होकर इन विशाल कुंडों में भरता था।
यह प्राचीन सिस्टम लाखों लीटर शुद्ध पानी सालों तक सुरक्षित रख सकता था।
उनकी वॉटर इंजीनियरिंग आज के आधुनिक शहरों के लिए भी एक बड़ी सीख है।
हमारे पूर्वजों की इस अद्भुत समझदारी पर एक लाइक और सब्सक्राइब तो बनता है!
```

The document's own note: Directly challenges stereotypes about ancient living standards through concrete archeological proof. High relevance to contemporary discussions on urban water management and climate resilience. Desert aesthetics provide a dramatic, cinematic visual palette.

Judge: not scored yet.

### 10. India's 20,000-Year Clean Energy Secret

Hindi title: थोरियम का भंडार: भारत का 20,000 साल लंबा ऊर्जा चक्र

Hook: भारत के पास दुनिया के सबसे बड़े थोरियम भंडार हैं—इतनी ऊर्जा कि हमारा देश अगले कई सदियों तक पूरी दुनिया को बिजली दे सकता है। और इसकी चाबी हाल ही में कल्पक्कम में घूम चुकी है।

In the document: SCRIPT (numbered, as written)

```
क्या भारत के समुद्री तटों पर दुनिया की सबसे बड़ी ऊर्जा क्रांति का ईंधन छुपा है?
केरल और ओडिशा की काली रेत में प्रचुर मात्रा में थोरियम मौजूद है।
भारत के पास दुनिया के कुल थोरियम का लगभग पच्चीस प्रतिशत हिस्सा सुरक्षित है।
महान वैज्ञानिक डॉ. होमी जहांगीर भाभा ने तीन चरणों वाले परमाणु ऊर्जा कार्यक्रम का खाका खींचा था।
इसका सबसे मुश्किल दूसरा चरण हाल ही में कल्पक्कम में कोर लोडिंग के साथ शुरू हुआ।
यह है भारत का प्रोटोटाइप फास्ट ब्रीडर रिएक्टर, जो खपत से ज़्यादा ईंधन खुद बनाता है!
इसे ठंडा रखने के लिए खतरनाक लिक्विड सोडियम का इस्तेमाल किया जाता है, जो पानी के संपर्क में आते ही फट जाता है।
जब तीसरा चरण पूरा होगा, तो भारत सदियों तक बिना किसी विदेशी मदद के स्वच्छ ऊर्जा बनाएगा।
भारत के इस वैज्ञानिक भविष्य के लिए एक लाइक और सब्सक्राइब करना न भूलें!
```

The document's own note: High-stakes futuristic science narrative with deep national sovereignty implications. Explains the mysterious "breeder reactor" concept (generates more fuel than it consumes) simply. Very topical following recent milestone achievements at Kalpakkam.

Judge: not scored yet.

## Wabi

Wabi: Word document, sent 9 Dec 23:53

One block per topic with a Hindi title, HOOK, FACTS, SCRIPT, VISUALS, SCENE LIST, WHY IT WORKS and, where it had one, a research caveat.

### 1. Atal Tunnel — The Road Beneath the Himalayas

Hindi title: पहाड़ के नीचे बना रास्ता

Hook: एक ऐसा रास्ता, जहाँ सर्दियों में भी पहाड़ रास्ता नहीं रोक सकते!

In the document: SCRIPT Hindi (9 lines)

```
हिमालय में एक ऐसा रास्ता है, जो पहाड़ के नीचे से गुजरता है।
इसका नाम है अटल टनल।
यह सुरंग 9.02 किलोमीटर लंबी है।
इसे पीर पंजाल की पहाड़ियों के नीचे बनाया गया है।
समुद्र तल से इसकी ऊंचाई लगभग 3,000 मीटर है।
इसका उद्घाटन 3 अक्टूबर 2020 को हुआ था।
पहले भारी बर्फबारी से लाहौल-स्पीति लगभग छह महीने कट जाता था।
अब यह रास्ता पूरे साल संपर्क बनाए रखने में मदद करता है।
इससे मनाली और लेह के बीच सड़क दूरी 46 किलोमीटर कम हुई है।
```

The document's own note: The contrast between a snow-blocked Himalayan road and a tunnel through the mountain makes the engineering immediately understandable. Research caveat: Independent BRO technical page supporting each measurement is not identified; the generic BRO homepage is not sufficient evidence by itself.

Judge: not scored yet.

### 2. Bogibeel Bridge — India's Double-Deck River Crossing

Hindi title: नदी के ऊपर सड़क, नीचे रेल

Hook: इस पुल पर सड़क भी है और रेलवे लाइन भी!

In the document: SCRIPT Hindi (9 lines)

```
असम में एक ऐसा पुल है, जिसके ऊपर सड़क और नीचे रेलवे लाइन है।
इसका नाम है बोगीबील ब्रिज।
यह ब्रह्मपुत्र नदी के ऊपर बनाया गया है।
इस पुल की लंबाई लगभग 4.94 किलोमीटर है।
इसके ऊपरी हिस्से में तीन लेन की सड़क है।
और निचले हिस्से में दो रेलवे लाइनें हैं।
इसका निर्माण अप्रैल 2002 में शुरू हुआ था।
25 दिसंबर 2018 को इसे देश को समर्पित किया गया।
यह पुल डिब्रूगढ़ और धेमाजी जिलों को जोड़ता है।
```

The document's own note: The two-level design is a simple, striking visual reveal. Research caveat: Construction commencement date should be checked against original project records. Image licence and author should be reconfirmed on the individual Commons file page.

Judge: not scored yet.

### 3. Pir Panjal Railway Tunnel — A Train Through a Mountain

Hindi title: पहाड़ के आर-पार दौड़ती ट्रेन

Hook: एक ट्रेन, जो पूरे पहाड़ के नीचे से गुजरती है!

In the document: SCRIPT Hindi (9 lines)

```
कश्मीर की पहाड़ियों के नीचे से एक ट्रेन गुजरती है।
लेकिन यह कोई साधारण रेलवे सुरंग नहीं है।
इसे पीर पंजाल रेलवे टनल कहा जाता है।
इसकी लंबाई लगभग 11.2 किलोमीटर है।
यह पीर पंजाल पर्वत श्रृंखला के नीचे से गुजरती है।
28 दिसंबर 2012 को इसमें पहली ट्रायल ट्रेन चली थी।
26 जून 2013 को इसे देश को समर्पित किया गया।
यह बनिहाल और काजीगुंड के बीच रेलवे संपर्क का हिस्सा है।
पूरी 17.7 किलोमीटर की रेल लाइन इस क्षेत्र की कनेक्टिविटी बदलती है।
```

The document's own note: A railway journey beneath a Himalayan mountain provides a natural beginning-to-end visual story. Research caveat: Verify commissioning date and distinguish trial operations from passenger services.

Judge: not scored yet.

### 4. Kolkata Underwater Metro — A Train Beneath the Hooghly

Hindi title: नदी के नीचे दौड़ती मेट्रो

Hook: भारत में अब ट्रेन नदी के नीचे से भी गुजरती है!

In the document: SCRIPT Hindi (9 lines)

```
कोलकाता में अब मेट्रो नदी के नीचे से भी गुजरती है।
यह नदी है हुगली।
यहां ईस्ट-वेस्ट मेट्रो के लिए दो सुरंगें बनाई गई हैं।
नदी के नीचे सुरंग का हिस्सा लगभग 520 मीटर लंबा है।
इन्हें बनाने के लिए खास टनल बोरिंग मशीनों का इस्तेमाल हुआ।
ये मशीनें मिट्टी के दबाव को नियंत्रित करते हुए खुदाई करती हैं।
15 मार्च 2024 को इस हिस्से में यात्रियों के साथ पहली मेट्रो चली।
हावड़ा मेट्रो स्टेशन जमीन से लगभग 30 मीटर नीचे है।
अब शहर की यात्रा नदी के नीचे से भी संभव है।
```

The document's own note: A familiar metro ride becomes surprising when the route is revealed to pass beneath a river. Research caveat: Check the 520 m figure refers specifically to the underwater stretch, not the entire tunnel.

Judge: not scored yet.

### 5. Tehri Dam — The Giant Wall Holding Back Water

Hindi title: पहाड़ों के बीच बना विशाल बांध

Hook: इस बांध की ऊंचाई एक विशाल इमारत जैसी है!

In the document: SCRIPT Hindi (9 lines)

```
उत्तराखंड में पहाड़ों के बीच एक विशाल बांध बना है।
इसका नाम है टिहरी डैम।
यह भागीरथी नदी पर बनाया गया है।
इसकी ऊंचाई 260.5 मीटर है।
यह मिट्टी और चट्टानों से बना एक विशाल बांध है।
इसके ऊपर की लंबाई 575 मीटर है।
इसकी पहली जलविद्युत परियोजना की क्षमता 1,000 मेगावाट है।
इसके भूमिगत पावरहाउस में 250 मेगावाट की चार यूनिट हैं।
इन यूनिटों ने 2006 और 2007 के बीच काम करना शुरू किया।
```

The document's own note: The underground powerhouse and massive dam structure offer two distinct engineering reveals. Research caveat: Independent confirmation of the 575 m top length is needed; THDC is the primary source.

Judge: not scored yet.

### 6. Bhakra Nangal Dam — A Landmark of India's Early Engineering

Hindi title: आज़ाद भारत का विशाल बांध

Hook: आज़ाद भारत के शुरुआती बड़े इंजीनियरिंग प्रोजेक्ट्स में से एक!

In the document: SCRIPT Hindi (9 lines)

```
हिमाचल प्रदेश में सतलुज नदी पर बना है भाखड़ा बांध।
यह आज़ाद भारत के शुरुआती बड़े इंजीनियरिंग प्रोजेक्ट्स में से एक है।
इसकी ऊंचाई 225.55 मीटर है।
इसके निर्माण की शुरुआत 17 नवंबर 1955 को हुई थी।
22 अक्टूबर 1963 को इसे देश को समर्पित किया गया।
इसके पीछे बना जलाशय गोबिंद सागर कहलाता है।
इसकी कुल भंडारण क्षमता 9,621 मिलियन घन मीटर है।
इसके दोनों पावरहाउस की संयुक्त क्षमता 1,415 मेगावाट है।
यह बांध पानी और बिजली दोनों के लिए महत्वपूर्ण है।
```

The document's own note: Archival construction images paired with the present-day dam show the scale of India's early infrastructure development. Research caveat: Verify construction-start date against original project records and clarify the precise meaning of commencement.

Judge: not scored yet.

### 7. Dholavira — How the Harappans Managed Water

Hindi title: 5,000 साल पुरानी जल इंजीनियरिंग

Hook: जब आधुनिक पाइपलाइन नहीं थीं, तब भी पानी जमा होता था!

In the document: SCRIPT Hindi (9 lines)

```
गुजरात के कच्छ में एक प्राचीन शहर के अवशेष मिले हैं।
इसका नाम है धोलावीरा।
यह हड़प्पा सभ्यता का एक महत्वपूर्ण पुरातात्विक स्थल है।
यहां बसावट के शुरुआती प्रमाण लगभग 3000 ईसा पूर्व के हैं।
यह शहर लगभग 1,500 वर्षों तक आबाद रहा।
लेकिन इसकी सबसे दिलचस्प बात है इसकी जल व्यवस्था।
यहां पानी जमा करने के लिए विशाल जलाशय बनाए गए थे।
निकासी और जल प्रबंधन भी शहर की योजना का हिस्सा थे।
2021 में धोलावीरा को यूनेस्को विश्व धरोहर सूची में शामिल किया गया।
```

The document's own note: The central question—how an ancient city in a dry region managed water—creates immediate curiosity. Research caveat: Ancient settlement chronology and duration need careful wording; UNESCO and ASI are not necessarily independent confirmations.

Judge: not scored yet.

### 8. Rani-ki-Vav — The Stepwell Built Like an Inverted Temple

Hindi title: जमीन के नीचे छिपा महल

Hook: यह कुआं नीचे उतरता है, लेकिन दिखता मंदिर जैसा है!

In the document: SCRIPT Hindi (9 lines)

```
गुजरात में जमीन के नीचे एक अद्भुत संरचना मौजूद है।
इसे रानी की वाव कहा जाता है।
यह पाटन में सरस्वती नदी के किनारे स्थित है।
इसका निर्माण 11वीं शताब्दी में एक स्मारक के रूप में हुआ था।
इसमें सीढ़ियों के सात स्तर हैं।
दीवारों पर 500 से अधिक प्रमुख मूर्तियां बनी हैं।
इसके अलावा 1,000 से अधिक छोटी मूर्तियां भी मौजूद हैं।
सबसे गहरा हिस्सा जमीन से 23 मीटर नीचे स्थित है।
यह संरचना पानी के स्रोत को कला और वास्तुकला से जोड़ती है।
```

The document's own note: A descending camera move through seven architectural levels creates a strong vertical-video payoff. Research caveat: Exact sculpture counts and dimensions should be checked against the detailed UNESCO description; sources may repeat the same underlying inventory.

Judge: not scored yet.

### 9. Chandrayaan-3 — India's Journey to the Moon

Hindi title: चांद तक पहुंचने का भारतीय सफर

Hook: चांद पर उतरने से पहले इस मिशन ने कितने चरण पार किए?

In the document: SCRIPT Hindi (9 lines)

```
14 जुलाई 2023 को भारत ने चंद्रयान-3 लॉन्च किया।
इसका लक्ष्य था चांद की सतह पर सुरक्षित लैंडिंग करना।
इस मिशन में तीन मुख्य हिस्से थे।
प्रोपल्शन मॉड्यूल, विक्रम लैंडर और प्रज्ञान रोवर।
23 अगस्त 2023 को विक्रम ने चांद पर सफल लैंडिंग की।
इसके बाद प्रज्ञान रोवर ने चांद की सतह पर चलना शुरू किया।
इस छोटे रोवर का वजन लगभग 26 किलोग्राम था।
इसे एक चंद्र दिवस यानी लगभग 14 पृथ्वी दिनों के लिए डिजाइन किया गया था।
यह मिशन भारत की अंतरिक्ष इंजीनियरिंग की बड़ी उपलब्धि बना।
```

The document's own note: Launch, orbit, descent and landing naturally build suspense toward the touchdown. Research caveat: Verify the rover's stated mass and distinguish planned operational life from actual mission activity. Commons categories are not blanket licences.

Judge: not scored yet.

### 10. Mangalyaan — India's First Mission to Mars

Hindi title: भारत का मंगल तक का सफर

Hook: छह महीने की योजना, लेकिन मंगल की कक्षा में सालों तक सफर!

In the document: SCRIPT Hindi (9 lines)

```
भारत ने एक ऐसा अंतरिक्ष यान भेजा, जिसका लक्ष्य था मंगल ग्रह।
इस मिशन का नाम था मंगलयान।
इसे 5 नवंबर 2013 को श्रीहरिकोटा से लॉन्च किया गया।
यह भारत का पहला इंटरप्लेनेटरी मिशन था।
24 सितंबर 2014 को यह मंगल की कक्षा में पहुंच गया।
इसमें पांच वैज्ञानिक उपकरण लगाए गए थे।
इनका उद्देश्य मंगल की सतह और वातावरण का अध्ययन करना था।
इसकी शुरुआती योजना सिर्फ छह महीने की थी।
लेकिन यह अंतरिक्ष यान आठ साल से ज्यादा समय तक मंगल की कक्षा में काम करता रहा।
```

The document's own note: The contrast between the planned six-month life and more than eight years of operation creates a strong final reveal. Research caveat: Clarify planned mission duration, actual operational duration and final mission termination; avoid implying the spacecraft is still operating.

Judge: not scored yet.

## Thaura

Thaura: 9-page PDF, sent 10 Dec 02:53

One block per topic with HOOK, FACTS with two source links each, a single-paragraph SCRIPT with its character count, VISUALS and SCENES.

### 1. The Tunnel Under the Glacier

Hindi title: अटल सुरंग

Hook: A highway tunnel buried under a Himalayan pass, open all year.

In the document: SCRIPT (481 chars)

```
हिमालय के बर्फीले रोहतांग दर्रे के नीचे एक बड़ा राज़ छिपा है। इस दर्रे के नीचे 9.02 किलोमीटर लंबी सुरंग बनी है। इसका नाम है अटल सुरंग, हिमाचल प्रदेश में। 10,000 फीट से ऊंचाई पर यह दुनिया की सबसे लंबी हाईवे सुरंग है। इसे बॉर्डर रोड्स ऑर्गेनाइजेशन ने कठिन परिस्थितियों में बनाया। 3 अक्टूबर 2020 को इसे देश को समर्पित किया गया। अब मनाली से लाहौल-स्पीति घाटी पूरे साल जुड़ी रहती है। पहले हर साल करीब छह महीने यह घाटी बाकी दुनिया से कट जाती थी। आइए, इस अद्भुत सुरंग के अंदर की सैर करें।
```

Judge: not scored yet.

### 2. The Tallest Statue on Earth

Hindi title: स्टैच्यू ऑफ यूनिटी

Hook: The world's tallest statue is not where you think.

In the document: SCRIPT (462 chars)

```
दुनिया की सबसे ऊंची मूर्ति कहां है? भारत में! गुजरात की नर्मदा नदी किनारे खड़ी है एकता की विशाल मूर्ति। स्टैच्यू ऑफ यूनिटी 182 मीटर ऊंची है। यह मूर्ति सरदार वल्लभभाई पटेल को समर्पित है। यह स्टैच्यू ऑफ लिबर्टी से लगभग दोगुनी ऊंची है। 31 अक्टूबर 2018 को इसे देश को समर्पित किया गया। गिनीज वर्ल्ड रिकॉर्ड्स ने इसे दुनिया की सबसे ऊंची मूर्ति दर्ज किया है। इसके निर्माण में भारतीय इंजीनियरिंग का अद्भुत कमाल देखने को मिला। आखिर 182 मीटर की मूर्ति बनती कैसे है? देखिए।
```

Judge: not scored yet.

### 3. India's Longest Sea Bridge

Hindi title: अटल सेतु

Hook: A bridge so long it halves a two-hour drive.

In the document: SCRIPT (451 chars)

```
समुद्र के ऊपर तैरता भारत का सबसे लंबा समुद्री पुल। महाराष्ट्र में यह पुल मुंबई से नवी मुंबई शहर जोड़ता है। इस पुल की कुल लंबाई 21.8 किलोमीटर है। इसमें से 16.5 किलोमीटर हिस्सा समुद्र के ऊपर बना है। 12 जनवरी 2024 को प्रधानमंत्री ने इसका उद्घाटन किया। अब यह सफर दो घंटे से घटकर करीब 20 मिनट का रह गया है। यह भारत का सबसे लंबा सी ब्रिज कहलाता है। इसे जापान की सहायता एजेंसी के वित्तपोषण से बनाया गया। इस विशाल पुल पर ड्राइव का खूबसूरत सफर अब आप खुद देखिए।
```

Judge: not scored yet.

### 4. India's Tallest Dam

Hindi title: तेहरी बांध

Hook: A dam so tall it swallowed an entire town.

In the document: SCRIPT (454 chars)

```
गंगा के उदगम भागीरथी नदी पर खड़ा है देश का सबसे ऊंचा बांध। उत्तराखंड के तेहरी जिले में यह बांध 260.5 मीटर ऊंचा है। यह मिट्टी और चट्टान से बना मजबूत ढांचा है। इसकी विशाल झील पहाड़ी घाटी में दूर तक फैली है। इसके जलाशय में पुराना तेहरी शहर पूरा डूब गया। इसके लिए करीब एक लाख लोगों को उजड़ना पड़ा। फिर भी यह दुनिया के सबसे बड़े जलविद्युत प्रोजेक्ट्स में गिना जाता है। इतनी ऊंची बांध की दीवार आपको देखकर हैरान कर देगी। चलिए, इस विशाल बांध की पूरी कहानी देखें।
```

Judge: not scored yet.

### 5. India Lands at the Moon's South Pole

Hindi title: चंद्रयान-3

Hook: 6:04 pm, 23 August 2023. India touches the Moon.

In the document: SCRIPT (456 chars)

```
23 अगस्त 2023, शाम के ठीक 6 बजकर 4 मिनट पर। चंद्रमा के दक्षिणी ध्रुव के पास धीरे-धीरे उतरा विक्रम लैंडर। चंद्रयान-3 ने इतिहास रच दिया। चंद्रमा के दक्षिणी ध्रुव क्षेत्र में उतरने वाला भारत दुनिया का पहला देश बना। इससे पहले केवल तीन देश चंद्रमा पर उतर पाए थे। इसके साथ प्रज्ञान रोवर ने चांद की धरती पर कदम रखे। यह मिशन 14 जुलाई 2023 को लॉन्च हुआ था। 69 डिग्री दक्षिण पर उतरना हर किसी के लिए आसान नहीं था। चांद पर भारत का यह ऐतिहासिक कदम, अब पूरी कहानी देखिए।
```

Judge: not scored yet.

### 6. India's Longest River Bridge

Hindi title: भूपेन हजारिका सेतु

Hook: Nine kilometres of bridge over a river that floods.

In the document: SCRIPT (463 chars)

```
ब्रह्मपुत्र नदी पर खड़ा भारत का सबसे लंबा नदी पुल, असम में। असम का ढोला-सदिया पुल 9.15 किलोमीटर लंबा है। इसे भूपेन हजारिका सेतु के नाम से भी जाना जाता है। 26 मई 2017 को प्रधानमंत्री नरेंद्र मोदी ने इसका उद्घाटन किया। यह पुल असम को अरुणाचल प्रदेश से सीधा जोड़ता है। ब्रह्मपुत्र की सहायक लोहित नदी के ऊपर यह विशाल पुल बना है। पहले छह घंटे का यह सफर अब सिर्फ एक घंटे का रह गया। इससे करीब 165 किलोमीटर का रास्ता बच जाता है। इस रिकॉर्ड तोड़ पुल की पूरी कहानी अब देखिए।
```

Judge: not scored yet.

### 7. The Temple Carved Out of a Mountain

Hindi title: कैलास मंदिर, एलोरा

Hook: Sculptors removed a mountain and found a temple.

In the document: SCRIPT (455 chars)

```
एक पूरे पहाड़ को काटकर बनाया गया एक पूरा मंदिर। महाराष्ट्र के एलोरा का कैलास मंदिर, गुफा नंबर 16। यह दुनिया का सबसे बड़ा एकपाषाण, यानी एक ही चट्टान का शिल्प है। इसे ऊपर से नीचे की ओर काटते हुए उकेरा गया। आठवीं सदी में राष्ट्रकूट राजा कृष्ण प्रथम के समय इसका निर्माण हुआ। औजार थे सिर्फ छेनी और हथौड़ा, बस इतना ही। एक ही चट्टान से निकला यह पूरा मंदिर परिसर। 1983 में एलोरा की गुफाएं यूनेस्को विश्व धरोहर घोषित हुईं। ऐसा चमत्कार दोबारा बनता कैसे होगा? देखिए।
```

Judge: not scored yet.

### 8. The World's Largest Stone Sundial

Hindi title: जंतर मंतर, जयपुर

Hook: A clock made of stone, accurate to two seconds.

In the document: SCRIPT (453 chars)

```
पत्थरों से बनी दुनिया की सबसे बड़ी घड़ी, सुनकर हैरान हुए? राजस्थान के जयपुर के जंतर मंतर में है सम्राट यंत्र। यह 27 मीटर ऊंचा विशाल सूर्यघड़ी है। इसे दुनिया का सबसे बड़ा पत्थर का सूर्यघड़ी माना जाता है। इससे समय की गणना करीब दो सेकंड की सटीकता से होती है, यकीन कीजिए। महाराजा सवाई जय सिंह द्वितीय ने यह पूरी वेधशाला बनवाई थी। 1734 में इसका निर्माण पूरा हुआ। यहां कुल 19 खगोलीय यंत्र आज भी वहीं खड़े हैं। 2010 में यूनेस्को विश्व धरोहर बना यह अद्भुत स्थल।
```

Judge: not scored yet.

### 9. The 4,000-Year-Old Port

Hindi title: लोथल

Hook: Archaeologists found a dockyard older than most nations.

In the document: SCRIPT (471 chars)

```
इतिहास के पुराने पन्नों में छिपा एक प्राचीन बंदरगाह। पश्चिम भारत के गुजरात में बसा हड़प्पा युगीन शहर लोथल। यहां मिला ईंटों से बना विशाल डॉकयार्ड, यानी जहाजों की गोदी। इसकी खुदाई 1955 से 1962 तक लगातार चली। इस खुदाई को प्रसिद्ध पुरातत्वविद् एस आर राव ने अंजाम दिया था। यह बस्ती करीब 2400 से 1900 ईसा पूर्व तक फली-फूली थी। कई विद्वान इस ईंटों के ढांचे को डॉकयार्ड मानते हैं। लेकिन कुछ अन्य विद्वान इसकी पहचान पर सवाल भी उठाते हैं। प्राचीन इस बंदरगाह की सैर आइए, चलिए कीजिए।
```

Judge: not scored yet.

### 10. India Builds Its Own Aircraft Carrier

Hindi title: आईएनएस विक्रांत

Hook: The biggest warship India ever built, built at home.

In the document: SCRIPT (468 chars)

```
भारत ने अपना विमानवाहक पोत पूरी तरह खुद, अपने यहां बनाया है। आईएनएस विक्रांत, देश का पहला स्वदेशी विमानवाहक पोत, गर्व की बात! 2 सितंबर 2022 को कोच्चि में इसे भारतीय नौसेना में शामिल किया गया। इस विशाल जहाज को कोचीन शिपयार्ड ने बनाया है। इस विशाल युद्धपोत का वजन करीब 45,000 टन है। इसके करीब 76 प्रतिशत हिस्से भारत में ही बनाए गए हैं। यह अब तक भारत में कभी बना सबसे बड़ा युद्धपोत है। इसका डिजाइन नौसेना की अपनी टीम ने तैयार किया। इस विशाल पोत की पूरी कहानी अब आप देखिए।
```

Judge: not scored yet.
