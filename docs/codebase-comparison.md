# Voxarc Feed codebase comparison

Investigation date: 4 December 2026. No application code or build settings were changed. The preview folders in `voxarc-feed-web` were left in place.

## Which file the store builds package

Google Play and iOS binaries are produced from **voxarc-feed**, the Capacitor repo. `capacitor.config.json` sets `webDir` to `www` and has no `server.url`, so `npx cap sync` copies `www/` into the native projects. Codemagic does that copy in the build (`scripts/vendor_capacitor.sh`, then `npx cap sync ios` or `npx cap sync android`). `voxarc-feed-web` has no Capacitor config, no `codemagic.yaml`, and no `android/` or `ios/` tree, so it cannot be the store binary.

The two files named in the request are both on that same UI line, and neither is the file in the latest store tag.

| Tree | `www/js/app.js` or `js/app.js` | What a build of that tree packages |
| --- | --- | --- |
| `voxarc-feed` `main` (`e0e4502`, 28 Oct 2026) | 487 lines, version string `1.0.0`. iOS `MARKETING_VERSION` 1.0.0, Android `versionName` 1.0.0 / `versionCode` 2 | The on-device reader below. `main` is the merge-base of the later store tags, then those tags replaced this file. A build of `main` today would ship this 487-line file. |
| `voxarc-feed-web` `main` `js/app.js`, also the live site | 2,813 lines, version string `1.5.0`. SHA-256 prefix `3777b057532d1853` | The public website. Byte-identical to `voxarc-feed` branch `cursor/light-premium-150-0411` and to `preview-150/js/app.js`. |
| Tag `ios-v1.6.2-32` (`90bb427`, 21 Nov 2026) | 2,992 lines, version string `1.6.2`. SHA-256 prefix `c104632e9be25e84`. Xcode `MARKETING_VERSION` 1.6.2, `CURRENT_PROJECT_VERSION` 32 | The latest iOS build Codemagic is set up to make. Trigger is a tag matching `ios-v*`. Publishing submits to TestFlight. `submit_to_app_store` is commented out. |
| Branch `android/1.6.0-play-vc26` (`8479fd2`) | 2,970 lines, version string `1.6.0`. SHA-256 prefix `1fdb5a2150f181fa`. Android `versionName` 1.6.0 / `versionCode` 26 | The Play-intended Android bundle. `www/js/app.js` is byte-identical to tag `ios-v1.6.0-22` and to `voxarc-feed-web` `preview-160/js/app.js`. The `google_play` upload block in `codemagic.yaml` is commented out, so this repo shows the AAB the Android workflow builds, not a Play Console receipt. |

`www/js/vendor/app.js` in the Capacitor repo is the Capacitor App plugin runtime. The UI is `www/js/app.js`.

### How the shipping file got here

Codemagic iOS builds only on tags. The early tags did not package either of these JavaScript files:

- `ios-v1.0.0`, `ios-v1.0.1`, and `ios-v1.0.2` set `server.url` to `https://voxarc-feed.glide.page` and had no `www/js/app.js`. The WebView loaded that remote page.
- `ios-v1.0.0-b2` (28 Oct 2026, “bundled native reader, no login wall”) is the first tag with a local `www/` and no `server.url`.
- `main` stopped at `e0e4502` the same day (“Harden feed rendering…”). That commit is an ancestor of the later tags: `git merge-base origin/main ios-v1.6.2-32` is `e0e4502`, and `ios-v1.6.2-32` is 80 commits ahead of `main`. Those commits grew `www/js/app.js` from 487 lines to 2,992. They were never merged back to `main`.
- From `ios-v1.3.4` onward the tags package the grown local UI. Web commit messages (“Sync from voxarc-feed …”, “Publish tested voxarc-feed www …”) copy that `www/` out to GitHub Pages. The copy at the site root stopped at 1.5.0.

## What each of the two files contains

