# No auth/database/storage secrets are build args. Pin reviewed image digests before use.
FROM node:22.22.3-bookworm-slim AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ARG FIXNEAR_ALLOWED_HOSTS
ENV FIXNEAR_ALLOWED_HOSTS=$FIXNEAR_ALLOWED_HOSTS
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:22.22.3-bookworm-slim
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1
RUN groupadd --gid 10001 app && useradd --uid 10001 --gid app --create-home app
# Retain build dependencies for the existing TypeScript Next config; optimize only after
# an actual container test. No runtime dependency download is intended.
COPY --from=build --chown=10001:10001 /app/node_modules ./node_modules
COPY --from=build --chown=10001:10001 /app/.next ./.next
COPY --from=build /app/package.json /app/next.config.ts /app/tsconfig.json ./
COPY --from=build /app/security-headers.mjs /app/host-policy.mjs /app/production-config.mjs ./
COPY deploy/staging/frontend-entrypoint.sh /usr/local/bin/fixnear-entrypoint
RUN chmod 0555 /usr/local/bin/fixnear-entrypoint
USER 10001:10001
EXPOSE 3000
ENTRYPOINT ["/usr/local/bin/fixnear-entrypoint"]
CMD ["node", "node_modules/next/dist/bin/next", "start", "--hostname", "0.0.0.0", "--port", "3000"]
