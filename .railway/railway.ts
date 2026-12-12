// Raksha Bank on Railway: public web (nginx + React), private API (FastAPI), PostgreSQL.
// Preview with `railway config plan`, apply with `railway config apply`. See docs/DEPLOYMENT.md.
// Secrets are never written here: preserve() keeps values set with `railway variables --set`.
import { defineRailway, github, postgres, preserve, project, service } from "railway/iac";

const REPO = "jkcg-learning/raksha-bank";
const REGION = "europe-west4-drams3a"; // Amsterdam: closest Railway region to Paris

export default defineRailway(() => {
  const db = postgres("Postgres", { region: REGION });

  const api = service("api", {
    source: github(REPO, { branch: "main" }),
    build: { builder: "DOCKERFILE", dockerfilePath: "backend/Dockerfile" },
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
      // Secrets: set once with `railway variables --service api --set ...`, never committed.
      TOKEN_ENCRYPTION_KEY: preserve(),
      MASTER_SYSTEM_TOKEN: preserve(),
      MISTRAL_API_KEY: preserve(),
      OPENROUTER_API_KEY: preserve(),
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

  return project("vigilant-wonder", { resources: [db, api, web] });
});
