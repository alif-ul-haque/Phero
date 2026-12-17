# Phero Production Deployment Guide (Azure VM + Domain + CD + Vercel)

This guide covers setting up the Phero backend on an **Ubuntu 24.04 LTS Azure VM** with automatic HTTPS via **Caddy**, auto-deploy from `main` via **GitHub Actions + GHCR**, and connecting the **Vercel** frontend (`phero-rho.vercel.app`).

---

## 1. Azure VM & Network Security Group (NSG)

Recommended VM size: **2 vCPU / 4 GB RAM / 50 GB SSD** (Ubuntu 24.04 LTS).

1. In the **Azure Portal**, open your VM → **Networking** → **Network settings**.
2. Add inbound port rules (Protocol: `TCP`, Source: `Any`):
   - **22** (SSH)
   - **80** (HTTP — required for Let's Encrypt ACME HTTP-01 challenge)
   - **443** (HTTPS)
3. Ensure the VM's **Public IP** is **Static** so it does not change on reboot.

---

## 2. DNS Setup

In your domain registrar / DNS provider, create an `A` record:

| Type | Name | Value | TTL |
|---|---|---|---|
| `A` | `api` (or your chosen subdomain) | `<AZURE_VM_PUBLIC_IP>` | `300` |

Verify DNS propagation from your laptop before starting Caddy:

```bash
dig +short api.<your-domain>
# Should return <AZURE_VM_PUBLIC_IP>
```

---

## 3. Bootstrap the Azure VM

SSH into the VM as your initial admin user (e.g. `azureuser`), then run the setup script:

```bash
curl -fsSL https://raw.githubusercontent.com/alif-ul-haque/Phero/main/infra/scripts/vps_setup.sh -o vps_setup.sh
sudo bash vps_setup.sh
rm vps_setup.sh
```

What `infra/scripts/vps_setup.sh` configures:
- Installs Docker Engine and the Docker Compose plugin
- Creates a non-root `deploy` user in the `docker` group and copies your `~/.ssh/authorized_keys`
- Enables `ufw` allowing ports `22/tcp`, `80/tcp`, and `443/tcp`
- Enables `unattended-upgrades` for automatic OS security patches
- Creates `/opt/phero` owned by `deploy:deploy`

Verify SSH login as `deploy` from your laptop:

```bash
ssh deploy@<AZURE_VM_PUBLIC_IP>
```

---

## 4. Clone Repo & Create `.env` on the VM

As `deploy` on the VM:

```bash
git clone https://github.com/alif-ul-haque/Phero.git /opt/phero
cd /opt/phero
cp .env.example .env
chmod 600 .env
```

Edit `/opt/phero/.env` and set production values (never commit `.env`):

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

## 5. First Boot & HTTPS Verification

On the VM as `deploy`:

```bash
cd /opt/phero
GHCR_OWNER=alif-ul-haque TAG=latest docker compose --profile prod pull api worker migrate
docker compose --profile prod up -d
```

Watch Caddy obtain the Let's Encrypt certificate:

```bash
docker compose --profile prod logs -f caddy
```

Test from your laptop:

```bash
curl -fsS https://api.<your-domain>/healthz
curl -fsS https://api.<your-domain>/readyz
```

If the GHCR package is private, log in once as `deploy` on the VM with a GitHub PAT (`read:packages` scope):

```bash
echo "<GITHUB_PAT>" | docker login ghcr.io -u <GITHUB_USERNAME> --password-stdin
```

---

## 6. GitHub Actions Auto-Deploy (`cd.yml`)

Create a dedicated SSH keypair for GitHub Actions (on your laptop):

```bash
ssh-keygen -t ed25519 -C "github-cd-phero" -f ~/.ssh/phero_cd_ed25519 -N ""
```

Add the **public** key (`~/.ssh/phero_cd_ed25519.pub`) to `/home/deploy/.ssh/authorized_keys` on the VM.

In GitHub (**Repo → Settings → Secrets and variables → Actions**), add these **Repository secrets**:

| Secret | Value |
|---|---|
| `VPS_HOST` | `<AZURE_VM_PUBLIC_IP>` (or `api.<your-domain>`) |
| `VPS_USER` | `deploy` |
| `VPS_SSH_KEY` | Full private key contents from `~/.ssh/phero_cd_ed25519` |
| `API_DOMAIN` | `api.<your-domain>` |

On every push to `main`, `.github/workflows/cd.yml` will:
1. Build and push `ghcr.io/<owner>/phero-backend:sha-<commit>` and `:latest`.
2. SSH into the VM, pull `main`, pull the new image, and run `docker compose --profile prod up -d --remove-orphans` (which also runs `migrate`).
3. Smoke-test `https://<API_DOMAIN>/readyz`.

---

## 7. Vercel Frontend Configuration

In **Vercel → Project Settings → Environment Variables** (Production & Preview):

| Variable | Value |
|---|---|
| `VITE_API_URL` | `https://api.<your-domain>` |
| `VITE_DATA_MODE` | `api` |

Trigger a **Redeploy** on Vercel so the built bundle picks up the updated `VITE_API_URL`.

---

## Troubleshooting

- **Caddy fails TLS challenge:** Check Azure NSG inbound rules (ports 80 and 443 open), `sudo ufw status`, and `dig +short api.<your-domain>`.
- **API fails to start in prod:** Check `docker compose --profile prod logs api` (most commonly `JWT_SECRET` < 32 bytes or mismatched `POSTGRES_PASSWORD` in `DATABASE_URL`).
- **CD SSH step fails:** Confirm `VPS_SSH_KEY` has no extra trailing spaces/missing newline and `/home/deploy/.ssh/authorized_keys` has `chmod 600`.
