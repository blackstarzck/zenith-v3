-- Create table for strategy decision persistence
create table if not exists public.trading_events (
  id bigint generated always as identity primary key,
  run_id text not null,
  event_ts timestamptz not null,
  candle_ts timestamptz not null,
  candle_open double precision not null,
  candle_high double precision not null,
  candle_low double precision not null,
  candle_close double precision not null,
  candle_volume double precision not null,
  state text not null,
  action text not null,
  reason text not null,
  mode text not null,
  equity double precision not null,
  daily_realized_r double precision not null,
  consec_losses integer not null,
  has_position boolean not null,
  has_pending_order boolean not null,
  position jsonb,
  setup jsonb,
  created_at timestamptz not null default now()
);

create index if not exists idx_trading_events_run_id on public.trading_events(run_id);
create index if not exists idx_trading_events_event_ts on public.trading_events(event_ts desc);

-- Grants for API roles
grant usage on schema public to anon, authenticated, service_role;
grant select, insert on table public.trading_events to anon, authenticated, service_role;

-- If RLS is enabled, allow inserts/selects for API roles
alter table public.trading_events enable row level security;

do $$
begin
  create policy trading_events_insert_policy on public.trading_events
  for insert to anon, authenticated
  with check (true);
exception
  when duplicate_object then null;
end $$;

do $$
begin
  create policy trading_events_select_policy on public.trading_events
  for select to anon, authenticated
  using (true);
exception
  when duplicate_object then null;
end $$;
