// Voxarc Feed 1.2.1: emails support@voxarc.io the moment a report is filed.
// Called by the on_report_alert DB trigger (pg_net). SMTP settings live in Supabase Vault (smtp_host, smtp_user, smtp_pass).
import { SMTPClient } from "https://deno.land/x/denomailer@1.6.0/mod.ts";
const URL_ = Deno.env.get("SUPABASE_URL")!, SR = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
async function rpc(fn: string, args: Record<string, unknown>) {
  const r = await fetch(`${URL_}/rest/v1/rpc/${fn}`, { method: "POST", headers: { apikey: SR, Authorization: `Bearer ${SR}`, "Content-Type": "application/json" }, body: JSON.stringify(args) });
  return r.ok ? r.json() : null;
}
Deno.serve(async (req) => {
  const key = await rpc("alert_secret", { n: "report_alert_key" });
  if (!key || req.headers.get("x-alert-key") !== key) return new Response("forbidden", { status: 403 });
  const r = await req.json();
  const [host, user, pass] = await Promise.all(["smtp_host", "smtp_user", "smtp_pass"].map((n) => rpc("alert_secret", { n })));
  if (!user || !pass) return new Response(JSON.stringify({ sent: false, why: "smtp not configured" }), { status: 202 });
  const c = new SMTPClient({ connection: { hostname: host || "mail.voxarc.io", port: 465, tls: true, auth: { username: user, password: pass } } });
  await c.send({ from: user, to: "support@voxarc.io", subject: `[Voxarc Feed] New ${r.target_type} report #${r.id}`,
    content: `A ${r.target_type} was reported in Voxarc Feed.\n\nReport ID: ${r.id}\nTarget: ${r.target_type} ${r.target_id}\nReason: ${r.reason || "(none)"}\nFiled: ${r.created_at}\n\n${r.target_type === "comment" ? "The comment is already hidden for everyone pending review. To restore it, set hidden=false in the comments table.\n" : ""}Review within 24 hours in Supabase > Table editor > reports.` });
  await c.close();
  await rpc("mark_alerted", { rid: r.id });
  return new Response(JSON.stringify({ sent: true }), { headers: { "Content-Type": "application/json" } });
});
