# Topic seeds

One JSON file per future episode, named `NN-slug.json` (for example `03-atal-tunnel.json`).
The daily workflow's drafting step takes the first seed with `"used": false`, writes the
episode from it, and flips the flag.

The seed carries everything that has to be verified by a person, because the drafting model
is only allowed to phrase what is already here. Its numbers gate rejects any figure in the
Hindi script that does not appear in `facts`.

```json
{
  "slug": "03-atal-tunnel",
  "title": "Atal Tunnel: The Longest Highway Tunnel Above 10,000 Feet | Bharat Unfolded #Shorts",
  "title_main": "अटल टनल",
  "title_sub": "रोहतांग के नीचे",
  "angle": "one line on why this project is interesting",
  "stamp": "चुनौती",
  "dim": 45,
  "format": "E",
  "facts": [
    {
      "claim": "Atal Tunnel is 9.02 km long",
      "value": "9.02",
      "unit": " km",
      "short": "लंबाई",
      "sources": [
        {"url": "https://...", "publisher": "PIB"},
        {"url": "https://...", "publisher": "Hindustan Times"}
      ]
    }
  ],
  "photos": [
    {
      "file": "atal_portal.jpg",
      "page": "https://commons.wikimedia.org/wiki/File:...",
      "author": "Photographer name",
      "licence": "CC BY-SA 4.0",
      "source": "Wikimedia Commons"
    }
  ],
  "music": {"title": "Documentary", "author": "AtlasAudio", "licence": "Pixabay Content License"}
}
```

Rules the gates enforce:
- every fact needs two distinct source URLs from two distinct publishers
- every photo needs author, licence and source, and the Commons page must carry an allowed
  licence (CC0, CC BY, CC BY-SA, public domain, GODL-India)
- the script must come out between 450 and 750 characters, 8 to 10 lines
- any number in the script that is not in `facts` blocks the episode
- `short` is the label used on the on-screen counter for that fact (keep it to two or three words)
- `stamp` prints a red stamp on the second-to-last scene; drop the key for none
- optional `overlays` maps a scene index (as a string) to a full overlay object when you want
  to control one scene by hand; see `episodes/01-chenab-bridge/scenes.json` for the shapes
