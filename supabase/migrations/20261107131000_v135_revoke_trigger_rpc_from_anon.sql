REVOKE ALL ON FUNCTION public.enforce_social_rate() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.log_social_action() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.report_alert() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.social_rate_ok(text, integer, interval) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.accept_guidelines(text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.accept_guidelines(text) TO authenticated;
REVOKE ALL ON FUNCTION public.delete_my_account() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.delete_my_account() TO authenticated;
