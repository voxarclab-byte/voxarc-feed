# voxarc 1.6.0 on-device features

Apple rejected 1.4.0 (build 18) under Guideline 4.2.2. This build adds features that run on the phone, not in a browser.

## What Ram still has to add

Remote push does not send until these exist. The app already registers, stores nothing off-device until registration succeeds, and falls back to a background refresh plus a local notification.

1. Apple Push Notifications key (`.p8`), its Key ID, and the Team ID. Add the Push Notifications capability to the App ID `io.voxarc.app` and regenerate the provisioning profile. Then set `aps-environment` on the app. The code calls `registerForRemoteNotifications` and explains the missing key in the Topic alerts screen.
2. Deploy `supabase/functions/notify-topics` and set secrets `APNS_KEY_P8`, `APNS_KEY_ID`, `APNS_TEAM_ID`, `APNS_BUNDLE` (`io.voxarc.app`), `APNS_ENV` (`sandbox` or `production`).
3. A `device_tokens` table: `token text`, `platform text`, `topics text[]`, `user_id uuid null`.
4. Android Firebase: `google-services.json` and an FCM server key. Until then Android uses the local notification for the same high-impact alert.

Nothing else is blocked. Calendar, Face ID, document scan, Live Activities, Siri shortcuts, spoken brief, and Spotlight use system frameworks already compiled into the project.
