-- PUBLIC opt-in: followers/following of a PUBLIC profile are readable (STEALTH unchanged).
DROP POLICY IF EXISTS "follows readable" ON public.follows;
CREATE POLICY "follows readable" ON public.follows
  FOR SELECT USING (
    follower = auth.uid()
    OR followee = auth.uid()
    OR EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = follows.followee AND p.visibility_mode = 'PUBLIC')
    OR EXISTS (SELECT 1 FROM public.profiles p WHERE p.id = follows.follower AND p.visibility_mode = 'PUBLIC')
  );
