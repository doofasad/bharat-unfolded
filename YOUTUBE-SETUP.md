# YouTube upload setup: the three secrets

The pipeline uploads through the YouTube Data API from the runner (tools/post_youtube.py). It stays
dormant until three repository secrets exist, and the Apps Script poster stays the live path until then.

We are not creating a new Google Cloud project. The account already has one, **n8n-yt** (id
`n8n-dafasad-yt`) on your own Google account, built for the local n8n YouTube workflow, and it holds an OAuth
client we can reuse. The work is: add one redirect URI, add one client secret, mint one refresh token,
set three repository secrets. All of it in a browser signed in as the account that owns the channel.

The two things that go wrong here are both decided before the token exists: a project left in **Testing**
hands out a refresh token that dies after seven days, and a client that asks for a **broader scope** than
it needs makes the consent screen scarier and verification harder. Step 3 and step 5 exist to stop both.

## What already exists

- Project: **n8n-yt**, id `n8n-dafasad-yt`, on your own Google account.
- Client: **n8n-daf-y-workflow-local**, type Web application, created 20 Oct 2026, status Enabled.
- Client ID: `578935023240-ttdhmfmf54ibtl583tstoiotosp6jl.apps.googleusercontent.com`
- Authorised redirect URIs today: `http://localhost:5678/rest/oauth2-credential/callback` only. That is
  the n8n credential callback. Leave it there.
- One client secret exists and it is the one n8n uses. Google no longer displays existing secrets, the
  console only offers Add secret. Do not disable or delete it.
- No JavaScript origins, no API keys, no service accounts.
- The YouTube Data API v3 was **not enabled** on this project as of 11 Dec 2026: the first real upload
  attempt was refused with `accessNotConfigured` and Google's own message named it. Step 4 is not a
  formality, it is the switch that was off.
- Repository secrets today: GEMINI_API_KEY, GROQ_API_KEY, NOTION_API_KEY, SARVAM_API_KEY,
  SHORTS_DRIVE_TOKEN, SHORTS_DRIVE_URL, TELEGRAM_BOT_TOKEN. None of the three YT_ values are set.

## Step 1: add the Playground redirect URI to the existing client

Google Auth Platform, then **Clients**, then **n8n-daf-y-workflow-local**, then **Authorised redirect
URIs**, then **Add URI**:

```
https://developers.google.com/oauthplayground
```

Save. Google says changes "may take 5 minutes to a few hours to take effect"; in practice it is usually
seconds to a couple of minutes. If step 5 opens Google's **Error 400: redirect_uri_mismatch** page
instead of a consent screen, that is this lag, not a mistake: wait five minutes and press Authorize APIs
again. A trailing slash, or http instead of https, would be a real mistake. The string above is exact.

## Step 2: add a second client secret

Same client page, then **Add secret**. Copy the value immediately: Google shows a secret once and never
again. If it is lost, delete that new secret and add another.

Two facts that make this safe for n8n:

- "Both secrets can be used until you manually disable them", so adding one does not touch the
  connection n8n already has.
- A client can hold **at most two secrets**. If Add secret is refused, one has to be disabled and deleted
  first. Delete a secret you know is unused, never the one n8n runs on.

## Step 3: publishing status, which decides whether the token outlives a week

The Audience page that shows user type and publishing status has not been loading for us (Google's own
error page), so read it from the token instead: the token response in step 6 carries
`refresh_token_expires_in` when the app is in Testing. If that field is there, the token dies seven days
after consent and the daily upload starts failing with `invalid_grant`. Google's wording: "Authorizations
by a test user will expire seven days from the time of consent. If your OAuth client requests an
`offline` access type and receives a refresh token, that token will also expire."

This app has been authorising for n8n since October, which should not be possible on a Testing token, so
it is probably already In production. Prove it from the token response rather than assume it.

If it is Testing, the choice is **Publish app** on the Audience page (this project only; publishing does
not break n8n) or a fresh Personal-mode project. Personal mode cannot be applied to this project: in
Google's words, "existing External or Internal applications cannot be switched to Personal".

## Step 4: YouTube Data API v3

**APIs and Services**, then **Library**, then **YouTube Data API v3**: check the project shows it as
enabled. The n8n workflow very likely enabled it already. An upload against a project without the API
fails with a 403 `accessNotConfigured` that reads like a permission problem.

## Step 5: one scope, and only this one

```
https://www.googleapis.com/auth/youtube.upload
```

