#!/usr/bin/env bash
set -euo pipefail

# Bootstrap an Ubuntu 24.04 LTS VPS (e.g., Azure VM) for Phero production deployment.
# Run as root or with sudo: sudo bash infra/scripts/vps_setup.sh

if [[ "${EUID}" -ne 0 ]]; then
  echo "Please run as root (e.g. sudo bash $0)" >&2
  exit 1
fi

DEPLOY_USER="${DEPLOY_USER:-deploy}"
APP_DIR="${APP_DIR:-/opt/phero}"

echo "==> Updating apt packages and installing prerequisites"
apt-get update
apt-get install -y --no-install-recommends \
  ca-certificates \
  curl \
  git \
  gnupg \
  ufw \
  unattended-upgrades

echo "==> Installing Docker Engine and Compose plugin"
install -m 0755 -d /etc/apt/keyrings
if [[ ! -f /etc/apt/keyrings/docker.asc ]]; then
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
fi

ARCH="$(dpkg --print-architecture)"
CODENAME="$(. /etc/os-release && echo "${VERSION_CODENAME}")"
cat <<EOF >/etc/apt/sources.list.d/docker.list
deb [arch=${ARCH} signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${CODENAME} stable
EOF

apt-get update
apt-get install -y --no-install-recommends \
  docker-ce \
  docker-ce-cli \
  containerd.io \
  docker-buildx-plugin \
  docker-compose-plugin

systemctl enable --now docker

echo "==> Creating non-root deploy user (${DEPLOY_USER})"
if ! id -u "${DEPLOY_USER}" >/dev/null 2>&1; then
  useradd --create-home --shell /bin/bash "${DEPLOY_USER}"
fi
usermod -aG docker "${DEPLOY_USER}"

DEPLOY_HOME="$(getent passwd "${DEPLOY_USER}" | cut -d: -f6)"
install -d -m 700 -o "${DEPLOY_USER}" -g "${DEPLOY_USER}" "${DEPLOY_HOME}/.ssh"

SOURCE_USER="${SUDO_USER:-root}"
SOURCE_HOME="$(getent passwd "${SOURCE_USER}" | cut -d: -f6)"
if [[ ! -f "${DEPLOY_HOME}/.ssh/authorized_keys" && -f "${SOURCE_HOME}/.ssh/authorized_keys" ]]; then
  cp "${SOURCE_HOME}/.ssh/authorized_keys" "${DEPLOY_HOME}/.ssh/authorized_keys"
  chown "${DEPLOY_USER}:${DEPLOY_USER}" "${DEPLOY_HOME}/.ssh/authorized_keys"
  chmod 600 "${DEPLOY_HOME}/.ssh/authorized_keys"
fi

echo "==> Configuring UFW firewall (22, 80, 443)"
ufw default deny incoming
ufw default allow outgoing
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

echo "==> Enabling unattended security upgrades"
dpkg-reconfigure -f noninteractive unattended-upgrades

echo "==> Creating application directory (${APP_DIR})"
install -d -m 755 -o "${DEPLOY_USER}" -g "${DEPLOY_USER}" "${APP_DIR}"

echo "==> Done. Next steps:"
echo "  1. Verify SSH login as ${DEPLOY_USER}"
echo "  2. Clone the repo into ${APP_DIR} and create ${APP_DIR}/.env (chmod 600)"
echo "  3. See infra/deploy.md for Azure NSG, DNS, GitHub Secrets, and Vercel setup."