Both files open with the comment “bundled native app UI” and share the same skeleton: a Capacitor plugin bridge, on-device Preferences, a bundled `data/feed.json` merged with `https://raw.githubusercontent.com/voxarclab-byte/voxarc-daily-media/main/app/feed.json`, https-only outbound links, pull to refresh, and the iOS `VoxarcNative` hooks for Spotlight and home-screen shortcuts. Every function in the 487-line file still exists in the 2,813-line file. The later file is that reader with the signal desk built on top.

### The 487-line file on `main` (1.0.0)

`www/index.html` is a dark shell (`#0A0A0A`) with four tabs: Feed, Daily Brief, Saved, Settings. The script is `js/app.js` plus the vendored Capacitor plugins.

The reader includes:

- Topic chips for All, Arctic, AI policy, Critical minerals, and Geoeconomics.
- Search, an in-app article with key points and sources, bookmarks, and a Saved / Liked split.
- Like, Dislike, and Amused on each card and in the reader. Those reactions stay on the device (`vx.reactions`).
- A daily-brief tab and an optional local morning notification.
- Settings for text size, refresh, clear saved, clear reading history, and links to `https://voxarclab.io/privacy`, contact, and `hello@voxarc.io`.
- Offline cache, network status, haptics, splash, status bar, and the Android back button.

It has no account, no `js/social.js`, and no 90-day age filter. The header says reading needs no sign-up of any kind.

### The 2,813-line file on the website (1.5.0)

`index.html` on `voxarc-feed-web` is a light desk with a welcome splash. The tab bar is Voxarc, Dashboard, Signals, Watchlist, and Ask. Settings sit behind the bell. The page also loads `js/taxonomy.js`, `js/pdf.js`, `js/social-config.js`, and `js/social.js`.

Beyond the 1.0.0 reader, this file adds:

- A 13-topic catalog, followed-topic desks, Coming soon status taken from the feed, and first-run topic choice stored only on the device.
- Signal cards: impact score, horizon, jurisdiction and industry filters, deadlines, primary-source and trust rows, data cards and charts, and a 90-day freshness window (`maxAgeDays`, noted as the Google Play News rule).
- Dashboard, Signals, and Ask. Ask answers from bundled briefings with numbered citations. It does not call an outside model.
- Watchlist rules, private notes, PDF / brief export, and a market-odds block that stays off unless a harness sets `window.__VX_FLAGS` (`marketOdds` and `marketLinkOut` default to false).
- Optional accounts. The card row is a single Share Signal action. `toggleReact` is still in the file; social behavior lives in `js/social.js`. Default visibility is `STEALTH`. Public comments, citations, and Tracked by are opt-in and described as enforced by server row-level security.
- Legal links aimed at GitHub Pages: `privacy.html` and `community-guidelines.html`. `js/social-config.js` points account deletion at `delete-account.html`. Support mail is `support@voxarc.io`.

The live page `https://voxarclab-byte.github.io/voxarc-feed-web/` serves this 1.5.0 root (checked 4 Dec 2026). Its script tags match the repo root and do not point at a `preview-*` folder.

### What the store tags add on top of the website file

iOS `1.6.2` (2,992 lines) keeps the 1.5.0 desk and adds the welcome gate (`openWelcome`, `showWelcomeGate`, `welcomeSkip`), in-app policy pages (`openInApp`), screen titles, a save mark, a share row, an account gate, and the “top today” block. `www/index.html` on that tag also loads `js/intro.js`, `js/native16.js`, and the push-notifications plugin. The website root does not load those three.

The Play branch / iOS `1.6.0` file (2,970 lines) is the same family with the iPhone-only 1.6.0 pieces omitted. Its commit message is “Android only: hide iPhone-only 1.6.0 features and Apple/Ram developer notes in the on-device screens.” Functions present on iOS 1.6.2 and absent from that Android file: `openInApp`, `closeInApp`, `glanceLine`, `saveMarkHTML`, `shareRowHTML`, `signedIn`. The Android file still has `watchBtn`, `rankByImpact`, and `signalAge`.

