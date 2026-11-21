#!/bin/sh
# Records Voxarc Feed in the iOS Simulator. Does not upload anywhere.
# Document scan is skipped: the VisionKit camera scanner does not run in Simulator.
set -u
ROOT=$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)
cd "$ROOT"
OUT="$ROOT/sim_footage"
rm -rf "$OUT"
mkdir -p "$OUT"
REPORT="$OUT/report.txt"
: > "$REPORT"

note() { printf '%s\n' "$1" | tee -a "$REPORT"; }

pick_udid() {
  python3 - "$1" << 'PY'
import json, subprocess, sys
want = sys.argv[1].lower()
raw = subprocess.check_output(["xcrun", "simctl", "list", "devices", "available", "-j"], text=True)
data = json.loads(raw)
cands = []
for runtime, devs in data.get("devices", {}).items():
    if "iOS" not in runtime:
        continue
    for d in devs:
        if not d.get("isAvailable"):
            continue
        name = d.get("name", "")
        if want in name.lower():
            cands.append((runtime, name, d["udid"]))
cands.sort(reverse=True)
if not cands:
    sys.exit(1)
print(cands[0][2])
print(cands[0][1], file=sys.stderr)
PY
}

boot_one() {
  UDID=$1
  xcrun simctl boot "$UDID" 2>/dev/null || true
  xcrun simctl bootstatus "$UDID" -b
  xcrun simctl status_bar "$UDID" override --time "9:41" --batteryState charged --batteryLevel 100 --cellularMode active --cellularBars 4 --wifiBars 3 || true
}

IPHONE=$(pick_udid "iphone 16 pro" || pick_udid "iphone 15 pro" || pick_udid "iphone") || true
IPAD=$(pick_udid "ipad pro 11" || pick_udid "ipad air 11" || pick_udid "ipad") || true
note "iPhone simulator: ${IPHONE:-missing}"
note "iPad simulator: ${IPAD:-missing}"
if [ -z "${IPHONE:-}" ]; then
  note "FAIL setup: no iPhone simulator runtime is installed"
  exit 1
fi

note "Booting iPhone $IPHONE"
boot_one "$IPHONE"
grant_privacy() {
  # Prompts that would hide the feature are granted up front. The clip still
  # shows the in-app result (calendar confirmation, topic alert, Face ID lock).
  xcrun simctl privacy booted grant calendar io.voxarc.app || true
  xcrun simctl privacy booted grant faceid io.voxarc.app || true
  xcrun simctl privacy booted grant notifications io.voxarc.app || true
}
grant_privacy

note "Building FootageUITests for the simulator"
set +e
xcodebuild build-for-testing \
  -project ios/App/App.xcodeproj \
  -scheme FootageUITests \
  -destination "generic/platform=iOS Simulator" \
  -derivedDataPath "$ROOT/build/sim" \
  CODE_SIGNING_ALLOWED=NO \
  > "$OUT/build.log" 2>&1
BUILD=$?
set -e
if [ "$BUILD" -ne 0 ]; then
  note "FAIL build: xcodebuild build-for-testing exited $BUILD. See sim_footage/build.log"
  tail -n 40 "$OUT/build.log" | tee -a "$REPORT"
  exit 1
fi
note "PASS build"

