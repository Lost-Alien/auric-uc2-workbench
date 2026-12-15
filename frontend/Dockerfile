# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1

COPY package*.json ./
RUN npm ci

COPY . .
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_BASE=${NEXT_PUBLIC_API_URL}

# Compose uses this same-origin route on both local and remote hosts.
RUN cat <<'EOF' >> next.config.ts

nextConfig.rewrites = async () => [
  { source: "/backend/api/:path*", destination: "http://backend:8000/api/:path*" },
];
// Keep large prospectus uploads intact and allow time for synchronous OCR.
nextConfig.experimental = {
  ...nextConfig.experimental,
  middlewareClientMaxBodySize: Number.MAX_SAFE_INTEGER,
  proxyTimeout: 300_000,
};
EOF
RUN npm run build && rm -rf .next/cache

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1

COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/package.json /app/next.config.ts ./
COPY --from=build /app/public ./public
COPY --from=build --chown=node:node /app/.next ./.next

USER node
EXPOSE 3000
CMD ["npm", "run", "start", "--", "--hostname", "0.0.0.0"]
