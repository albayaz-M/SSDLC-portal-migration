import assert from "node:assert/strict";
import test from "node:test";
import worker from "../src/index.js";

test("root route provides a shareable smoke-test page", async () => {
  const response = await worker.fetch(new Request("https://example.test/"));
  const body = await response.text();

  assert.equal(response.status, 200);
  assert.match(response.headers.get("content-type"), /^text\/html/);
  assert.match(body, /SSDLC Portal Cloudflare Worker Smoke Test/);
});

test("health route reports the worker as healthy", async () => {
  const response = await worker.fetch(new Request("https://example.test/health"));

  assert.equal(response.status, 200);
  assert.deepEqual(await response.json(), {
    service: "ssdlc-portal-cloudflare-smoke-test",
    status: "ok",
  });
});

test("unknown routes return 404", async () => {
  const response = await worker.fetch(new Request("https://example.test/unknown"));

  assert.equal(response.status, 404);
});

test("non-read methods are rejected", async () => {
  const response = await worker.fetch(
    new Request("https://example.test/", { method: "POST" }),
  );

  assert.equal(response.status, 405);
  assert.equal(response.headers.get("allow"), "GET, HEAD");
});
