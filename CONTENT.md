# Voxarc Feed content

The app is a bundled, native Capacitor app. The UI lives in `www/` (no remote web page is loaded).

- `www/data/feed.json` holds the Voxarc Lab briefings shipped with the app. Rebuild it from the
  Voxarc Lab daily content pipeline with `python3 scripts/build_content.py /workspace/voxarc/daily /workspace/voxarc/specs`.
- On launch, resume, reconnect and pull-to-refresh the app also tries `https://voxarclab.io/app/feed.json`
  (same JSON format). If that file is missing or invalid, the app keeps using its bundled and cached content.
  Hosting that file on voxarclab.io lets new briefings reach users without an app update.
- Reading needs no account. The optional Voxarc Lab account (sign-in, profile, delete account) opens in the
  in-app browser from Settings.
