/*
# Harden staff authentication

## Why

The app previously read the `staff` table directly with the anon API key.
Because the `read_staff` policy exposed the whole row, anyone holding the
public anon key could read every `password_hash`. Hashing was also a plain,
unsalted SHA-256 digest, which is cheap to brute-force if it ever leaks.

## What this migration does

1. Installs `pgcrypto` so Postgres can do bcrypt.
2. Adds `verify_staff_login(username, password)` as a SECURITY DEFINER
   function. It receives the username and the plaintext password (over TLS),
   computes `crypt(password, stored_hash)` and compares inside the database.
   It returns **only** username, display_name and role — never the hash.
3. Revokes the direct `SELECT` grant and drops the `read_staff` policy, so the
   API roles can no longer read the `staff` table at all. Reads now go through
   the function only.

## Seeding a staff account

Seed (or rotate) accounts with bcrypt in SQL. Change the password before you
deploy — see the README/notes for the exact statement. Do not seed credentials
inside a migration file, since that would commit a known password to the repo.

## Notes

- `EXECUTE` is granted to `anon` and `authenticated`: Demo Mode runs as anon
  and the login screen has no session of its own.
- The function is `STABLE` and `search_path`-pinned to `public, extensions`
  (pgcrypto may live in either schema depending on the project).
- Rotating to bcrypt invalidates pre-existing SHA-256 rows. Re-seed the admin
  account after applying this migration.
*/
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE OR REPLACE FUNCTION public.verify_staff_login(p_username text, p_password text)
RETURNS TABLE (username text, display_name text, role text)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public, extensions
AS $$
  SELECT s.username, COALESCE(s.display_name, s.username), s.role
  FROM public.staff s
  WHERE s.username = p_username
    AND s.active
    AND s.password_hash = crypt(p_password, s.password_hash)
  LIMIT 1;
$$;

REVOKE ALL ON FUNCTION public.verify_staff_login(text, text) FROM public;
GRANT EXECUTE ON FUNCTION public.verify_staff_login(text, text) TO anon, authenticated;

-- No direct table access for the API roles: login goes through the function.
REVOKE ALL ON TABLE public.staff FROM anon, authenticated;
DROP POLICY IF EXISTS "read_staff" ON public.staff;
