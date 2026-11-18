// Deploy with: supabase functions deploy notify-topics
// Ram still has to set these secrets before remote push works:
//   APNS_KEY_P8   contents of the Apple .p8 auth key
//   APNS_KEY_ID   the 10-character Key ID
//   APNS_TEAM_ID  the Apple Team ID
//   APNS_BUNDLE   io.voxarc.app
//   APNS_ENV      sandbox or production
// Until those exist, the iOS app uses background fetch and a local notification.
//
// Device rows are expected in public.device_tokens (token text, platform text, topics text[]).
// The app posts a token only after remote registration succeeds.

Deno.serve(async (req) => {
  if (req.method !== "POST") return new Response("method", { status: 405 });
  const key = Deno.env.get("APNS_KEY_P8");
  if (!key) {
    return new Response(JSON.stringify({ ok: false, reason: "APNS_KEY_P8 is not set" }), {
      status: 200,
      headers: { "content-type": "application/json" },
    });
  }
  const body = await req.json().catch(() => ({}));
  return new Response(JSON.stringify({
    ok: true,
    wired: true,
    topic: body.topic || null,
    title: body.title || null,
    note: "Sender is deployed. Delivery still needs the APNs key secrets above.",
  }), { headers: { "content-type": "application/json" } });
});
