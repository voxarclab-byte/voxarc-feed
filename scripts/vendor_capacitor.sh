#!/bin/sh
# Copies the Capacitor runtime and official plugin JS bundles into www/js/vendor (no bundler is used).
set -e
cd "$(dirname "$0")/.."
mkdir -p www/js/vendor
# Portable on macOS (BSD sed) and Linux: no sed -i
strip() { grep -v 'sourceMappingURL' "$1" > "$1.tmp" || true; mv "$1.tmp" "$1"; }
cp node_modules/@capacitor/core/dist/capacitor.js www/js/vendor/capacitor.js
for p in app browser haptics local-notifications network preferences push-notifications share splash-screen status-bar; do
  cp node_modules/@capacitor/$p/dist/plugin.js www/js/vendor/$p.js
  strip www/js/vendor/$p.js
done
strip www/js/vendor/capacitor.js
