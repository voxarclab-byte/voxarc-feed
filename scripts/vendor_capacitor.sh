#!/bin/sh
# Copies the Capacitor runtime and official plugin JS bundles into www/js/vendor (no bundler is used).
set -e
cd "$(dirname "$0")/.."
mkdir -p www/js/vendor
cp node_modules/@capacitor/core/dist/capacitor.js www/js/vendor/capacitor.js
for p in app browser haptics local-notifications network preferences share splash-screen status-bar; do
  cp node_modules/@capacitor/$p/dist/plugin.js www/js/vendor/$p.js
  sed -i '/sourceMappingURL/d' www/js/vendor/$p.js
done
sed -i '/sourceMappingURL/d' www/js/vendor/capacitor.js