`preview-161/js/app.js` is a 2,956-line file whose version string is `1.6.1`. It matches neither store hash above.

## Single source of truth

Use **voxarc-feed `www/` on the release line** as the only UI that store builds package.

- The next iOS tag should be cut from the `ios-v1.6.2-32` line (or a descendant of it), and the next Play AAB from `android/1.6.0-play-vc26` or a descendant that was diffed against that iOS line on purpose. `main` still contains the 28 Oct reader. A tag or Play build taken from `main` would ship the 487-line app and drop the signal desk, Ask, accounts, and the legal URLs the 1.6 apps open.
- Merge that release line back to `main` before any new store build, so the default branch and the binary describe the same product.
- Keep **voxarc-feed-web** as the GitHub Pages host for the public site and for the three store URLs (`privacy.html`, `delete-account.html`, `community-guidelines.html`). Publish the site by copying `www/` from the release tag that should be public. Leave the policy HTML in that repo, because the 1.6 apps and `js/social-config.js` already point at those Pages URLs. Edit the UI in voxarc-feed, then copy it out. The site root is still the 1.5.0 snapshot, one release behind Play and two behind the latest iOS tag.
- Leave the `preview-*` folders where they are. They are frozen copies, and `preview-160/js/app.js` happens to be the Play / iOS 1.6.0 UI. They are not a third source to edit.

## Preview folders in voxarc-feed-web

`preview-150`, `preview-151`, `preview-160`, and `preview-161` are full static copies of the app (HTML, CSS, JS, feed, fonts, images). Nothing in this investigation deleted them.

| Folder | `js/app.js` version string | Lines | Same bytes as |
| --- | --- | --- | --- |
| `preview-150` | 1.5.0 | 2,813 | The live site root and `cursor/light-premium-150-0411`. `preview-150/index.html` is also byte-identical to the root `index.html`. |
| `preview-151` | 1.5.1 | 2,958 | No store tag checked here. |
| `preview-160` | 1.6.0 | 2,970 | `android/1.6.0-play-vc26` and tag `ios-v1.6.0-22`. |
| `preview-161` | 1.6.1 | 2,956 | No store tag checked here. iOS `1.6.2` is a different file. |

They are not linked from the live site or from the store legal pages.

- Live `https://voxarclab-byte.github.io/voxarc-feed-web/` script tags load `js/app.js` at the site root. A search of that HTML for `preview-` found no matches (4 Dec 2026).
- Live `privacy.html`, `delete-account.html`, and `community-guidelines.html` return 200 and contain no `preview-` string. They link to each other, to `https://voxarclab.io/privacy` or `https://voxarclab.io/terms`, and to `mailto:support@voxarc.io`. The 1.6 apps open the Pages copies of the privacy policy and community guidelines. `js/social-config.js` at the site root sets `deleteUrl` to the Pages `delete-account.html`.
- The repo has no Markdown docs and no README. The only `preview-150` URL in the repo is a self-reference inside `preview-150/js/social-config.js` (`webRedirect` back to that folder). `preview-160` and `preview-161` contain a button whose control name is `preview-alert` (“Preview an alert”). That is an in-page control, not a link to these folders.

GitHub Pages publishes the whole repository, so the four folders still answer HTTP 200:

- `https://voxarclab-byte.github.io/voxarc-feed-web/preview-150/`
- `https://voxarclab-byte.github.io/voxarc-feed-web/preview-151/`
- `https://voxarclab-byte.github.io/voxarc-feed-web/preview-160/`
- `https://voxarclab-byte.github.io/voxarc-feed-web/preview-161/`

They are reachable by URL and unlinked from the live shell and the store legal pages. The 11 Nov 2026 commit on `voxarc-feed-web` (“Web 1.5.0: serve the preview build at the site root. Keep preview-150…”) is what copied 1.5.0 to the root and left the folders in the tree.
