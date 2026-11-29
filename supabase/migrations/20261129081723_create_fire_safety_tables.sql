/*
# Fire Safety Dashboard — Schema for alerts, audit log, and staff

## Purpose
Persistent storage for the Greenwood Secondary School Fire Safety Dashboard.
Live sensor data stays in the in-process simulator (ephemeral), but alerts,
acknowledgement audit trail, and staff accounts are persisted here so they
survive page refreshes and provide a credible audit history.

## New Tables

1. `staff` — authorized operators who can log in (not Supabase auth.users;
   a lightweight table for the school-project login flow).
   - `id` (uuid, PK)
   - `username` (text, unique, not null)
   - `password_hash` (text, not null) — SHA-256 hash of password
   - `display_name` (text)
   - `role` (text, default 'operator') — 'operator' or 'admin'
   - `active` (boolean, default true)
   - `created_at` (timestamptz, default now())

2. `alerts` — every alert raised by the detection engine.
   - `id` (uuid, PK)
   - `alert_id` (text, unique) — composite key from simulator (e.g. "Z03-1795940143")
   - `zone_id` (text, not null)
   - `zone_name` (text)
   - `level` (text, not null) — 'warning' | 'critical' | 'fault'
   - `reason` (text) — human-readable reasoning trace
   - `readings` (jsonb) — sensor values at trigger time
   - `triggered_at` (timestamptz, not null)
   - `acknowledged` (boolean, default false)
   - `acknowledged_by` (text)
   - `acknowledged_at` (timestamptz)
   - `cleared` (boolean, default false)
   - `cleared_at` (timestamptz)
   - `created_at` (timestamptz, default now())

3. `audit_log` — every operator action (acknowledge, silence, trigger scenario, etc.)
   - `id` (uuid, PK)
   - `action` (text, not null) — e.g. 'acknowledge', 'silence_alarm', 'trigger_scenario', 'force_clear', 'login', 'logout'
   - `zone_id` (text)
   - `alert_id` (text)
   - `username` (text)
   - `details` (jsonb)
   - `created_at` (timestamptz, default now())

## Security
- RLS enabled on all three tables.
- This app has a login screen (Staff Login), but also supports a Demo Mode
  that runs as anon. Policies are scoped to `anon, authenticated` so the
  demo mode can still read/write alerts and audit entries.
- `staff` table: SELECT only (for login checks). No public writes — staff
  are managed via the service role or SQL, not the frontend.
- `alerts` and `audit_log`: full CRUD to anon + authenticated (the app
  writes alerts as they fire and logs every operator action).
- Grants are scoped to the minimum verbs each role needs.

## Notes
1. A default admin staff member is NOT seeded here — the app creates the
   first staff record via the service role on first run if none exists.
2. `password_hash` stores SHA-256 hex digests — adequate for a university
   project. Production would use bcrypt/argon2.
3. The `alert_id` column has a unique constraint to prevent duplicate
   inserts when the simulator re-syncs on page refresh.
*/
CREATE TABLE IF NOT EXISTS staff (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  username text UNIQUE NOT NULL,
  password_hash text NOT NULL,
  display_name text,
  role text NOT NULL DEFAULT 'operator',
  active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS alerts (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  alert_id text UNIQUE NOT NULL,
  zone_id text NOT NULL,
  zone_name text,
  level text NOT NULL,
  reason text,
  readings jsonb,
  triggered_at timestamptz NOT NULL,
  acknowledged boolean NOT NULL DEFAULT false,
  acknowledged_by text,
  acknowledged_at timestamptz,
  cleared boolean NOT NULL DEFAULT false,
  cleared_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit_log (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  action text NOT NULL,
  zone_id text,
  alert_id text,
  username text,
  details jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_alerts_zone_id ON alerts (zone_id);
CREATE INDEX IF NOT EXISTS idx_alerts_triggered_at ON alerts (triggered_at DESC);
CREATE INDEX IF NOT EXISTS idx_alerts_level ON alerts (level);
CREATE INDEX IF NOT EXISTS idx_audit_log_created_at ON audit_log (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_log_username ON audit_log (username);

-- Enable RLS on all tables
ALTER TABLE staff ENABLE ROW LEVEL SECURITY;
ALTER TABLE alerts ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;

-- ── staff: SELECT only for anon + authenticated (login checks) ──────────────
GRANT SELECT ON staff TO anon, authenticated;

DROP POLICY IF EXISTS "read_staff" ON staff;
CREATE POLICY "read_staff"
ON staff FOR SELECT
TO anon, authenticated USING (true);

-- ── alerts: full CRUD for anon + authenticated ──────────────────────────────
GRANT SELECT, INSERT, UPDATE ON alerts TO anon, authenticated;

DROP POLICY IF EXISTS "select_alerts" ON alerts;
CREATE POLICY "select_alerts"
ON alerts FOR SELECT
TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "insert_alerts" ON alerts;
CREATE POLICY "insert_alerts"
ON alerts FOR INSERT
TO anon, authenticated WITH CHECK (true);

DROP POLICY IF EXISTS "update_alerts" ON alerts;
CREATE POLICY "update_alerts"
ON alerts FOR UPDATE
TO anon, authenticated USING (true) WITH CHECK (true);

-- ── audit_log: SELECT + INSERT for anon + authenticated ─────────────────────
GRANT SELECT, INSERT ON audit_log TO anon, authenticated;

DROP POLICY IF EXISTS "select_audit_log" ON audit_log;
CREATE POLICY "select_audit_log"
ON audit_log FOR SELECT
TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "insert_audit_log" ON audit_log;
CREATE POLICY "insert_audit_log"
ON audit_log FOR INSERT
TO anon, authenticated WITH CHECK (true);
