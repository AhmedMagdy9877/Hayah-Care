# Open, configure, and share the website

## Current patient-care extension — 20 December 2026

Work only from `C:\Users\TEBA\Downloads\NursingZone\HayahCare_phase1\NursingAPI`. Start one server, which serves the website, administration dashboard and care portal together:

```powershell
Set-Location "C:\Users\TEBA\Downloads\NursingZone\HayahCare_phase1\NursingAPI"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/`, `http://127.0.0.1:8000/admin.html`, and `http://127.0.0.1:8000/care.html`. Administration signs in through the existing admin page, then selects **ملفات المرضى** and **المتابعة بحساب الإدارة**. Nurse/family/doctor/therapist accounts sign in through the care portal. Only administration creates these accounts and grants patient access. One active designated family member is allowed, with documented consent; revocation takes effect immediately. Keep generated credentials in the ignored private `var` directory, not in frontend files or Git. Local `.local` email identifiers are login names, not newly created email inboxes.

The version verified on 20 December 2026 uses the authorized `hayah_phase1_dev` database. The private login and backup-password file is `var/care-credentials-20261220T125746.env`; administration uses `admin@hayah-care.local` and the nurse uses `nurse@hayah-care.local`. Read passwords locally from that ignored file, not from synthetic test accounts. The nurse currently has no patient grants. The pre-migration encrypted archive is `var/before-patient-care-20261220T125746.hayah`. The original `.env` was not changed.

Do not start a second server on port 8000 if a preview is already running. A synthetic preview and the real development database are separate; credentials created for one do not log into the other. The current report identifies which server/database was actually verified.

For a free synthetic preview, the repository includes `render.yaml`. Supply separate hosted PostgreSQL/Redis URLs, a public HTTPS CORS origin, and a new production secret. Run reviewed migrations with the migration-owner connection before starting the API. Do not expose local PostgreSQL/Redis ports. The unified server avoids a separate frontend API-origin configuration.

**Free-hosting limitation:** Render free services lose local uploads on restart/redeploy and spin down after inactivity; free PostgreSQL expires after 30 days. Do not use this setup for real patient documents or dependable reminders. Production requires persistent private document storage, reliable background processing, backups, and an approved retention policy. No provider deployment is claimed merely because this configuration exists.

Cloudflare's static frontend must point to an actual public HTTPS API or proxy `/api` to that API; it must never point to a visitor's `127.0.0.1`. Cloudflare Python Workers support FastAPI, but their package runtime differs from CPython; this app's binary database/image/encryption packages, private filesystem and ongoing worker have not been ported or verified there. Publishing only the static frontend is not a backend deployment.

SMS credentials are absent until supplied privately for Twilio or an approved gateway webhook. WhatsApp requires an official approved non-sensitive content template and provider credentials. No clinical details should be placed in that template. Do not use an unofficial WhatsApp session/bot. Optional visit-reminder timing remains unset until approved/configured. Check the care portal's administration notification status before expecting external messages.

