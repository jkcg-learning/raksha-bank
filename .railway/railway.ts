// Public bank and team summary, private API, PostgreSQL and telemetry collector.
// Preview with `railway config plan`, apply with `railway config apply`. See docs/DEPLOYMENT.md.
// Secrets are never written here: preserve() keeps values set with `railway variables --set`.
import { defineRailway, empty, github, postgres, preserve, project, service } from "railway/iac";

const REPO = "jkcg-learning/raksha-bank";
const REGION = "europe-west4-drams3a"; // Amsterdam: closest Railway region to Paris
const BANK_ORIGIN = "https://raksha-bank-production.up.railway.app";

// For initial provisioning or rollback, see monitor/CLOUD.md. Never switch a
// running collector back to "provision": that step is for a new service only.
type Stage = "provision" | "collect" | "connected";
const monitorStage = (): Stage => "connected";
const publishTeamView = true;

export default defineRailway(() => {
  const db = postgres("Postgres", { region: REGION });
  const stage = monitorStage();
  const collector = service("collector", {
    ...(stage === "provision" ? { source: empty() } : {
      source: github(REPO, { branch: "main" }),
      build: { builder: "DOCKERFILE", dockerfilePath: "monitor/Dockerfile" },
    }),
    // Exactly one process holds the current window. No domain or TCP proxy.
    regions: { [REGION]: 1 },
    env: {
      MONITOR_BANK_ORIGIN: BANK_ORIGIN,
      MONITOR_EXPECTED_WORKERS: "1",
      MONITOR_CERT_PEM: preserve(),
      MONITOR_KEY_PEM: preserve(),
      MONITOR_WRITE_TOKEN: preserve(),
      MONITOR_READ_TOKEN: preserve(),
    },
  });

  const api = service("api", {
    source: github(REPO, { branch: "main" }),
    build: { builder: "DOCKERFILE", dockerfilePath: "backend/Dockerfile" },
    ...(stage === "connected" ? {
      startCommand: 'sh -c \'exec uvicorn monitor.cloud:create_observed_app --factory --host "$API_HOST" --port "$API_PORT" --no-access-log --timeout-graceful-shutdown 20\'',
    } : {}),
    healthcheck: "/healthz",
    healthcheckTimeout: 60,
    // Imports original users only when the temporary BOOTSTRAP_JSON secret is set; else a no-op.
    preDeploy: "python -m raksha.bootstrap",
    regions: { [REGION]: 1 },
    env: {
      // Private network only: the API has no public domain. This environment's private
      // network and health checks reach IPv4; binding "::" failed health checks (2026-12-12).
      API_HOST: "0.0.0.0",
      API_PORT: "8000",
      PORT: "8000",
      DATABASE_URL: db.env.DATABASE_URL,
      // Verified 2026-12-12 from nginx logs: Railway delivers "client, edge-ip" and nginx
      // appends its peer, so the client is 3 entries from the right.
      TRUSTED_PROXY_HOPS: "3",
      SECURE_COOKIES: "true",
      ALLOWED_ORIGINS: "https://${{raksha-bank.RAILWAY_PUBLIC_DOMAIN}}",
      RATE_LIMITS_ENABLED: "true",
      // Owner decision 2026-12-12: production chat goes through OpenRouter (routed to Mistral).
      LLM_PROVIDER: "openrouter",
      OPENROUTER_MODEL: "mistralai/mistral-small-2603",
      OPENROUTER_ENDPOINT: "https://openrouter.ai/api/v1/chat/completions",
      MONITOR_WRITE_TOKEN: preserve(),
      MONITOR_CERT_PEM: preserve(),
      ...(stage === "connected" ? {
        MONITOR_BANK_ORIGIN: BANK_ORIGIN,
        MONITOR_COLLECTOR_URL: "https://collector.railway.internal:8443",
      } : {}),
      // Secrets: set once with `railway variables --service api --set ...`, never committed.
      TOKEN_ENCRYPTION_KEY: preserve(),
      MASTER_SYSTEM_TOKEN: preserve(),
      MISTRAL_API_KEY: preserve(),
      OPENROUTER_API_KEY: preserve(),
      LLM_PROVIDER: preserve(),
      OPENROUTER_ENDPOINT: preserve(),
      OPENROUTER_MODEL: preserve(),
    },
  });

  const web = service("raksha-bank", {
    source: github(REPO, { branch: "main" }),
    build: { builder: "DOCKERFILE", dockerfilePath: "frontend/Dockerfile" },
    healthcheck: "/",
    regions: { [REGION]: 1 },
    networking: {
      serviceDomains: { "raksha-bank-production.up.railway.app": { port: 8080 } },
    },
    env: {
      PORT: "8080",
      API_UPSTREAM: "api.railway.internal:8000",
    },
  });

  // For first setup, provision an empty service, set the grant by stdin, then publish.
  const team = service("team-overview", {
    ...(publishTeamView ? {
      source: github(REPO, { branch: "main" }),
      build: { builder: "DOCKERFILE", dockerfilePath: "monitor/Team.Dockerfile" },
      healthcheck: "/healthz",
      networking: {
        serviceDomains: { "raksha-team-overview.up.railway.app": { port: 8080 } },
      },
    } : { source: empty() }),
    regions: { [REGION]: 1 },
    env: {
      PORT: "8080",
      MONITOR_BANK_ORIGIN: BANK_ORIGIN,
      MONITOR_COLLECTOR_URL: "https://collector.railway.internal:8443",
      MONITOR_CERT_PEM: collector.env.MONITOR_CERT_PEM,
      MONITOR_READ_TOKEN: collector.env.MONITOR_READ_TOKEN,
      MONITOR_TEAM_GRANT: preserve(),
      MONITOR_OPERATIONS_GRANT: preserve(),
    },
  });

  return project("vigilant-wonder", { resources: [db, api, web, collector, team] });
});
