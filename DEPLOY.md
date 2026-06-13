# Deploy Meal Picker

The bot normally runs as a background worker. For Render Web Services, the included `myserver.py` opens a small health-check endpoint on Render's `PORT` while the Discord bot runs in the same process.

## Required secret

Set this in the hosting dashboard or in a private server-only `.env` file:

```env
DISCORD_TOKEN=your_new_token
```

Recommended production settings:

```env
GUILD_ID=
SYNC_GLOBAL=true
BOT_STATUS=สุ่มเมนูอร่อย ๆ 🍮
DATABASE_PATH=data/food_bot.db
```

Never upload the real `.env` file. The included `.env.example` is safe to upload because it contains no credentials.

## Check before deployment

```bash
python -m scripts.check_deploy
```

On Windows, create a clean upload archive with:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_deploy_package.ps1
```

This creates `meal-picker-deploy.zip` without `.env`, SQLite data, logs, virtual environments, or Python cache files.

## Docker deployment

1. Install Docker and Docker Compose on the server.
2. Upload the project without `.env`, `.venv`, `data`, logs, or Git history.
3. Create a private `.env` on the server and add the new Discord token.
4. Start the worker:

```bash
chmod 600 .env
docker compose up -d --build
```

Useful commands:

```bash
docker compose logs -f meal-picker
docker compose restart meal-picker
docker compose down
```

The named volume `meal-picker-data` keeps SQLite data across container rebuilds. Do not delete this volume unless you intentionally want to reset favorites, history, and admin changes.

## Platform worker deployment

For a service that supports process types, select a **Worker/Background Worker** and use:

```text
python bot.py
```

The included `Procfile` declares the same worker command. Configure a persistent disk mounted at the project's `data` directory when the platform uses an ephemeral filesystem.

## Render Web Service

The repository includes `render.yaml` and a health endpoint at `/health`.

For an existing Render Web Service, use:

```text
Build Command: pip install -r requirements.txt
Start Command: python bot.py
Health Check Path: /health
```

Set `DISCORD_TOKEN` in Render's Environment settings. Do not add a `PORT` value manually; Render provides it automatically.

The free Web Service filesystem is temporary. SQLite favorites, history, and admin changes can reset after a restart or redeploy. Persistent disks are available only on paid Render services; mount one at `/app/data` for Docker or use a managed database when persistence is required.

## Linux systemd deployment

For a Python virtual-environment deployment, use `deploy/meal-picker.service.example` as a template. Keep secrets in `/etc/meal-picker.env`, make it readable only by root and the service account, then enable the service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now meal-picker
sudo journalctl -u meal-picker -f
```

Only one bot process should run with a token at a time.
