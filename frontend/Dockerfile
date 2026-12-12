FROM node:24-alpine AS dependencies
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci

FROM dependencies AS development
COPY frontend /app/frontend
COPY contracts /app/contracts
EXPOSE 5173
CMD ["npm", "run", "dev"]

FROM development AS builder
RUN npm run build

FROM nginxinc/nginx-unprivileged:stable-alpine AS production
COPY frontend/nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=builder /app/frontend/dist /usr/share/nginx/html
ENV API_UPSTREAM=api:8000 NGINX_ENTRYPOINT_LOCAL_RESOLVERS=1
EXPOSE 8080
