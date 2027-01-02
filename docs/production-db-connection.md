# Production PostgreSQL connection

The Render production API uses the `LIFTELY_DATABASE_URL` environment variable.

For an IPv4 Render instance using Supabase's shared Session Pooler, copy the complete URI from **Supabase Dashboard → Connect → Session pooler**. Do not construct it manually.

- Use the exact pooler host and port shown by Supabase.
- The pooler username must be project-qualified: `postgres.<project-ref>`.
- The password must be the current database password; URL-encode reserved characters.
- Keep the URI only in Render's environment settings or another secret manager. Never commit it or paste it into chat.

A direct database hostname (for example, `db.<project-ref>.supabase.co`) uses a different connection mode and may not be reachable from an IPv4-only host. The backend now rejects the common misconfiguration of using plain `postgres` with a shared pooler and gives a non-secret diagnostic.
