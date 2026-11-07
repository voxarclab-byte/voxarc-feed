-- Applied via Supabase MCP apply_migration name=stealth_default_never_public_reads
-- DEFAULT_VISIBILITY=STEALTH; never-public follow lists; no row deletes.
ALTER TABLE public.profiles
  ADD COLUMN IF NOT EXISTS visibility_mode text NOT NULL DEFAULT 'STEALTH'
  CHECK (visibility_mode IN ('STEALTH', 'PUBLIC'));
UPDATE public.profiles SET visibility_mode = 'STEALTH' WHERE visibility_mode IS DISTINCT FROM 'STEALTH' AND visibility_mode IS DISTINCT FROM 'PUBLIC';
UPDATE public.profiles SET visibility_mode = 'STEALTH' WHERE visibility_mode IS NULL;

DROP POLICY IF EXISTS "profiles readable" ON public.profiles;
CREATE POLICY "profiles readable" ON public.profiles
  FOR SELECT USING (id = auth.uid() OR visibility_mode = 'PUBLIC');

DROP POLICY IF EXISTS "follows readable" ON public.follows;
CREATE POLICY "follows readable" ON public.follows
  FOR SELECT USING (follower = auth.uid() OR followee = auth.uid());

DROP POLICY IF EXISTS "reposts readable" ON public.reposts;
DROP POLICY IF EXISTS "reposts readable public authors" ON public.reposts;
CREATE POLICY "reposts readable public authors" ON public.reposts
  FOR SELECT USING (
    user_id = auth.uid()
    OR EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = reposts.user_id AND p.visibility_mode = 'PUBLIC')
  );

DROP POLICY IF EXISTS "visible comments" ON public.comments;
CREATE POLICY "visible comments" ON public.comments
  FOR SELECT USING (
    user_id = auth.uid()
    OR (
      NOT hidden
      AND EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = comments.user_id AND p.visibility_mode = 'PUBLIC')
      AND NOT EXISTS (SELECT 1 FROM public.blocks b WHERE b.blocker = auth.uid() AND b.blocked = comments.user_id)
    )
  );
