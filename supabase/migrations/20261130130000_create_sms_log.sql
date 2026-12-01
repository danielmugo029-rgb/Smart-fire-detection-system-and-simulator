/*
# SMS send log — anti-spam, dedup, and quota control

## Why

Critical-alert SMS must not spam admins (carrier spam flagging) and must not
silently drain the Africa's Talking credit balance. This table records every
send attempt so the app can enforce:

* **Idempotency** — one text per alert per recipient, guaranteed by a unique
  index, so page refreshes / new sessions / restarts never re-send.
* **Cooldown** — a minimum gap between texts to the same recipient.
* **Daily cap** — a ceiling on texts per recipient per UTC day.
* **Manual reset** — a 'reset' row restarts the recipient's quota window, so an
  admin can zero the counter right before a presentation.

## Rows

* `status`: 'sent' | 'failed' | 'throttled' | 'capped' | 'reset'
* `kind`:   'alert' | 'test' | 'telegram' | 'reset'
* A 'reset' row (alert_id null) marks a fresh quota window.

## Notes

- Demo Mode runs as anon, so anon + authenticated get SELECT/INSERT like the
  audit_log table. The app is the only writer.
*/
CREATE TABLE IF NOT EXISTS public.sms_log (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  alert_id text,
  recipient text NOT NULL,
  kind text NOT NULL DEFAULT 'alert',
  status text NOT NULL,
  detail text,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- One row per (alert, recipient): the mechanism that stops duplicate texts.
CREATE UNIQUE INDEX IF NOT EXISTS sms_log_alert_recipient_uniq
  ON public.sms_log (alert_id, recipient) WHERE alert_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS sms_log_recipient_created_idx
  ON public.sms_log (recipient, created_at DESC);

ALTER TABLE public.sms_log ENABLE ROW LEVEL SECURITY;

GRANT SELECT, INSERT ON public.sms_log TO anon, authenticated;

DROP POLICY IF EXISTS "select_sms_log" ON public.sms_log;
CREATE POLICY "select_sms_log"
ON public.sms_log FOR SELECT
TO anon, authenticated USING (true);

DROP POLICY IF EXISTS "insert_sms_log" ON public.sms_log;
CREATE POLICY "insert_sms_log"
ON public.sms_log FOR INSERT
TO anon, authenticated WITH CHECK (true);
