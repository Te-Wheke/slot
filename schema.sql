-- PostgreSQL-oriented baseline schema.
-- The game ledger is append-only. The operator owns custody and balance authority.

create table if not exists game_sessions (
  session_id text primary key,
  operator_id text not null,
  player_id text not null,
  jurisdiction_code text not null,
  status text not null,
  opened_at timestamptz not null,
  closed_at timestamptz null,
  risk_level text not null default 'low'
);

create table if not exists ledger_events (
  ledger_seq bigint generated always as identity primary key,
  event_id text not null unique,
  session_id text not null,
  round_id text null,
  event_type text not null,
  authority text not null,
  operator_id text not null,
  jurisdiction_code text not null,
  version text not null,
  payload jsonb not null,
  hash_prev text not null,
  hash_self text not null,
  signature text not null,
  occurred_at timestamptz not null
);

create index if not exists idx_ledger_events_session on ledger_events(session_id, ledger_seq);
create index if not exists idx_ledger_events_round on ledger_events(round_id);
create index if not exists idx_ledger_events_type on ledger_events(event_type);

create table if not exists rng_commitments (
  commitment_id text primary key,
  game_version text not null,
  server_seed_hash text not null,
  client_seed text not null,
  nonce_start bigint not null,
  revealed_seed text null,
  revealed_at timestamptz null,
  created_at timestamptz not null
);

create table if not exists jackpot_pools (
  pool_id text primary key,
  operator_id text not null,
  currency_code text not null,
  contribution_rate numeric(6,4) not null,
  balance numeric(24,8) not null,
  trigger_rule_version text not null,
  updated_at timestamptz not null
);

create table if not exists tournament_state (
  tournament_id text primary key,
  operator_id text not null,
  status text not null,
  entry_fee numeric(24,8) not null,
  scoring_rule_version text not null,
  updated_at timestamptz not null
);

create table if not exists reward_accounts (
  reward_account_id text primary key,
  player_id text not null,
  operator_id text not null,
  reward_type text not null,
  balance numeric(24,8) not null,
  updated_at timestamptz not null
);

create table if not exists compliance_events (
  compliance_event_id text primary key,
  session_id text not null,
  operator_id text not null,
  jurisdiction_code text not null,
  event_type text not null,
  reason_code text not null,
  payload jsonb not null,
  occurred_at timestamptz not null
);

create table if not exists audit_bundles (
  bundle_id text primary key,
  session_id text not null,
  hash_root text not null,
  payload_location text not null,
  signed_by text not null,
  signed_at timestamptz not null
);

create table if not exists operator_settlements (
  settlement_id text primary key,
  session_id text not null,
  round_id text null,
  operator_player_ref text not null,
  amount numeric(24,8) not null,
  currency_code text not null,
  status text not null,
  acknowledged_at timestamptz not null
);

