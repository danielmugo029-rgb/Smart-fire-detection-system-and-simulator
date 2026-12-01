/*
# Staff phone numbers + SMS alert recipients

## Why

The critical-alert notification is being extended with outbound SMS (Africa's Talking).
Sending a text needs a destination number, so staff records gain an optional
`phone` column, and the app needs a safe way to read the numbers of the staff
who should be paged (admins).

## What this migration does

1. Adds `staff.phone` (text, nullable).
2. Adds `get_alert_recipients()` — a SECURITY DEFINER function returning the
   phone numbers of **admin** staff only. Direct reads of `staff` were revoked
   in the login-hardening migration (20261129120000), so, exactly like
   `verify_staff_login`, reads go through a function that never exposes the
   password hash.

## Who gets paged

Only active staff whose `role = 'admin'`. To page additional people, either
give them the `admin` role or widen the `WHERE` clause below.

## Seeding a phone number

    UPDATE public.staff SET phone = '+254700000000' WHERE username = 'admin';

Numbers must be E.164 (leading `+` and country code) for Africa's Talking to accept them.

## Notes

- `EXECUTE` is granted to `anon` and `authenticated`: Demo Mode runs as anon.
- The function is `STABLE` and `search_path`-pinned to `public, extensions`.
*/
ALTER TABLE public.staff ADD COLUMN IF NOT EXISTS phone text;

CREATE OR REPLACE FUNCTION public.get_alert_recipients()
RETURNS TABLE (phone text)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public, extensions
AS $$
  SELECT s.phone
  FROM public.staff s
  WHERE s.active
    AND s.role = 'admin'
    AND s.phone IS NOT NULL
    AND btrim(s.phone) <> '';
$$;

REVOKE ALL ON FUNCTION public.get_alert_recipients() FROM public;
GRANT EXECUTE ON FUNCTION public.get_alert_recipients() TO anon, authenticated;
