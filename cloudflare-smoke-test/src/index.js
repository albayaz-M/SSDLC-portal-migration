const SERVICE_NAME = "ssdlc-portal-cloudflare-smoke-test";

const SECURITY_HEADERS = {
  "cache-control": "no-store",
  "content-security-policy":
    "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'",
  "referrer-policy": "no-referrer",
  "x-content-type-options": "nosniff",
  "x-frame-options": "DENY",
};

function response(body, status, contentType, method) {
  const headers = new Headers(SECURITY_HEADERS);
  headers.set("content-type", contentType);

  return new Response(method === "HEAD" ? null : body, { status, headers });
}

const worker = {
  fetch(request) {
    const { method } = request;
    const path = new URL(request.url).pathname;

    if (method !== "GET" && method !== "HEAD") {
      return new Response(null, {
        status: 405,
        headers: { ...SECURITY_HEADERS, allow: "GET, HEAD" },
      });
    }

    if (path === "/health") {
      return response(
        JSON.stringify({ service: SERVICE_NAME, status: "ok" }),
        200,
        "application/json; charset=utf-8",
        method,
      );
    }

    if (path === "/") {
      return response(
        `<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>SSDLC Portal Cloudflare Worker Smoke Test</title>
    <style>
      body { font: 16px/1.5 system-ui, sans-serif; margin: 0; padding: 3rem 1rem; background: #f4f7fb; color: #172033; }
      main { max-width: 42rem; margin: auto; padding: 2rem; background: white; border-radius: 1rem; box-shadow: 0 0.5rem 2rem #1720331a; }
      h1 { font-size: clamp(1.5rem, 5vw, 2rem); }
      .status { color: #137547; font-weight: 700; }
      a { color: #1457b8; }
    </style>
  </head>
  <body>
    <main>
      <h1>SSDLC Portal Cloudflare Worker Smoke Test</h1>
      <p class="status">Cloudflare Worker deployment is active.</p>
      <p>This confirms the Worker is responding. The Django SSDLC application and database are not part of this smoke test.</p>
      <p><a href="/health">View health status</a></p>
    </main>
  </body>
</html>`,
        200,
        "text/html; charset=utf-8",
        method,
      );
    }

    return response("Not found", 404, "text/plain; charset=utf-8", method);
  },
};

export default worker;
