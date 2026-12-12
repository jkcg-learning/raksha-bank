# Raksha Bank website: build static assets, then serve them same-origin with the API
# through Caddy. Build context is the repository root (the app imports ../contracts).
FROM node:22-alpine AS build
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY contracts /src/contracts
COPY frontend ./
RUN npm run build

FROM caddy:2-alpine
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /src/frontend/dist /srv
