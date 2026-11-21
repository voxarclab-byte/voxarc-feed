# voxarc 1.6.2 on-device features

Apple rejected 1.4.0 (build 18) under Guideline 4.2.2 because the app looked like a website. 1.6.2 keeps the on-device set: topic alerts, offline saved signals and notes, in-app Ask with citations, Lock Screen Live Activity, Siri shortcuts, daily audio briefing, calendar, document scan, Face ID for notes, Spotlight, and iPad split view.

iOS marketing version is 1.6.2. The build number is 32. Android versionCode stays 27.

## Topic alerts in this build

Build 31 failed to archive because the App Store profile "Voxarc Feed AppStore CM" does not include Push Notifications or `aps-environment`. The App ID does not have Push turned on, and there is no APNs key. Build 32 therefore ships without that entitlement.

Topic alerts ask for notification permission only from the Topic alerts switch. The app then uses background fetch and a local notification. It does not call `registerForRemoteNotifications` and it does not tell the user that a remote push will arrive.

The Supabase pieces stay in the repo for a later build, and this app does not depend on them:

- `supabase/migrations/20261121_device_tokens.sql`
- `supabase/functions/notify-topics`

## Saves and private notes

Save, unsave, and private notes are stored on the device with no account. The first sign-in offers one merge into the account, deduped by signal id. Sign-out leaves the on-device copy.

## Later, if Ram enables Push

1. Turn on Push Notifications for the App ID `io.voxarc.app` and regenerate the App Store profile.
2. Create an APNs key and set `APNS_KEY_P8`, `APNS_KEY_ID`, `APNS_TEAM_ID`, `APNS_BUNDLE`, and `APNS_ENV` on the free Supabase project. Do not put the key in the app.
3. Add `aps-environment` back only after that profile includes it.
4. Apply the device token migration and deploy `notify-topics`.

Android FCM is unchanged and still waits on `google-services.json`.
