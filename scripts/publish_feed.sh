#!/bin/sh
# Publishes www/data/feed.json to the public Voxarc Lab media repo so installed apps pick up new briefings
# (https://raw.githubusercontent.com/voxarclab-byte/voxarc-daily-media/main/app/feed.json).
# Run after exporting the latest sent posts to content/linkedin_posts.json and running build_content.py.
set -e
cd "$(dirname "$0")/.."
TMP=$(mktemp -d)
gh repo clone voxarclab-byte/voxarc-daily-media "$TMP/m" -- -q --depth 1
mkdir -p "$TMP/m/app" && cp www/data/feed.json "$TMP/m/app/feed.json"
cd "$TMP/m" && git add app/feed.json && git commit -q -m "Voxarc Feed content update $(date +%F)" && git push -q origin HEAD
echo "published"