This is the smallest scope that can upload a video, and it is the only one the code needs. The uploader
calls a single YouTube endpoint, `videos.insert`, with `part=snippet,status`. It does not read analytics,
comments, playlists, captions or channel settings, and it never deletes anything. Do not grant
`youtube`, `youtube.force-ssl` or `youtubepartner`: they are broader than the work and they make the
consent screen and any later verification harder for no gain.

## Step 6: get the refresh token

1. Open <https://developers.google.com/oauthplayground>.
2. Press the gear icon, tick **Use your own OAuth credentials**, and paste the Client ID and the **new**
   secret from step 2.
3. In **Step 1**, paste the scope from step 5 into "Input your own scopes", press **Authorize APIs**, and
   sign in as the account that owns the channel. If a Brand Account picker appears, choose the account that manages the
   Funda Mentality channel, not his personal account: the wrong pick uploads to the wrong place.
4. In **Step 2**, press **Exchange authorization code for tokens**.
5. Copy the **refresh token** (it starts with `1//`). That value becomes `YT_REFRESH_TOKEN`.

The Playground's own shared credentials are not usable here: "The OAuth Playground will automatically
revoke refresh tokens after 24h. You can avoid this by specifying your own application OAuth
credentials." That is what step 2 is for.

If no refresh token appears at all, this client already has his consent from an earlier run. Re-run with
the consent prompt forced, or remove the app's access at <https://myaccount.google.com/permissions> and
repeat. Do not create a new client: a new client ID invalidates every refresh token already issued to
the old one, n8n's included.

If the consent screen warns that Google has not verified the app, that is expected for your own app in
Testing: Advanced, then "Go to (unsafe)". In production the warning does not appear.

## Step 7: add the three secrets

In the repository: **Settings**, then **Secrets and variables**, then **Actions**, then **New repository
secret**.

| Name | Value |
| --- | --- |
| `YT_CLIENT_ID` | the client ID from "What already exists" |
| `YT_CLIENT_SECRET` | the new client secret from step 2 |
| `YT_REFRESH_TOKEN` | the refresh token from step 6 |

The moment all three exist, `post.py` takes the YouTube path on the next run. Nothing else has to change,
and no code is deployed.

## Step 8: prove it before it matters

**Actions**, then **9-yt-token-check**, then **Run workflow**. It exchanges the refresh token for an
access token and uploads nothing. A weekly run does the same every Monday and messages only if the token
has stopped working.

Read all four lines of its output, not the first one. "token ok" only proves the token still exchanges,
which a Testing-mode token also does right up until the day it dies. The line that distinguishes the two
modes is `refresh token: no Testing expiry returned, so the app is not in Testing`: a project in Testing
always returns `refresh_token_expires_in`, and the check prints it when it appears. The other two lines
name the granted scope and confirm the API is enabled.

## Posting an episode that is already built

If a run built the video and then failed at the poster, do not re-run 0-daily: it would render the same
video again. `.github/workflows/5b-post-artifact.yml` takes the `final.mp4` out of the artifact an earlier
run uploaded, posts it through the same `tools/post.py`, records the queue row and commits only
`content/`. Inputs: the episode folder, the run id that owns the artifact, the artifact name
(`final-<episode-slug>`), and `post=yes`. The video is fetched into the runner's temp directory and never
enters the repository.

## When it stops working

| What you see | What it means | What to do |
| --- | --- | --- |
| `invalid_grant` after about a week | the project is in Testing | step 3: publish the app, or start over in Personal mode |
| `redirect_uri_mismatch` in the Playground | the redirect URI has not propagated, or has a typo | wait five minutes; check https and no trailing slash (step 1) |
| `client_user_mismatch` | a Personal mode app was authorised by a different Google account than the one that created it | authorise with the creating account only |
| `access_denied`, or an unverified-app screen you cannot pass | External project still in Testing | publish the app, then accept the warning |
| `403 quotaExceeded` | the daily API quota | an upload costs 1600 units of 10,000, so a daily Short is far below it; this means something else is calling the API |
| `403 accessNotConfigured` | the API is not enabled on the project | step 4; Google's message carries the exact enable link |
| `401 invalid_client` | the secret in `YT_CLIENT_SECRET` was disabled or deleted | add a new secret (step 2) and replace the value |

## Rotating the token

Repeat step 6 with the same client and replace only `YT_REFRESH_TOKEN`. The client ID and secret do not
change. Reauthorising is also what you do if access is ever revoked by accident.
