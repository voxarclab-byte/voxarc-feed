# Voxarc Feed 1.2.0: accounts and social setup (owner steps)

Backend: **Supabase** (free tier: Auth with Google and email, Postgres, row level security). Chosen over Firebase because
the app is a Capacitor web app: Supabase works over plain HTTPS from the same JS file on Android and the web, with no
native SDK, no google-services.json and no extra Gradle plugins. Until the config is filled in, the app runs social
features in on-device demo mode (nothing leaves the device).

## Steps only the owner can do (console sign-ins)
1. Sign in at https://supabase.com with the Voxarc Lab account, create project `voxarc-feed` (free plan, region close to Toronto).
2. SQL editor: paste and run `supabase/schema.sql`.
3. Authentication > Providers > Email: on (keep "Confirm email" on).
4. Google Cloud Console (project for io.voxarc.app): APIs and Services > Credentials > Create OAuth client ID, type **Web application**.
   Authorized redirect URI: `https://<project-ref>.supabase.co/auth/v1/callback`. Configure the OAuth consent screen
   (app name Voxarc Feed, support email support@voxarc.io, privacy https://voxarclab.io/privacy).
   Paste the client ID and secret into Supabase > Authentication > Providers > Google.
5. Supabase > Authentication > URL Configuration > Redirect URLs, add:
   `io.voxarc.app://auth-callback` and `https://voxarclab-byte.github.io/voxarc-feed-web/`.
   Site URL: `https://voxarclab-byte.github.io/voxarc-feed-web/`.
6. Supabase > Project Settings > API: copy the Project URL and the `anon` public key into
   `www/js/social-config.js` (app) and `js/social-config.js` (web app). The anon key is safe to ship; RLS protects data.
7. Moderation: review rows in the `reports` table (Table editor) at least daily; to restore a comment set `hidden=false`,
   to remove an account delete it under Authentication > Users. Optional: a database webhook on `reports` that emails support@voxarc.io.
8. Google Play Console (for the 1.2.0 release only, after 1.1.1 is out of review): Data safety form now declares
   name, email, user IDs, photos (avatar URL) and user content (comments), collected for app functionality and account management,
   deletable by the user; App content > Account deletion: URL `https://voxarclab-byte.github.io/voxarc-feed-web/delete-account.html`.
   Update the Privacy Policy at voxarclab.io/privacy to cover accounts and comments.

## What is in the code
- `www/js/social.js`: Supabase REST client, demo backend, sign in (Google OAuth via browser redirect, email and password),
  profiles, follow, followers and following lists, comments on each signal detail, report, block, account deletion,
  reaction/save/repost sync.
- `android/app/src/main/AndroidManifest.xml`: `io.voxarc.app://auth-callback` deep link for the Google return.
- Web app: same files plus `delete-account.html`.
