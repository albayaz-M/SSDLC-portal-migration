import assert from "node:assert/strict";
import test from "node:test";
import {
  getContainerEnvironment,
  getMissingBindings,
  isLoopbackHost,
} from "../src/container-config.js";

test("reports missing Cloudflare bindings without exposing their values", () => {
  const missing = getMissingBindings({
    PORTAL_DJANGO_SECRET_KEY: "not-shown",
    PORTAL_DB_NAME: "ssdlc_portal",
  });

  assert.ok(missing.includes("PORTAL_DB_PASSWORD"));
  assert.ok(missing.includes("PORTAL_DB_HOST"));
  assert.ok(!missing.includes("not-shown"));
});

test("maps Worker secrets to production-safe Django container settings", () => {
  const containerEnv = getContainerEnvironment({
    PORTAL_DJANGO_SECRET_KEY: "test-secret",
    PORTAL_DB_NAME: "ssdlc_portal",
    PORTAL_DB_USER: "portal_user",
    PORTAL_DB_PASSWORD: "test-password",
    PORTAL_DB_HOST: "postgres.example.net",
    PORTAL_ALLOWED_HOSTS: "portal.example.workers.dev",
    PORTAL_CSRF_TRUSTED_ORIGINS: "https://portal.example.workers.dev",
    PORTAL_ADO_PAT: "integration-secret",
    PORTAL_TEAMS_TIMEOUT_SECONDS: "15",
    PORTAL_TEAMS_BASE_URL: "https://teams.example.net",
  });

  assert.equal(containerEnv.DEBUG, "false");
  assert.equal(containerEnv.SECRET_KEY, "test-secret");
  assert.equal(containerEnv.DB_NAME, "ssdlc_portal");
  assert.equal(containerEnv.DB_HOST, "postgres.example.net");
  assert.equal(containerEnv.DB_SSLMODE, "require");
  assert.equal(containerEnv.DISABLE_SCHEDULER, "true");
  assert.equal(containerEnv.ADO_PAT, "integration-secret");
  assert.equal(containerEnv.TEAMS_TIMEOUT_SECONDS, "15");
  assert.equal(containerEnv.TEAMS_BASE_URL, "https://teams.example.net");
});

test("recognizes loopback database hosts that cannot reach the Azure VM database", () => {
  assert.equal(isLoopbackHost("127.0.0.1"), true);
  assert.equal(isLoopbackHost("localhost"), true);
  assert.equal(isLoopbackHost("db.example.net"), false);
});
