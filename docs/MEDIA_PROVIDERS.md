# Image providers: the shape the pipeline accepts

Commons is one source, not the only one. A museum, a national archive or a government library often
holds the right picture of an Indian subject, and today none of them can be used because
`tools/fetch_photos.py` only speaks Commons. This is the contract for adding another provider without
touching the bar.

## What a provider is

A module at `tools/providers/<name>.py` exposing:

| name | what it is |
| --- | --- |
| `NAME` | the string a photo record names, e.g. `met` |
| `search(query, min_short_side)` | returns candidate dicts; may return none |
| `fetch(candidate, dest_path)` | writes the file and returns the path; raises `ProviderRefused` when the provider itself says no, `ProviderUnavailable` when it cannot be reached |
| `licence_of(candidate)` | returns `(licence_string, rights_url, credit_line)` from the provider's own record, never guessed |

A candidate carries at least: `provider`, `id`, `title`, `page_url`, `image_url`, `author`, `licence`,
`licence_url`, `credit`, `width`, `height`, `rights_statement`.

## What the pipeline does with it

`tools/media_provider.accept(candidate)` is the only place the bar is applied, and it refuses when:

1. `licence_policy.reason()` refuses the licence string. A provider cannot lower this by claiming a
   licence the policy does not accept; the string is checked, not the provider's confidence.
2. The short side is under `MIN_SHORT_SIDE` (900). A 800x600 file cannot fill a vertical frame, which
   is how `12-tehri-dam` lost a photograph.
3. There is no credit line. Every licence we accept asks for attribution, and the description writes
   it.
4. There is no `page_url`, so nobody can check later where the image came from.
5. `banned_media` recognises a political figure in the title, description or author, or the
   fingerprint matches. Unchanged from today.

`fetch_photos.py` dispatches on the record's `provider` field, defaulting to `commons`, and records
`provider`, `licence_url` and `credit` in `photos_licences.json` beside the licence it already records.

## What each candidate provider has to prove before it is wired

| provider | the licence it must return | what to check |
| --- | --- | --- |
| The Met (`met`) | `CC0` on open-access objects | the object's `isPublicDomain` flag and the API's licence statement, not the image URL |
| Rijksmuseum (`rijks`) | `Public domain` / `CC0` | the object's rights field, and that the image is the museum's own reproduction |
| Library of Congress (`loc`) | `Public domain` | the item's `rights` field; "no known restrictions" is not the same as public domain and needs the policy's own clause before use |
| National Archives (`nara`) | `Public domain` (US government work) | the item's rights statement, and that the record is the US government's own |
| Indian government open access (`goi`) | `GODL` or the GOI website policy class | the publishing body must be in `content/media/goi_policies.json` as permissive and the policy URL must match the one read there, exactly as the existing GOI class already requires |

A provider that cannot say where its rights come from is not wired. A provider's own claim that an
image is "free" is not a licence string and is refused.

## What this does not change

The licence policy, the political-figure ban, the frame and quality gates, and the credit on screen.
Widening the supply is the point; lowering the bar is not.
