# Phero Production Deployment Guide (Azure VM + Nginx + CD + Vercel)

This guide covers setting up the Phero backend on an **Ubuntu 24.04 LTS Azure VM** with **Docker Compose** (built directly on the VM), **Nginx + Let's Encrypt** for HTTPS, auto-deploy from `main` via **GitHub Actions**, and connecting the **Vercel** frontend (`phero-rho.vercel.app`).

---

## 1. Azure VM & Network Security Group (NSG)

Recommended VM size: **2 vCPU / 4 GB RAM / 50 GB SSD** (Ubuntu 24.04 LTS).

1. In the **Azure Portal**, open your VM → **Networking** → **Network settings**.
2. Add inbound port rules (Protocol: `TCP`, Source: `Any`):
   - **22** (SSH)
   - **80** (HTTP — required for Certbot / Let's Encrypt)
   - **443** (HTTPS)
3. Ensure the VM's **Public IP** is **Static** so it does not change on reboot.

---

## 2. DNS Setup

In your domain registrar / DNS provider, create an `A` record:

| Type | Name | Value | TTL |
|---|---|---|---|
| `A` | `api` (or your chosen subdomain) | `<AZURE_VM_PUBLIC_IP>` | `300` |

Verify DNS propagation before running Certbot:

```bash
dig +short api.<your-domain>
# Should return <AZURE_VM_PUBLIC_IP>
```

---

## 3. Bootstrap the Azure VM

SSH into the VM as `root` (or run with `sudo`), then run `vps_setup.sh`:

```bash
curl -fsSL https://raw.githubusercontent.com/alif-ul-haque/Phero/main/infra/scripts/vps_setup.sh -o vps_setup.sh
sudo bash vps_setup.sh
rm vps_setup.sh
```

What `infra/scripts/vps_setup.sh` configures:
- Installs Docker Engine and the Docker Compose plugin
- Enables `ufw` allowing ports `22/tcp`, `80/tcp`, and `443/tcp`
- Enables `unattended-upgrades` for automatic OS security patches

---

## 4. Clone Repo & Create `.env` on the VM

As `root` on the VM:

```bash
git clone https://github.com/alif-ul-haque/Phero.git /root/Phero
cd /root/Phero
cp .env.example .env
chmod 600 .env
```

Edit `/root/Phero/.env` and set production values (never commit `.env`):

```dotenv
APP_ENV=prod
LOG_LEVEL=INFO
API_DOMAIN=api.<your-domain>
CORS_ORIGINS=https://phero-rho.vercel.app,http://localhost:5173

POSTGRES_DB=phero
POSTGRES_USER=phero_app
POSTGRES_PASSWORD=<generate-strong-password>
DATABASE_URL=postgresql+asyncpg://phero_app:<same-password>@db:5432/phero

# Generate with: openssl rand -hex 32
JWT_SECRET=<at-least-32-bytes-random-secret>
JWT_TTL_MIN=60

S3_ENDPOINT=http://minio:9000
S3_BUCKET=phero-photos
S3_ACCESS_KEY=<strong-minio-user>
S3_SECRET_KEY=<strong-minio-secret>

LLM_PROVIDER=gemini
GEMINI_API_KEY=<your-gemini-api-key>
```

> **Note:** `Settings` in `backend/src/phero/config.py` rejects `APP_ENV=prod` if `JWT_SECRET` is shorter than 32 bytes or starts with `dev-only-`.

---

## 5. Build & Start Backend Containers

On the VM as `root`:

```bash
bash /root/Phero/infra/scripts/deploy.sh
```

Verify locally on the VM:

```bash
curl -fsS http://127.0.0.1:8000/healthz
curl -fsS http://127.0.0.1:8000/readyz
```

---

## 6. Configure Nginx & HTTPS

Run `nginx_setup.sh` on the VM as `root` (pass your domain and email for automatic Let's Encrypt TLS):

```bash
CERTBOT_EMAIL=<you@example.com> bash /root/Phero/infra/scripts/nginx_setup.sh api.<your-domain>
```

What `infra/scripts/nginx_setup.sh` configures:
- Installs `nginx`, `certbot`, and `python3-certbot-nginx`
- Writes `/etc/nginx/sites-available/phero-api` with `client_max_body_size 20M`, security headers, SSE-safe proxy settings (`proxy_buffering off`), and `proxy_pass http://127.0.0.1:8000`
- Issues and installs the Let's Encrypt SSL certificate with HTTP → HTTPS redirect

Test HTTPS from your laptop:

```bash
curl -fsS https://api.<your-domain>/healthz
curl -fsS https://api.<your-domain>/readyz
```

---

## 7. GitHub Actions Auto-Deploy (`cd.yml`)

Create a dedicated SSH keypair for GitHub Actions (on your laptop):

```bash
ssh-keygen -t ed25519 -C "github-cd-phero" -f ~/.ssh/phero_cd_ed25519 -N ""
```

Add the **public** key (`~/.ssh/phero_cd_ed25519.pub`) to `/root/.ssh/authorized_keys` on the VM.

In GitHub (**Repo → Settings → Secrets and variables → Actions**), add these **Repository secrets**:

| Secret | Value |
|---|---|
| `VPS_HOST` | `<AZURE_VM_PUBLIC_IP>` (or `api.<your-domain>`) |
| `VPS_SSH_KEY` | Full private key contents from `~/.ssh/phero_cd_ed25519` |
| `API_DOMAIN` | `api.<your-domain>` |

On every push to `main`, `.github/workflows/cd.yml` SSHes into the VM as `root`, runs `/root/Phero/infra/scripts/deploy.sh` (which pulls `main` and rebuilds/replaces the Docker image and containers), and smoke-tests `https://<API_DOMAIN>/readyz`.

---

## 8. Vercel Frontend Configuration

In **Vercel → Project Settings → Environment Variables** (Production & Preview):

| Variable | Value |
|---|---|
| `VITE_API_URL` | `https://api.<your-domain>` |
| `VITE_DATA_MODE` | `api` |

Trigger a **Redeploy** on Vercel so the built bundle picks up the updated `VITE_API_URL`.

---

## Troubleshooting

- **Nginx / Certbot fails:** Check Azure NSG inbound rules (ports 80 and 443 open), `ufw status`, `dig +short api.<your-domain>`, and `nginx -t`.
- **API fails to start in prod:** Check `docker compose logs api` in `/root/Phero` (most commonly `JWT_SECRET` < 32 bytes or mismatched `POSTGRES_PASSWORD` in `DATABASE_URL`).
- **CD SSH step fails:** Confirm `VPS_SSH_KEY` has no extra trailing spaces/missing newline and `/root/.ssh/authorized_keys` has `chmod 600`.
