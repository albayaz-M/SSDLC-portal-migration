# SSDLC Portal on Cloudflare Containers

The repository-root `wrangler.jsonc` deploys the Django application in a
Cloudflare Container, fronted by a Worker and a Durable Object. This is an
application deployment configuration, not just the earlier Worker smoke test.
The existing Azure PostgreSQL database at `127.0.0.1` is not reachable from
Cloudflare and must not be exposed publicly.

## Before deploying

- Use a Cloudflare account/plan with Containers enabled.
- Provision a staging PostgreSQL database reachable from Cloudflare over TLS.
  Restore a backup copy there; retain the Azure production database as-is.
- Set the Worker variables and secrets listed below in Cloudflare. Do not put
  database credentials or Django secrets in Git.
- Decide how uploaded media will be persisted. Container files are ephemeral;
  uploads need object storage such as R2 before relying on them.

The container uses one Gunicorn worker, disables the in-process APScheduler,
and serves collected static files with WhiteNoise. The app does not run
`migrate` automatically at startup.

## Cloudflare Worker settings

Keep the Workers Builds **Root directory** set to `/`. From the repository
root, use:

- **Build command:** `cd cloudflare-smoke-test && npm ci && npm test`
- **Deploy command:** `npx wrangler deploy`

Configure these required bindings in the Worker settings:

| Binding | Type | Purpose |
| --- | --- | --- |
| `PORTAL_DJANGO_SECRET_KEY` | Secret | Django production secret key |
| `PORTAL_DB_NAME` | Variable | Staging database name |
| `PORTAL_DB_USER` | Variable | Staging database user |
| `PORTAL_DB_PASSWORD` | Secret | Staging database password |
| `PORTAL_DB_HOST` | Variable | Reachable PostgreSQL hostname (not loopback) |
| `PORTAL_DB_PORT` | Variable | Optional; defaults to `5432` |
| `PORTAL_DB_SSLMODE` | Variable | Optional; defaults to `require` |
| `PORTAL_ALLOWED_HOSTS` | Variable | Comma-separated deployed Worker hostnames |
| `PORTAL_CSRF_TRUSTED_ORIGINS` | Variable | Comma-separated full HTTPS origins |

Set `PORTAL_ALLOWED_HOSTS` and `PORTAL_CSRF_TRUSTED_ORIGINS` to the actual
hostname/origin assigned to this Worker, for example
`your-worker.your-subdomain.workers.dev` and
`https://your-worker.your-subdomain.workers.dev`.

Optional integration bindings can be added only when needed:
`PORTAL_DEFECTDOJO_BASE_URL`, `PORTAL_DEFECTDOJO_API_TOKEN`,
`PORTAL_BOLDDESK_API_KEY`, `PORTAL_BOLDDESK_API_ENDPOINT`,
`PORTAL_BOLDDESK_DOMAIN`, `PORTAL_ADO_ORGANIZATION`, `PORTAL_ADO_PROJECT`,
`PORTAL_ADO_PAT`, `PORTAL_TEAMS_ENABLED`, `PORTAL_TEAMS_WEBHOOK_URL`,
`PORTAL_TEAMS_WEBHOOK_URL_RELEASE_CREATED`,
`PORTAL_TEAMS_WEBHOOK_URL_FEATURE_CREATED`,
`PORTAL_TEAMS_WEBHOOK_URL_FEATURE_CLOSED`,
`PORTAL_TEAMS_TIMEOUT_SECONDS`, `PORTAL_TEAMS_BASE_URL`,
`PORTAL_MICROSOFT_CLIENT_ID`, `PORTAL_MICROSOFT_CLIENT_SECRET`,
`PORTAL_MICROSOFT_AUTHORITY`, and `PORTAL_MICROSOFT_REDIRECT_URI`.
Treat tokens, passwords, webhook URLs, and client secrets as Worker secrets.

## Deploy and check

Deploy from the dashboard or your own terminal; this project does not deploy
on your behalf. After the first successful deployment, open the assigned
`workers.dev` URL. Container provisioning can take several minutes on the
first deployment. `/health` is forwarded to Django's database-aware
`/healthz/` endpoint: `200` means Django and PostgreSQL are reachable; `503`
means configuration, startup, or database connectivity needs attention. Check
Worker and Container logs for startup diagnostics.

The old `src/index.js` smoke test and its unit tests remain as a basic Worker
example; the deployed application entrypoint is
`src/container-worker.js`. A successful Worker build alone does not confirm
that the Django app works. End-to-end testing requires the staging database,
all required bindings, and an application login.
