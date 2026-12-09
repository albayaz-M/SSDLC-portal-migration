import { DurableObject } from "cloudflare:workers";
import {
  getContainerEnvironment,
  getMissingBindings,
  isLoopbackHost,
} from "./container-config.js";

const APP_PORT = 8000;
const INACTIVITY_TIMEOUT_MS = 5 * 60 * 1000;

function jsonResponse(body, status) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "cache-control": "no-store",
      "content-type": "application/json; charset=utf-8",
      "x-content-type-options": "nosniff",
    },
  });
}

export class DjangoPortalContainer extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.env = env;
    this.starting = undefined;
    this.monitoring = undefined;

    if (ctx.container?.running) {
      void ctx.blockConcurrencyWhile(() =>
        ctx.container.setInactivityTimeout(INACTIVITY_TIMEOUT_MS),
      );
      this.observeExit();
    }
  }

  async fetch(request) {
    const missingBindings = getMissingBindings(this.env);
    if (missingBindings.length > 0) {
      return jsonResponse({
        status: "configuration_required",
        missing: missingBindings,
      }, 503);
    }

    if (isLoopbackHost(this.env.PORTAL_DB_HOST)) {
      return jsonResponse({
        status: "configuration_required",
        missing: ["PORTAL_DB_HOST must point to a database reachable from Cloudflare"],
      }, 503);
    }

    this.starting ??= this.startAndWaitForApp().finally(() => {
      this.starting = undefined;
    });

    try {
      await this.starting;
    } catch (error) {
      console.error("Django container failed readiness checks", error);
      return jsonResponse({ status: "application_unavailable" }, 503);
    }

    const incomingUrl = new URL(request.url);
    const upstreamUrl = new URL(request.url);
    upstreamUrl.protocol = "http:";
    upstreamUrl.host = "container";
    if (upstreamUrl.pathname === "/health") {
      upstreamUrl.pathname = "/healthz/";
    }

    const forwarded = new Request(upstreamUrl, request);
    forwarded.headers.delete("host");
    forwarded.headers.set("x-forwarded-host", incomingUrl.hostname);
    forwarded.headers.set("x-forwarded-proto", incomingUrl.protocol.slice(0, -1));

    return this.ctx.container.getTcpPort(APP_PORT).fetch(forwarded);
  }

  async startAndWaitForApp() {
    const container = this.ctx.container;
    if (!container) {
      throw new Error("Django container binding is unavailable");
    }

    if (!container.running) {
      container.start({
        image: container.images.base,
        instance: "basic",
        enableInternet: true,
        env: getContainerEnvironment(this.env),
      });
    }

    this.observeExit();
    await container.setInactivityTimeout(INACTIVITY_TIMEOUT_MS);

    const probeHost = this.env.PORTAL_ALLOWED_HOSTS.split(",")[0].trim();
    const port = container.getTcpPort(APP_PORT);
    let lastError;

    for (let attempt = 0; attempt < 60; attempt += 1) {
      try {
        const response = await port.fetch("http://container/healthz/", {
          headers: {
            "x-forwarded-host": probeHost,
            "x-forwarded-proto": "https",
          },
          signal: AbortSignal.timeout(1000),
        });
        await response.body?.cancel();
        if (response.ok) {
          return;
        }
        lastError = new Error(`Django health check returned ${response.status}`);
      } catch (error) {
        lastError = error;
      }

      await new Promise((resolve) => setTimeout(resolve, 500));
    }

    throw new Error("Django did not become ready with a healthy database", {
      cause: lastError,
    });
  }

  observeExit() {
    if (this.monitoring) {
      return;
    }

    this.monitoring = this.ctx.container.monitor()
      .catch((error) => console.error("Django container exited unexpectedly", error))
      .finally(() => {
        this.monitoring = undefined;
      });
    this.ctx.waitUntil(this.monitoring);
  }
}

export default {
  fetch(request, env) {
    return env.DJANGO_PORTAL.getByName("ssdlc-portal").fetch(request);
  },
};
