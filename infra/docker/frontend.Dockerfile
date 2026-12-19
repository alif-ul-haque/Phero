# syntax=docker/dockerfile:1

FROM node:22-alpine AS builder

WORKDIR /app

COPY mockup/package.json mockup/package-lock.json ./
RUN npm ci

COPY mockup/ ./

ARG VITE_API_URL=http://localhost:8000
ARG VITE_DATA_MODE=api
ENV VITE_API_URL=${VITE_API_URL} \
    VITE_DATA_MODE=${VITE_DATA_MODE}

RUN npm run build


FROM nginx:1.27-alpine AS runtime

COPY infra/docker/nginx.frontend.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dist /usr/share/nginx/html

RUN chown -R nginx:nginx /usr/share/nginx/html /var/cache/nginx /var/log/nginx /etc/nginx/conf.d \
    && touch /var/run/nginx.pid \
    && chown nginx:nginx /var/run/nginx.pid

USER nginx

EXPOSE 8080

HEALTHCHECK --interval=10s --timeout=5s --start-period=5s --retries=6 \
    CMD wget -qO- http://127.0.0.1:8080/ >/dev/null || exit 1

CMD ["nginx", "-g", "daemon off;"]
