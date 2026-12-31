-- Run once in the Supabase SQL Editor.
-- Each signed-in Google player can read and write only their own save row.

create table if not exists public.player_saves (
  user_id uuid primary key default auth.uid() references auth.users (id) on delete cascade,
  display_name text not null default '' check (char_length(display_name) <= 24),
  high_score bigint not null default 0 check (high_score >= 0),
  coins bigint not null default 0 check (coins >= 0),
  last_score bigint not null default 0 check (last_score >= 0),
  next_run_power_shots integer not null default 0 check (next_run_power_shots >= 0),
  next_run_shield_charges integer not null default 0 check (next_run_shield_charges >= 0),
  next_run_triple_charges integer not null default 0 check (next_run_triple_charges >= 0),
  bonus_ammo_upgrade_level smallint not null default 0 check (bonus_ammo_upgrade_level between 0 and 3),
  bonus_hp_upgrade_level smallint not null default 0 check (bonus_hp_upgrade_level between 0 and 3),
  bonus_score_upgrade_level smallint not null default 0 check (bonus_score_upgrade_level between 0 and 3),
  power_shot_upgrade_level smallint not null default 0 check (power_shot_upgrade_level between 0 and 3),
  shield_upgrade_level smallint not null default 0 check (shield_upgrade_level between 0 and 3),
  updated_at timestamptz not null default now()
);

create or replace function public.touch_player_saves_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists player_saves_updated_at on public.player_saves;
create trigger player_saves_updated_at
before update on public.player_saves
for each row execute function public.touch_player_saves_updated_at();

alter table public.player_saves enable row level security;

revoke all on public.player_saves from anon, authenticated;
grant select, insert, update on public.player_saves to authenticated;

drop policy if exists "Players read their own save" on public.player_saves;
create policy "Players read their own save"
on public.player_saves for select
to authenticated
using ((select auth.uid()) = user_id);

drop policy if exists "Players create their own save" on public.player_saves;
create policy "Players create their own save"
on public.player_saves for insert
to authenticated
with check ((select auth.uid()) = user_id);

drop policy if exists "Players update their own save" on public.player_saves;
create policy "Players update their own save"
on public.player_saves for update
to authenticated
using ((select auth.uid()) = user_id)
with check ((select auth.uid()) = user_id);
