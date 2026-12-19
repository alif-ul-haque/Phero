# Phero Production Deployment Guide (Azure VM + GHCR + Nginx + CD + Vercel)

This guide covers setting up the Phero backend on an **Ubuntu 24.04 LTS Azure VM** using the **GHCR-published Docker image** (`ghcr.io/alif-ul-haque/phero-backend:main`), **Nginx + Let's Encrypt** for HTTPS, auto-deploy from `main` via **GitHub Actions**, and connecting the **Vercel** frontend (`phero-rho.vercel.app`).

> **Local development:** Production `docker-compose.yml` has no `build:` section and pulls from GHCR. For local builds from source, use `make up` or `docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build`.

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

SSH into the VM as `ubuntu` (or your VM admin user), then run `vps_setup.sh`:

```bash
curl -fsSL https://raw.githubusercontent.com/alif-ul-haque/Phero/main/infra/scripts/vps_setup.sh -o vps_setup.sh
sudo bash vps_setup.sh
rm vps_setup.sh
```

What `infra/scripts/vps_setup.sh` configures:
- Installs Docker Engine and the Docker Compose plugin
- Enables `ufw` allowing ports `22/tcp`, `80/tcp`, and `443/tcp`
- Enables `unattended-upgrades` for automatic OS security patches

If your VM user (`ubuntu`) is not yet in the `docker` group:

```bash
sudo usermod -aG docker ubuntu
# Log out and back in so group membership takes effect
```

---

## 4. Clone Repo & Create `.env` on the VM

As `ubuntu` on the VM:

```bash
git clone https://github.com/alif-ul-haque/Phero.git ~/Phero
cd ~/Phero
cp .env.example .env
chmod 600 .env
```

Edit `~/Phero/.env` and set production values (never commit `.env`):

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

## 5. Authenticate VM to GHCR (Private Package)

Docker stores registry credentials **per Linux user** in `~/.docker/config.json`. Run `docker login ghcr.io` as the **same Linux user** configured in `VPS_USER` (for example, `ubuntu`):

1. Create a GitHub Personal Access Token (classic) with the **`read:packages`** scope.
2. On the VM as `ubuntu` (not `sudo`), log in without leaving the token in shell history:

```bash
read -rsp "GHCR PAT: " GHCR_PAT && echo
printf '%s' "$GHCR_PAT" | docker login ghcr.io -u <GITHUB_USERNAME> --password-stdin
unset GHCR_PAT
```

> If you ever switch `VPS_USER` to `root`, you must run `docker login ghcr.io` as `root` as well so `/root/.docker/config.json` has credentials.

---

## 6. Pull & Start Backend Containers

On the VM as `ubuntu`:

```bash
bash ~/Phero/infra/scripts/deploy.sh
```

Verify locally on the VM:

```bash
curl -fsS http://127.0.0.1:8000/healthz
curl -fsS http://127.0.0.1:8000/readyz
```

---

## 7. Configure Nginx & HTTPS

Run `nginx_setup.sh` on the VM with `sudo` (pass your domain and email for automatic Let's Encrypt TLS):

```bash
sudo CERTBOT_EMAIL=<you@example.com> bash ~/Phero/infra/scripts/nginx_setup.sh api.<your-domain>
```

Test HTTPS from your laptop:

```bash
curl -fsS https://api.<your-domain>/healthz
curl -fsS https://api.<your-domain>/readyz
```

---

## 8. GitHub Actions Auto-Deploy (`cd.yml`)

Create a dedicated SSH keypair for GitHub Actions (on your laptop):

```bash
ssh-keygen -t ed25519 -C "github-cd-phero" -f ~/.ssh/phero_cd_ed25519 -N ""
```

Add the **public** key (`~/.ssh/phero_cd_ed25519.pub`) to `/home/ubuntu/.ssh/authorized_keys` on the VM (`chmod 600`).

In GitHub (**Repo → Settings → Secrets and variables → Actions**), add these **Repository secrets**:

| Secret | Value |
|---|---|
| `VPS_HOST` | `<AZURE_VM_PUBLIC_IP>` (or `api.<your-domain>`) |
| `VPS_USER` | `ubuntu` (must match the user logged into `ghcr.io` on the VM) |
| `VPS_SSH_KEY` | Full private key contents from `~/.ssh/phero_cd_ed25519` |
| `API_DOMAIN` | `api.<your-domain>` |

On every push to `main`, `.github/workflows/cd.yml`:
1. Builds `infra/docker/backend.Dockerfile` and pushes `ghcr.io/alif-ul-haque/phero-backend:main` and `:sha-<commit>` using `GITHUB_TOKEN`.
2. After the push succeeds, SSHes into the VM as `${{ secrets.VPS_USER }}` and runs `~/Phero/infra/scripts/deploy.sh` (which pulls the image and restarts services without building).
3. Smoke-tests `https://<API_DOMAIN>/readyz`.

---

## 9. Load the Sample Data

A new server is empty: nobody can log in, not even with the demo accounts. Load the sample data **before** the website uses this server. On the VM:

```bash
cd ~/Phero
docker compose exec -T api python -m phero.infrastructure.db.seed   # adds what is missing, deletes nothing
bash infra/scripts/demo_reset.sh --capture                          # save it as the demo snapshot
```

Check it (this should print `200`):

```bash
curl -s -o /dev/null -w '%{http_code}\n' -H 'Content-Type: application/json' \
  -d '{"email":"admin@phero.example","password":"phero-admin"}' https://api.<your-domain>/api/v1/auth/login
```

Before a show, `bash infra/scripts/demo_reset.sh` brings the snapshot back. It **removes** everything that came in after it.

> The demo passwords are in our public README, and with `SMS_PROVIDER=console` the login codes are shown on the screen. So this server must hold sample data only, never data of real people.

---

## 10. Vercel Frontend Configuration

The address of the server is in `mockup/.env.production`. Vercel reads it at every build, so a push to `main` is enough. A variable `VITE_API_URL` in **Vercel → Project Settings → Environment Variables** wins over the file.

To take the website off the server quickly, set `VITE_DATA_MODE` to `local` there and click **Redeploy**. The site then runs alone in the browser.

---

## Troubleshooting

- **`unauthorized` / `denied` on `docker compose pull`:** Verify you ran `docker login ghcr.io` as the same user set in `VPS_USER` (`ubuntu`), and that the PAT has `read:packages`.
- **Nginx / Certbot fails:** Check Azure NSG inbound rules (ports 80 and 443 open), `sudo ufw status`, `dig +short api.<your-domain>`, and `sudo nginx -t`.
- **API fails to start in prod:** Check `docker compose logs api` in `~/Phero` (most commonly `JWT_SECRET` < 32 bytes or mismatched `POSTGRES_PASSWORD` in `DATABASE_URL`).
- **CD SSH step fails:** Confirm `VPS_USER` is `ubuntu`, `VPS_SSH_KEY` has no extra trailing spaces, and `/home/ubuntu/.ssh/authorized_keys` has `chmod 600`.
