FROM node:24-bookworm-slim AS build
WORKDIR /opt/hive/apps/web
ENV NEXT_TELEMETRY_DISABLED=1
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build && npm prune --omit=dev --no-audit --no-fund

FROM node:24-bookworm-slim
WORKDIR /opt/hive/apps/web
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
COPY --from=build --chown=node:node /opt/hive/apps/web/.next ./.next
COPY --from=build --chown=node:node /opt/hive/apps/web/node_modules ./node_modules
COPY --from=build --chown=node:node /opt/hive/apps/web/package.json /opt/hive/apps/web/next.config.ts ./
USER node
CMD ["node", "node_modules/next/dist/bin/next", "start", "--hostname", "127.0.0.1", "--port", "3000"]
