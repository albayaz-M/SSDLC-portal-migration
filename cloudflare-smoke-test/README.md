# SSDLC Portal Cloudflare Worker Smoke Test

This is a minimal, standalone Cloudflare Worker to verify that a Worker can be
deployed and reached. It does **not** run or proxy the Django SSDLC Portal, use
the PostgreSQL database, or require a Container.

## Requirements

- Node.js 22.12 or later
- A Cloudflare account with Workers enabled
- Wrangler authentication for deployment

## Run locally

```sh
npm ci
npm test
npm run dev
```

Open `http://127.0.0.1:8787/` for the demo page or
`http://127.0.0.1:8787/health` for the JSON health response.

## Deploy for a management demo

### Cloudflare dashboard connected to GitHub

For the existing `ssdlc-portal-migration` Worker Builds project, keep **Root
directory** set to `/`. The repository-root `wrangler.jsonc` points to this
smoke-test Worker, so Wrangler deploys a Worker instead of trying to find a
static-assets directory.

- **Deploy command:** `npx wrangler deploy`
- **Build command:** optional; to run the tests on each deployment, use
  `cd cloudflare-smoke-test && npm ci && npm test`

### Deploy from a local terminal

Authenticate Wrangler if needed, then deploy from this directory:

```sh
npx wrangler login
npm run deploy
```

After a successful deployment, open the URL shown in Cloudflare's deployment
output or dashboard. Share that URL with management; append `/health` to show
the machine-readable health response. No custom domain, secret, database, or
Container is configured by this smoke test.
