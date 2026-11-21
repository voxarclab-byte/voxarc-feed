// Deploy: supabase functions deploy notify-topics
// Secrets (Supabase dashboard, never committed):
//   APNS_KEY_P8   contents of the Apple .p8 auth key
//   APNS_KEY_ID   10-character Key ID
//   APNS_TEAM_ID  Apple Team ID
//   APNS_BUNDLE   io.voxarc.app
//   APNS_ENV      sandbox or production
//   FCM_PROJECT_ID and FCM_SERVICE_ACCOUNT (JSON) for Android, optional
// SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are injected by Supabase.
// Until the Apple key exists, the app keeps background fetch and a local notification.

import { pendingAlerts } from "./select.mjs";

const FEED = "https://raw.githubusercontent.com/voxarclab-byte/voxarc-daily-media/main/app/feed.json";

function b64url(bytes: Uint8Array | string): string {
  const raw = typeof bytes === "string" ? new TextEncoder().encode(bytes) : bytes;
  let s = btoa(String.fromCharCode(...raw));
  return s.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

function pemToDer(pem: string): ArrayBuffer {
  const b64 = pem.replace(/-----[^-]+-----/g, "").replace(/\s+/g, "");
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out.buffer;
}

async function es256Jwt(pem: string, header: Record<string, string>, claims: Record<string, unknown>): Promise<string> {
  const key = await crypto.subtle.importKey(
    "pkcs8",
    pemToDer(pem),
    { name: "ECDSA", namedCurve: "P-256" },
    false,
    ["sign"],
  );
  const h = b64url(JSON.stringify(header));
  const c = b64url(JSON.stringify(claims));
  const sig = new Uint8Array(await crypto.subtle.sign(
    { name: "ECDSA", hash: "SHA-256" },
    key,
    new TextEncoder().encode(h + "." + c),
  ));
  return h + "." + c + "." + b64url(sig);
}

async function apnsToken(): Promise<string | null> {
  const pem = Deno.env.get("APNS_KEY_P8");
  const kid = Deno.env.get("APNS_KEY_ID");
  const team = Deno.env.get("APNS_TEAM_ID");
  if (!pem || !kid || !team) return null;
  return es256Jwt(pem, { alg: "ES256", kid: kid }, { iss: team, iat: Math.floor(Date.now() / 1000) });
}

async function rs256Jwt(pem: string, claims: Record<string, unknown>): Promise<string> {
  const key = await crypto.subtle.importKey(
    "pkcs8",
    pemToDer(pem),
    { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const h = b64url(JSON.stringify({ alg: "RS256", typ: "JWT" }));
  const c = b64url(JSON.stringify(claims));
  const sig = new Uint8Array(await crypto.subtle.sign(
    "RSASSA-PKCS1-v1_5",
    key,
    new TextEncoder().encode(h + "." + c),
  ));
  return h + "." + c + "." + b64url(sig);
}

async function fcmAccess(): Promise<{ project: string; token: string } | null> {
  const project = Deno.env.get("FCM_PROJECT_ID");
  const raw = Deno.env.get("FCM_SERVICE_ACCOUNT");
  if (!project || !raw) return null;
  let sa: { client_email?: string; private_key?: string };
  try { sa = JSON.parse(raw); } catch (_e) { return null; }
  if (!sa.client_email || !sa.private_key) return null;
  const now = Math.floor(Date.now() / 1000);
  const assertion = await rs256Jwt(sa.private_key, {
    iss: sa.client_email,
    scope: "https://www.googleapis.com/auth/firebase.messaging",
    aud: "https://oauth2.googleapis.com/token",
    iat: now,
    exp: now + 3600,
  });
  const body = new URLSearchParams({ grant_type: "urn:ietf:params:oauth:grant-type:jwt-bearer", assertion: assertion });
  const res = await fetch("https://oauth2.googleapis.com/token", { method: "POST", headers: { "content-type": "application/x-www-form-urlencoded" }, body: body });
  if (!res.ok) return null;
  const json = await res.json();
  return json.access_token ? { project: project, token: json.access_token } : null;
}

async function rest(path: string, init: RequestInit = {}) {
  const base = Deno.env.get("SUPABASE_URL");
  const key = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  if (!base || !key) throw new Error("supabase service role is not available");
  const res = await fetch(base + path, {
    ...init,
    headers: { apikey: key, Authorization: "Bearer " + key, "content-type": "application/json", ...(init.headers || {}) },
  });
  const text = await res.text();
  if (!res.ok) throw new Error("device store " + res.status);
  return text ? JSON.parse(text) : null;
}

async function sendOne(row: { token: string; platform: string; title: string; signal_id: string }, apns: string | null, fcm: { project: string; token: string } | null) {
  if (row.platform === "android") {
    if (!fcm) return "fcm-not-configured";
    const res = await fetch("https://fcm.googleapis.com/v1/projects/" + encodeURIComponent(fcm.project) + "/messages:send", {
      method: "POST",
      headers: { Authorization: "Bearer " + fcm.token, "content-type": "application/json" },
      body: JSON.stringify({ message: { token: row.token, notification: { title: "Topic alerts", body: row.title }, data: { signalId: row.signal_id } } }),
    });
    return res.ok ? "sent" : "fcm-" + res.status;
  }
  if (!apns) return "apns-not-configured";
  const bundle = Deno.env.get("APNS_BUNDLE") || "io.voxarc.app";
  const host = Deno.env.get("APNS_ENV") === "sandbox" ? "https://api.sandbox.push.apple.com" : "https://api.push.apple.com";
  const res = await fetch(host + "/3/device/" + encodeURIComponent(row.token), {
    method: "POST",
    headers: { authorization: "bearer " + apns, "apns-topic": bundle, "apns-push-type": "alert", "content-type": "application/json" },
    body: JSON.stringify({ aps: { alert: { title: "Topic alerts", body: row.title }, sound: "default" }, signalId: row.signal_id }),
  });
  return res.ok ? "sent" : "apns-" + res.status;
}

Deno.serve(async (req) => {
  if (req.method !== "POST") return new Response("method", { status: 405 });
  const apns = await apnsToken().catch(() => null);
  const fcm = await fcmAccess().catch(() => null);
  if (!apns && !fcm) {
    return Response.json({ ok: false, reason: "APNS_KEY_P8 is not set", fallback: "background-fetch" });
  }
  const feedRes = await fetch(FEED);
  const feed = feedRes.ok ? await feedRes.json() : { items: [] };
  const devices = await rest("/rest/v1/device_tokens?select=device_id,token,platform,topics");
  const sent = await rest("/rest/v1/push_sent?select=device_id,signal_id");
  const jobs = pendingAlerts(feed.items || [], devices || [], sent || []);
  let delivered = 0;
  const skipped: Record<string, number> = {};
  for (const job of jobs) {
    const result = await sendOne(job, apns, fcm).catch(() => "error");
    if (result === "sent") {
      delivered++;
      await rest("/rest/v1/push_sent", { method: "POST", headers: { Prefer: "resolution=ignore-duplicates" }, body: JSON.stringify({ device_id: job.device_id, signal_id: job.signal_id }) });
    } else {
      skipped[result] = (skipped[result] || 0) + 1;
    }
  }
  return Response.json({ ok: true, considered: jobs.length, delivered: delivered, skipped: skipped });
});