References: [Render free-service limits](https://render.com/docs/free), [Cloudflare Python Workers](https://developers.cloudflare.com/workers/languages/python/), [supported Python package formats](https://developers.cloudflare.com/workers/languages/python/packages).

The instructions below are retained as historical guidance for the older standalone frontend.

This guide is for Windows PowerShell and the `NursingAPI` folder. The website and dashboard are separate pages in the same frontend. The database and Redis URLs belong in `NursingAPI/.env` locally or in the backend host's secret settings after deployment. Do not paste credentials into chat, screenshots, frontend files, Git, or the client preview.

## Open it on this computer

The frontend was opened during this review at [`http://localhost:3000/`](http://localhost:3000/). The admin login page is [`http://localhost:3000/admin.html`](http://localhost:3000/admin.html).

If the browser says it cannot connect, start the API and frontend again in two separate PowerShell windows:

1. Open PowerShell and run:

   ```powershell
   Set-Location "C:\Users\TEBA\Downloads\NursingZone\NursingAPI"
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```

2. Open a second PowerShell window and run:

   ```powershell
   Set-Location "C:\Users\TEBA\Downloads\NursingZone\NursingAPI"
   .\.venv\Scripts\python.exe -m http.server 3000 --bind 127.0.0.1 --directory frontend
   ```

3. Open `http://localhost:3000/`. To manage requests, open `http://localhost:3000/admin.html` and sign in with an owner/staff account.

Keep the PostgreSQL and Redis services running. If the API window reports a connection error, check the local service status in pgAdmin/Docker Desktop and verify the corresponding URLs in `.env` locally without sharing them. Do not run Alembic or tests against the saved `Nursing_Zone` database.

## Configure database, Redis, and keys

1. Keep the existing `.env` if it is already configured; never replace it with `.env.example`. Open it locally in VS Code. Do not send its values to anyone.
2. `DATABASE_URL` must use the SQLAlchemy driver and the app database, for example `postgresql+psycopg://APP_USER:URL_ENCODED_PASSWORD@127.0.0.1:5432/APP_DATABASE`. Use a dedicated application role with only the needed database/table/sequence permissions. Do not run the web app as PostgreSQL `postgres`.
3. `REDIS_URL` should point to the Redis service, for example `redis://:URL_ENCODED_PASSWORD@127.0.0.1:6379/0`. Use the password required by that Redis instance. Keep it bound to loopback for local use; do not expose Redis or PostgreSQL ports to the public internet.
4. Put a unique random value of at least 32 characters in `SECRET_KEY`. Generate it with a password manager or a trusted local random generator, then save it directly in `.env`; never reuse a database password or publish the key.
5. For local development, use `ENVIRONMENT=development` and `CORS_ORIGINS=http://localhost:3000`. Leave SMTP variables blank unless you intentionally set up email alerts. Save `.env`, then restart the API.
6. For any public deployment, use separate production database/Redis credentials and a different strong key. Set `ENVIRONMENT=production`; `CORS_ORIGINS` must be the exact public HTTPS website origin. Do not use local URLs or wildcards there.

The URL shape matters: percent-encode reserved characters in URL usernames/passwords (for example `@` becomes `%40`). Keep the Postgres URL's driver prefix `postgresql+psycopg://`. The API URL must never appear in `frontend/config.js` with credentials in it; only its public base URL belongs there.

## Create or use an admin account

There is no default email or password and no public sign-up. The login screen uses the accounts stored in the database configured by the API's `DATABASE_URL`.

If you have no owner account in the database you intend to use, create one from `NursingAPI` after confirming `.env` points to that exact database:

```powershell
Set-Location "C:\Users\TEBA\Downloads\NursingZone\NursingAPI"
\.venv\Scripts\python.exe -m scripts.create_admin --email you@example.com --name "Your Name" --role owner
```

The command prompts for a password; enter a unique password of at least 8 characters. Do not add `--password` because it can be saved in shell history. If the email already exists, the script stops instead of replacing its account. Then sign in at `http://localhost:3000/admin.html`. Use the dashboard's password-change page to update a password after signing in.

Do not guess credentials or reuse a sample test account. The isolated browser checks used temporary test accounts in a disposable database; they are not real admin credentials and cannot log into your real database.

## Let a client review it

The client needs a public HTTPS URL; `localhost` only works on your computer. A safe preview uses a private Git repository, a static frontend host, a separate staging PostgreSQL database, and a separate Redis-compatible service. The detailed Render setup is in [`DEPLOY_CLIENT_PREVIEW.md`](DEPLOY_CLIENT_PREVIEW.md). It is a guide only; no deploy or Git push was performed.

At a high level:

1. Create a private Git repository from `NursingAPI` after checking that `.env`, `.venv`, database dumps, and customer data are excluded.
2. Create staging-only PostgreSQL and Redis/Key Value services. Do not connect the client's preview to the local `Nursing_Zone` data.
3. Deploy the FastAPI service from the `NursingAPI` folder using `pip install -r requirements.txt`, start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, and health path `/health`.
4. Add database, Redis, random secret, production environment, and exact CORS origin as private backend environment variables. Run Alembic against the new empty staging database once using its migration-owner URL; keep the web app's runtime DB role restricted.
5. Deploy `frontend` as a static site. Set `frontend/config.js`'s `API_BASE_URL` to the API's public HTTPS base URL; keep `DRAFT_MODE: true` for review. Set `CORS_ORIGINS` to the static site's exact origin and redeploy the API.
6. Verify the client's HTTPS site and its `/health` response, and submit only a clearly identified staging request. Preview links can be opened by anyone who receives them; publish no genuine customer data.
7. Before production, get owner approval for prices, service areas, business contact details, hours, wording, and the social share image's final domain. Switch to `DRAFT_MODE: false` only after those values are confirmed. Rotate the PostgreSQL password shown in the supplied screenshot before putting that account or server on the internet.

The `og:image` metadata currently contains `https://YOUR-DOMAIN/share.png`. Replace that placeholder with the real HTTPS image URL after choosing the final domain. The generated image can be rebuilt from `NursingAPI` with `python -m scripts.make_share_image` (Pillow is a development-only dependency).
