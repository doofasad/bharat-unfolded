# YouTube upload setup: the three secrets

The pipeline uploads through the YouTube Data API from the runner (tools/post_youtube.py). It stays
dormant until three repository secrets exist, and the Apps Script poster stays the live path until
then. This is the one-time setup: about ten minutes, all in a browser, no terminal.

The two things that go wrong here are both decided at the start: a project left in **Testing** hands out
a refresh token that dies after seven days, and a client that asks for a **broader scope** than it needs
makes the consent screen scarier and verification harder. Step 1 and step 4 exist to stop both.

## Before you start

- Use the Google account that owns or manages the **Funda Mentality** channel. If the channel belongs
  to a Brand Account, choose that account in the picker when you sign in during step 5. Authorising with
  the wrong account produces a token that uploads to the wrong place, or nothing.
- You will create: a Google Cloud project, one OAuth client, one refresh token, and three GitHub secrets.

## Step 1: create the project in Personal mode, not in Testing

1. Open the Google Cloud Console and go to **Google Auth Platform** (the console search box finds it as
   "Google Auth Platform", formerly "OAuth consent screen").
2. Choose the **Personal mode** onboarding page and follow it through. It creates the project and the
   OAuth client in one flow.
3. When it asks for an application type, choose **Web application** (step 3 explains why).

Personal mode is built for exactly this case. In Google's own words, a Personal mode app:

- "limit[s] authorization requests exclusively to the single Google Account that created the
  application", so nobody else can use it;
- "do[es] not require OAuth app verification, are not subject to the OAuth user cap or 7-day test user
  token expiration, and do not display the unverified app screen".

Two things to know before you pick it. It is a **one-time choice**: a project set to Personal cannot be
switched to External or Internal later, and an existing External project cannot be switched to Personal.
And it only ever works for the one account that created it, which is what we want here.

**If your console does not offer Personal mode**, take the other route and do not stop in Testing:

1. Create the project and configure the OAuth consent screen with user type **External**.
2. After creating the client, go to **Audience** and press **Publish app**, so the publishing status
   reads **In production**. Accept the unverified-app warning when you authorise in step 5.

Leaving it in **Testing** is the failure everyone hits. Google's help page for the Audience settings
says it plainly: "Authorizations by a test user will expire seven days from the time of consent. If your
OAuth client requests an `offline` access type and receives a refresh token, that token will also
expire." The pipeline would post for a week and then stop with `invalid_grant`.

## Step 2: enable the YouTube Data API v3

**APIs and Services → Library → YouTube Data API v3 → Enable.** Personal mode onboarding may have done
this already; check, because an upload against a project without the API enabled fails with a 403 that
reads like a permission problem.

## Step 3: the OAuth client

Application type **Web application**. Under **Authorised redirect URIs** add exactly:

```
https://developers.google.com/oauthplayground
```

That is the address Google's OAuth Playground comes back to in step 5. A Desktop client has no redirect
URI field to add it to, which is why this is a web client.

Copy the **Client ID** and **Client secret**. The secret is shown once; if you close the dialog without
it, create a new client.

## Step 4: one scope, and only this one

```
https://www.googleapis.com/auth/youtube.upload
```

This is the smallest scope that can upload a video, and it is the only one the code needs. The uploader
calls a single YouTube endpoint, `videos.insert`, with `part=snippet,status`. It does not read analytics,
comments, playlists, captions or channel settings, and it never deletes anything. Do not grant
`youtube`, `youtube.force-ssl` or `youtubepartner`: they are broader than the work and they make the
consent screen and any later verification harder for no gain.

## Step 5: get the refresh token

1. Open <https://developers.google.com/oauthplayground>.
2. Press the gear icon, tick **Use your own OAuth credentials**, and paste the Client ID and Client
   secret from step 3.
3. In **Step 1**, paste the scope from step 4 into the "Input your own scopes" box, press **Authorize
   APIs**, and sign in with the account that manages the channel. Choose the **Brand Account** if the
   picker offers it.
4. In **Step 2**, press **Exchange authorization code for tokens**.
5. Copy the **refresh token** (it starts with `1//`). This is the value that becomes `YT_REFRESH_TOKEN`.

If no refresh token appears, the app already has your consent from an earlier attempt: remove its access
at <https://myaccount.google.com/permissions> and repeat step 5.

## Step 6: add the three secrets

In the repository: **Settings → Secrets and variables → Actions → New repository secret**.

| Name | Value |
| --- | --- |
| `YT_CLIENT_ID` | the client ID from step 3 |
| `YT_CLIENT_SECRET` | the client secret from step 3 |
| `YT_REFRESH_TOKEN` | the refresh token from step 5 |

The moment all three exist, `post.py` takes the YouTube path on the next run. Nothing else has to change,
and no code is deployed.

## Step 7: prove it before it matters

**Actions → 9-yt-token-check → Run workflow.** It exchanges the refresh token for an access token and
uploads nothing. Green means the credentials work. A weekly run does the same every Monday and messages
only if the token has stopped working.

## When it stops working

| What you see | What it means | What to do |
| --- | --- | --- |
| `invalid_grant` after about a week | the project is in Testing | step 1, second route: publish the app to production, or start over in Personal mode |
| `client_user_mismatch` | a Personal mode app was authorised by a different Google account than the one that created it | authorise with the creating account only |
| `access_denied`, or an unverified-app screen you cannot pass | External project still in Testing | publish the app, then accept the warning |
| `403 quotaExceeded` | the daily API quota | an upload costs 1600 units of 10,000, so a daily Short is far below it; this means something else is calling the API |
| `403 accessNotConfigured` | the API is not enabled on the project | step 2 |

## Rotating the token

Repeat step 5 with the same client and replace only `YT_REFRESH_TOKEN`. The client ID and secret do not
change. Reauthorising is also what you do if access is ever revoked by accident.
