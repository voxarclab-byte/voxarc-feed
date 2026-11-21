# voxarc 1.6.2 on-device features

Apple rejected 1.4.0 (build 18) under Guideline 4.2.2 because the app looked like a website. 1.6.2 keeps the on-device set: topic alerts, offline saved signals and notes, in-app Ask with citations, Lock Screen Live Activity, Siri shortcuts, daily audio briefing, calendar, document scan, Face ID for notes, Spotlight, and iPad split view.

iOS marketing version is 1.6.2. The build number is 31 because this build adds the Push Notifications entitlement. Android versionCode stays 27.

## What is built

### Topic alerts
- The Topic alerts switch is the only place that asks for notification permission. Launch does not.
- On iOS the app registers with `@capacitor/push-notifications` and `registerForRemoteNotifications`. `App.entitlements` sets `aps-environment` to `production`.
- The device token is stored with `register_device` (anonymous device id, no account required). Row level security is on. The anon key cannot list tokens.
- `supabase/functions/notify-topics` sends a push for a new High-impact signal in a followed desk. APNs uses the `.p8` key from secrets. Android uses FCM HTTP v1 when those secrets exist.
- If there is no token or no permission, background fetch and a local notification still run.

### Saves and private notes
- Save and unsave, and private notes, are written on this device with no sign-in and no network.
- The first time that device signs in, the app asks once to add those saves and notes to the account. Matches are kept once per signal id. Signing out leaves the on-device copy in place.

## What Ram still has to do

Do not upgrade the Supabase project and do not add a paid add-on. The free tier covers the table and the edge function.

1. In the Apple Developer account, open the App ID `io.voxarc.app` and turn on Push Notifications. Regenerate the App Store provisioning profile so it includes that capability. The entitlement file is already `ios/App/App/App.entitlements` (`aps-environment` = `production`). A development profile needs `development` instead, only for a debug install.
2. In Certificates, Identifiers & Profiles, create a Key with Apple Push Notifications service (APNs) enabled. Download the `.p8` once. Note the 10-character Key ID and the Team ID.
3. Apply `supabase/migrations/20261121_device_tokens.sql` to the existing free project (`kfxtsscskrocuttjsrtw`).
4. Deploy the function: `supabase functions deploy notify-topics`.
5. Set secrets. Do not commit them and do not paste them into the app:
   - `APNS_KEY_P8` = the full `.p8` file contents
   - `APNS_KEY_ID` = the Key ID
   - `APNS_TEAM_ID` = the Team ID
   - `APNS_BUNDLE` = `io.voxarc.app`
   - `APNS_ENV` = `production` for TestFlight and the App Store, or `sandbox` for a development profile
6. Call the function when the feed changes (a scheduled POST is enough). It reads the public feed and sends only new high-impact signals for desks that device follows.
7. Android, still free: create a Firebase project, download `google-services.json` into `android/app/`, then `npx cap sync android`. Set `FCM_PROJECT_ID` and `FCM_SERVICE_ACCOUNT` (the service-account JSON) as Supabase secrets. Until that file exists, Android keeps the local notification.

Nothing else is blocked for calendar, Face ID, document scan, Live Activities, Siri shortcuts, the spoken brief, or Spotlight.
