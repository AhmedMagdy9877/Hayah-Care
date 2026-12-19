# Publish a private client preview

This project has a static HTML/CSS/JS frontend and a FastAPI backend. To let a client open it from another device, publish the frontend and API to a hosting provider and connect them to separate hosted staging services. This guide uses Render; do not expose your laptop's PostgreSQL or Redis ports to the internet. The steps below are instructions only; no service was deployed from this workspace.

Keep this as a **staging preview** until the business owner confirms the real prices, phone/WhatsApp details, hours, service area, and public wording. The frontend currently has `DRAFT_MODE: true`, which is appropriate for review.

## 1. Prepare a private Git repository

Render deploys from a Git provider. Create a **private** GitHub repository and upload the project source. The app is in the `NursingAPI` directory. Do not upload `NursingAPI/.env`, database dumps, passwords, or real customer data. The included `.gitignore` excludes `.env` and `.venv`; check the files selected for the first commit before pushing. Use `NursingAPI/.env.example` only as a list of variable names and local examples.

## 2. Create isolated staging data services

In Render, create a PostgreSQL database and a Redis-compatible Key Value service in the same region as the API. Use **staging-only** data and credentials; never copy real customer requests into a client preview. Keep the database and Redis on their private/internal connection URLs. Render recommends the internal Postgres URL for services in the same region. Select plans with storage/retention appropriate to the length of the review; check the current plan limits before relying on preview data.

For a secure runtime setup, use one database role for migrations and a separate restricted role for the running API. Set default privileges for the migration owner so newly created tables/sequences are also usable by the runtime role. The runtime role needs only database connect, schema usage, table select/insert/update/delete, and sequence usage/select/update. Do not run the API as a database superuser.

## 3. Deploy the API as a Render Web Service

Create **New > Web Service**, connect the private repository, and set:

| Setting | Value |
| --- | --- |
| Root Directory | `NursingAPI` |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Health Check Path | `/health` |

Add these variables under the service's Environment settings. Copy the actual internal URLs from the Render dashboards; do not put credentials into source files.

| Variable | Value |
| --- | --- |
| `DATABASE_URL` | Internal PostgreSQL URL using the restricted runtime role, with the SQLAlchemy driver prefix `postgresql+psycopg://` |
| `REDIS_URL` | Internal Redis-compatible URL; use the authenticated URL if authentication is enabled |
| `SECRET_KEY` | A newly generated, long random secret used only by this hosted staging app |
| `ENVIRONMENT` | `production` (even for the staging host; use production startup validation and hidden API docs) |
| `CORS_ORIGINS` | The exact HTTPS origin of the static site, added in step 4 (no trailing path) |
| `APP_TIMEZONE` | `Africa/Cairo` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` |
| `ADMIN_DASHBOARD_URL` | `https://<static-site-host>/admin.html` (optional email notification link) |

The app has no default admin login and no public sign-up. After creating the service, create the first owner once against this staging database using the deployed API environment and the `scripts.create_admin` command in a private service shell or approved one-time job. The command prompts for the password; do not place it in a command argument, deploy log, source file, or chat. Create a separate production owner later; do not reuse the staging account/password.

Email alerts are optional and stay off unless both `SMTP_HOST` and `NOTIFY_EMAIL_TO` are set. If enabled, also set `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_STARTTLS`, and `NOTIFY_MAX_PER_HOUR` as private service environment variables. The message intentionally excludes customer name, phone, and notes.

Keep a separate `MIGRATION_DATABASE_URL` environment variable containing the migration-owner connection URL. On a Render plan that supports pre-deploy commands, set the API's **Pre-Deploy Command** to:

```bash
DATABASE_URL="$MIGRATION_DATABASE_URL" alembic upgrade head
```

This temporarily gives Alembic the migration URL for that command; the running API continues to use its restricted `DATABASE_URL`. Render documents pre-deploy commands for migrations and notes they are available on paid web services, private services, and background workers. If the chosen plan does not support pre-deploy commands, run the migration once through an approved deployment shell/job with the migration URL, then keep the API's runtime URL restricted.

The internal Render Postgres URL may start with `postgresql://`. Change only the scheme to `postgresql+psycopg://` for this project's SQLAlchemy driver, preserving the rest of the URL and any query string. Keep every URL private.

## 4. Deploy the frontend as a Static Site

Create **New > Static Site**, connect the same private repository, and set:

| Setting | Value |
| --- | --- |
| Root Directory | `NursingAPI` |
| Build Command | Leave empty (the frontend is plain static files) |
| Publish Directory | `frontend` |

After both services deploy, copy the API's HTTPS URL (for example, `https://nursingzone-api.onrender.com`) into `NursingAPI/frontend/config.js` as `API_BASE_URL`. Keep `DRAFT_MODE: true` for client review. Commit and push this change; Render will redeploy the static site. Set `CORS_ORIGINS` on the API to the static site's exact HTTPS origin (for example, `https://nursingzone-preview.onrender.com`) and redeploy the API.

The API URL and CORS origin must match the deployed services exactly. The site is public to anyone with its URL unless you add access protection at the host or application layer, so do not include private client or patient data in the preview.

## 5. Verify the client link

Open the static site's HTTPS URL from a phone or another network. Confirm:

1. The site loads and service/area/site content appears.
2. The browser Network panel shows API requests succeeding, without CORS errors.
3. `https://<api-service>.onrender.com/health` returns `{"status":"ok","database":true,"redis":true}`.
4. Submit only a clearly marked staging/demo request and confirm it appears in the staging database. Then remove that demo row through the app/admin tools if appropriate.
5. Send the client the **static site URL**, plus the API `/health` URL if they need to verify the connection. A clearly labeled preview request will remain in the staging database; this admin dashboard has no delete-request action, so delete the staging database when the review is finished if you need to remove all preview records.

When the client approves the content, replace draft prices and contact details with confirmed values, replace `https://YOUR-DOMAIN/share.png` in `frontend/index.html` with the final absolute HTTPS share-image URL, and set `frontend/config.js` to the API's HTTPS base URL and `DRAFT_MODE: false`. Review production security and backups, and use production database/Redis services with separate credentials. Create a production owner account using the private production runtime environment. The password visible in the supplied pgAdmin screenshot should be changed in PostgreSQL before any public production launch; the app's local runtime already uses a separate restricted role.

## References

- [Render Static Sites](https://render.com/docs/static-sites)
- [Render FastAPI deployment](https://render.com/docs/deploy-fastapi)
- [Render deploy commands and pre-deploy migrations](https://render.com/docs/deploys)
- [Render Postgres connections](https://render.com/docs/postgresql-creating-connecting)
- [Render Key Value](https://render.com/docs/key-value)
