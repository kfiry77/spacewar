-- Run once in the Supabase SQL Editor, after player_saves.sql.
-- Shares only display names and high scores with signed-in players.
-- Account IDs, emails, coins, and upgrades stay private.

create or replace function public.top_player_scores()
returns table (display_name text, high_score bigint, is_me boolean)
language sql
stable
security definer
set search_path = ''
as $$
  select s.display_name, s.high_score, s.user_id = (select auth.uid())
  from public.player_saves s
  where s.high_score > 0 and s.display_name <> ''
  order by s.high_score desc, s.display_name
  limit 10;
$$;

revoke all on function public.top_player_scores() from public, anon;
grant execute on function public.top_player_scores() to authenticated;