run_clip() {
  UDID=$1
  NAME=$2
  TEST=$3
  MP4="$OUT/${NAME}.mp4"
  PNG="$OUT/${NAME}.png"
  note "START $NAME"
  xcrun simctl boot "$UDID" >/dev/null 2>&1 || true
  xcrun simctl bootstatus "$UDID" -b >/dev/null 2>&1 || true
  python3 - "$UDID" << 'PY'
import json, subprocess, sys
keep = sys.argv[1]
raw = subprocess.check_output(["xcrun", "simctl", "list", "devices", "booted", "-j"], text=True)
for devs in json.loads(raw).get("devices", {}).values():
    for d in devs:
        udid = d.get("udid")
        if udid and udid != keep:
            subprocess.call(["xcrun", "simctl", "shutdown", udid])
PY
  # One booted simulator so "booted" is this device.
  xcrun simctl status_bar booted override --time "9:41" --batteryState charged --batteryLevel 100 --cellularMode active --cellularBars 4 --wifiBars 3 || true
  if [ "$TEST" = "testColdLaunch" ]; then
    xcrun simctl uninstall booted io.voxarc.app >/dev/null 2>&1 || true
  fi
  grant_privacy
  MATCHER=""
  LOCKER=""
  PUSHER=""
  if [ "$TEST" = "testFaceIDNotes" ]; then
    xcrun simctl biometric booted enroll >/dev/null 2>&1 || true
    xcrun simctl spawn booted notifyutil -p com.apple.BiometricKit.enrollmentChanged >/dev/null 2>&1 || true
  fi
  if [ "$TEST" = "testIPadSplit" ]; then
    xcrun simctl ui booted orientation landscape >/dev/null 2>&1 || xcrun simctl ui "$UDID" orientation landscapeLeft >/dev/null 2>&1 || true
  fi
  # Recording stays on the Mac. The UI test only drives the app.
  xcrun simctl io booted recordVideo --codec=h264 --force "$MP4" >/dev/null 2>&1 &
  REC=$!
  if [ "$TEST" = "testFaceIDNotes" ]; then
    ( while kill -0 "$REC" 2>/dev/null; do
        xcrun simctl biometric booted match >/dev/null 2>&1 || true
        xcrun simctl spawn booted notifyutil -p com.apple.BiometricKit_Sim.fingerTouch.match >/dev/null 2>&1 || true
        xcrun simctl spawn booted notifyutil -p com.apple.BiometricKit_Sim.pearl.match >/dev/null 2>&1 || true
        sleep 2
      done ) &
    MATCHER=$!
  fi
  if [ "$TEST" = "testLiveActivityLockScreen" ]; then
    ( sleep 22
      xcrun simctl spawn booted notifyutil -p com.apple.springboard.lockcomplete >/dev/null 2>&1 || true
      xcrun simctl spawn booted notifyutil -p com.apple.springboard.lockstate >/dev/null 2>&1 || true
      xcrun simctl ui booted lock >/dev/null 2>&1 || true
    ) &
    LOCKER=$!
  fi
  if [ "$TEST" = "testTopicAlertsPrompt" ]; then
    ( sleep 16
      xcrun simctl push booted io.voxarc.app "$ROOT/scripts/footage_alert.apns" >/dev/null 2>&1 || true
    ) &
    PUSHER=$!
  fi
  sleep 1
  set +e
  xcodebuild test-without-building \
    -project ios/App/App.xcodeproj \
    -scheme FootageUITests \
    -destination "id=$UDID" \
    -derivedDataPath "$ROOT/build/sim" \
    -only-testing:"FootageUITests/FootageUITests/$TEST" \
    > "$OUT/${NAME}.log" 2>&1
  CODE=$?
  set -e
  xcrun simctl io booted screenshot "$PNG" >/dev/null 2>&1 || true
  kill -INT "$REC" >/dev/null 2>&1 || true
  wait "$REC" 2>/dev/null || true
  if [ -n "$MATCHER" ]; then
    kill "$MATCHER" >/dev/null 2>&1 || true
    wait "$MATCHER" 2>/dev/null || true
  fi
  if [ -n "$LOCKER" ]; then
    kill "$LOCKER" >/dev/null 2>&1 || true
    wait "$LOCKER" 2>/dev/null || true
  fi
  if [ -n "$PUSHER" ]; then
    wait "$PUSHER" 2>/dev/null || true
  fi
  if [ ! -s "$MP4" ]; then
    note "FAIL $NAME: no video (xcodebuild $CODE)"
    return
  fi
  # simctl already asked for h264. If the file is something else, transcode when ffmpeg exists.
  if command -v ffprobe >/dev/null 2>&1; then
    CODEC=$(ffprobe -v error -select_streams v:0 -show_entries stream=codec_name -of csv=p=0 "$MP4" 2>/dev/null || true)
    if [ "$CODEC" != "h264" ] && command -v ffmpeg >/dev/null 2>&1; then
      ffmpeg -y -i "$MP4" -c:v libx264 -pix_fmt yuv420p -c:a aac "$MP4.h264.mp4" >/dev/null 2>&1 && mv "$MP4.h264.mp4" "$MP4"
    fi
  fi
  DUR="unknown"
  if command -v ffprobe >/dev/null 2>&1; then
    DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$MP4" 2>/dev/null || echo unknown)
  fi
  if [ "$CODE" -eq 0 ]; then
    note "PASS $NAME duration=${DUR}s video=$MP4"
  else
    note "FAIL $NAME xcodebuild=$CODE duration=${DUR}s video=$MP4 (see ${NAME}.log)"
  fi
}

note "Document scan: SKIPPED. VisionKit document camera does not run in the iOS Simulator."

run_clip "$IPHONE" "01_cold_launch" testColdLaunch
run_clip "$IPHONE" "02_dossier_save_note" testDossierSaveAndNote
run_clip "$IPHONE" "03_live_activity" testLiveActivityLockScreen
run_clip "$IPHONE" "04_widget" testHomeScreenWidget
run_clip "$IPHONE" "05_quick_actions" testQuickActions
run_clip "$IPHONE" "06_spotlight" testSpotlightSavedSignal
run_clip "$IPHONE" "07_shortcuts" testShortcutsList
run_clip "$IPHONE" "08_face_id" testFaceIDNotes
run_clip "$IPHONE" "09_calendar" testCalendarReminder
run_clip "$IPHONE" "10_audio_brief" testAudioBriefing
run_clip "$IPHONE" "12_topic_alerts" testTopicAlertsPrompt

if [ -n "${IPAD:-}" ]; then
  note "Booting iPad $IPAD"
  boot_one "$IPAD"
  run_clip "$IPAD" "11_ipad_split" testIPadSplit
else
  note "FAIL 11_ipad_split: no iPad simulator runtime is installed"
fi

note "Done. Videos stay in this build as artifacts and are not committed."
exit 0
