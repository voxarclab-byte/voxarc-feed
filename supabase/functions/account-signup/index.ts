// Voxarc Feed 1.4.0: create an email + password account.
// The built-in Supabase mailer only delivers to project team addresses, so the confirmation email never reaches the public.
// This function creates the account already confirmed, after a server-side name filter and a 20-per-hour-per-IP limit.
// The Community Guidelines must be accepted (accept: true); the acceptance time is stored on the profile.
const URL_ = Deno.env.get("SUPABASE_URL")!, SR = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const CORS = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type", "Access-Control-Allow-Methods": "POST, OPTIONS" };
const out = (status: number, body: Record<string, unknown>) => new Response(JSON.stringify(body), { status, headers: { ...CORS, "Content-Type": "application/json" } });
Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "POST") return out(405, { error: "method" });
  let b: any; try { b = await req.json(); } catch { return out(400, { error: "bad_request", message: "Bad request" }); }
  const email = String(b.email || "").trim().toLowerCase(), password = String(b.password || ""), name = String(b.name || "").trim().slice(0, 60);
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email) || email.length > 254) return out(400, { error: "email", message: "Enter a valid email address" });
  if (password.length < 8 || password.length > 72) return out(400, { error: "password", message: "Use a password of 8 to 72 characters" });
  if (b.accept !== true) return out(400, { error: "guidelines", message: "Agree to the Community Guidelines to create an account" });
  const ip = (req.headers.get("x-forwarded-for") || "").split(",")[0].trim() || "unknown";
  const h = { apikey: SR, Authorization: `Bearer ${SR}`, "Content-Type": "application/json" };
  const g = await fetch(`${URL_}/rest/v1/rpc/vx_signup_gate`, { method: "POST", headers: h, body: JSON.stringify({ p_ip: ip, p_name: name }) });
  const gate = g.ok ? await g.json() : "error";
  if (gate === "content_filter") return out(400, { error: "content_filter", message: "That name breaks the Community Guidelines" });
  if (gate === "rate_limit") return out(429, { error: "rate_limit", message: "Too many new accounts from this network. Try again in an hour." });
  if (gate !== "ok") return out(500, { error: "gate", message: "Could not create the account. Try again." });
  const r = await fetch(`${URL_}/auth/v1/admin/users`, { method: "POST", headers: h, body: JSON.stringify({ email, password, email_confirm: true, user_metadata: { name: name || email.split("@")[0], guidelines_accepted: new Date().toISOString() } }) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) {
    const msg = String(j.msg || j.message || j.error_description || "");
    if (r.status === 422 || /already|exists|registered/i.test(msg)) return out(409, { error: "exists", message: "An account with this email already exists. Sign in instead." });
    if (/password/i.test(msg)) return out(400, { error: "password", message: msg });
    return out(500, { error: "create", message: "Could not create the account. Try again." });
  }
  return out(200, { ok: true, id: j.id });
});
