#!/usr/bin/env bash
set -euo pipefail

# Configure Nginx reverse proxy + Let's Encrypt HTTPS for Phero API on Ubuntu 24.04 LTS.
# Usage: sudo API_DOMAIN=api.example.com CERTBOT_EMAIL=you@example.com bash infra/scripts/nginx_setup.sh
#    or: sudo bash infra/scripts/nginx_setup.sh api.example.com

if [[ "${EUID}" -ne 0 ]]; then
  echo "Please run as root (e.g. sudo bash $0 <api-domain>)" >&2
  exit 1
fi

API_DOMAIN="${1:-${API_DOMAIN:-}}"
CERTBOT_EMAIL="${CERTBOT_EMAIL:-}"
BACKEND_PORT="${API_PORT:-8000}"

if [[ -z "${API_DOMAIN}" ]]; then
  echo "Usage: sudo bash $0 <api-domain>" >&2
  echo "Example: sudo bash $0 api.phero.example.com" >&2
  exit 1
fi

echo "==> Installing Nginx and Certbot"
apt-get update
apt-get install -y --no-install-recommends \
  certbot \
  nginx \
  python3-certbot-nginx

SITE_CONF="/etc/nginx/sites-available/phero-api"
echo "==> Writing Nginx config for ${API_DOMAIN} -> 127.0.0.1:${BACKEND_PORT}"
cat <<EOF >"${SITE_CONF}"
server {
    listen 80;
    listen [::]:80;
    server_name ${API_DOMAIN};

    client_max_body_size 20M;

    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Content-Security-Policy "frame-ancestors 'none'" always;

    location / {
        proxy_pass http://127.0.0.1:${BACKEND_PORT};
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_set_header Connection "";
        proxy_buffering off;
        proxy_read_timeout 300s;
    }
}
EOF

ln -sf "${SITE_CONF}" /etc/nginx/sites-enabled/phero-api
rm -f /etc/nginx/sites-enabled/default

nginx -t
systemctl enable --now nginx
systemctl reload nginx

if [[ -n "${CERTBOT_EMAIL}" ]]; then
  echo "==> Issuing Let's Encrypt TLS certificate for ${API_DOMAIN}"
  certbot --nginx \
    -d "${API_DOMAIN}" \
    --non-interactive \
    --agree-tos \
    -m "${CERTBOT_EMAIL}" \
    --redirect
else
  echo "==> Nginx HTTP is configured. Run Certbot to enable HTTPS:"
  echo "    certbot --nginx -d ${API_DOMAIN} --redirect"
fi
