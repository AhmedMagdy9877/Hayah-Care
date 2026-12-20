# Hayah Care | حياة كير

Arabic home-care service website, FastAPI backend and administration dashboard. The project uses PostgreSQL, Redis and Alembic. The folder remains named NursingAPI for compatibility with existing commands.

## Patient-care extension — 20 December 2026

The care portal has three main entry points: administration, nursing and patient/family. Administration creates patients/accounts and assigns consented permissions. Nursing has daily/handover sheets, prescribed medication schedules with one-click Done, vitals and a 24-row hourly fluid chart with totals. Family views remain permission-filtered and approval-controlled. Existing doctor/therapist accounts use the same portal. Authorized orders, immutable corrections, 12-hour rosters, service requests, private results, audit and notifications remain supported. No AI or automated diagnoses are included.

The API now serves the frontend itself. From this exact working directory:

```powershell
Set-Location "C:\Users\TEBA\Downloads\NursingZone\HayahCare_phase1\NursingAPI"
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/`, `http://127.0.0.1:8000/admin.html`, or `http://127.0.0.1:8000/care.html`. Keep the existing `.env` private and unchanged. Migrate only a reviewed, backed-up database; never run pytest against `hayah_phase1_dev` or `Nursing_Zone`.

The administration owner can configure Twilio and explicitly send a test from **إعداد SMS**. Credentials persist in the ignored private `var/care-notifications.json`, not the original `.env` or browser responses. Process environment settings override the private file. An approved webhook adapter must return JSON with `accepted: true`; HTTP success alone is insufficient. Saving an enabled provider activates automatic notifications and can incur provider charges. Real SMS delivery is not verified without an actual configured account/sender/credit and a phone test. WhatsApp requires an official approved Twilio content template and credentials. The in-process delivery worker stores acceptance/unknown/revocation status, never includes clinical details, and does not automatically retry uncertain sends. Provider acceptance is not proof of delivery. Visit-reminder lead time is unset until configured; clinical intervals/thresholds and the daily fluid-period start require medical authorization. Uploads must use persistent private storage in a real deployment.

`python -m scripts.care_backup backup <new-archive.hayah>` creates a password-encrypted PostgreSQL/document archive. Supply the encryption password privately via a prompt or `CARE_BACKUP_PASSWORD`. Add `--container hayah-phase1-pg` for the local Docker database. Restore is deliberately restricted to a separate empty database whose name contains `test`; it never overwrites existing tables. Preserve the encryption password separately from the archive.

The latest isolated regression suite passed 103 tests; frontend syntax and care-control references also passed. Interactive browser golden paths and actual SMS delivery remain unverified. A separate populated synthetic review is running locally on port 8001, not on the development database. See the current dated section of [REPORT.md](REPORT.md) and [HOW_TO_OPEN_AND_DEPLOY.md](HOW_TO_OPEN_AND_DEPLOY.md) for opening steps, private/synthetic account distinctions and deployment limitations. The Phase 1 notes below are historical and do not describe the new extension.

## Phase 1

- Service categories, area-specific prices, transport fees and address details.
- Staff profiles, credentials, working hours, time off and public CV selection.
- Staff assignment, conflict detection, a daily schedule and free slots.
- The customer can request a staff member. The administration team confirms availability.
- The service duration default is limited to 720 minutes. The 24-hour nursing default is unset.
- No AI, symptom questionnaire, payments, customer accounts, nursing reports or alarms were added.

The client requested cash and online payments. The brief places payments in a future phase, with cash first. This version does not collect payments or record payment status.

See [REPORT_PHASE1.md](REPORT_PHASE1.md) for the exact results, limitations and outstanding decisions.

## Open locally on Windows

1. Open PowerShell and go to the project folder.

   ```powershell
   Set-Location "C:\Users\TEBA\Downloads\NursingZone\NursingAPI"
   ```

2. If the virtual environment does not exist yet, create it and install dependencies.

   ```powershell
   py -3.13 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
   ```

3. Start PostgreSQL and a separate Redis instance for the demo. In pgAdmin, create a new database named hayah_demo_test under Databases. Leave the existing Nursing_Zone database untouched. In the first PowerShell window, set the connection values for the demo services. These values apply to that window and override .env without editing it.

   ```powershell
   $env:DATABASE_URL = "postgresql+psycopg://APP_USER:APP_PASSWORD@127.0.0.1:5432/hayah_demo_test"
   $env:REDIS_URL = "redis://127.0.0.1:6379/0"
   ```

   Substitute your demo service addresses, database name and connection values. The application also needs its existing application settings. The archive does not contain your .env. Keep database connection details out of frontend files.

4. For a **new, empty demo database only**, apply the migrations and add the catalog. Do not run these commands against the existing Nursing_Zone database.

   ```powershell
   .\.venv\Scripts\python.exe -m alembic upgrade head
   .\.venv\Scripts\python.exe -m scripts.seed
   .\.venv\Scripts\python.exe -m scripts.seed_catalog_v2
   ```

   The catalog v2 seed adds missing entries and fills empty categories. It leaves existing prices and titles unchanged. Existing installations should be backed up and reviewed before any migration or seed.

5. Start the API in the first PowerShell window.

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```

6. Open a second PowerShell window in the same folder and start the frontend.

   ```powershell
   Set-Location "C:\Users\TEBA\Downloads\NursingZone\NursingAPI"
   .\.venv\Scripts\python.exe -m http.server 3000 --bind 127.0.0.1 --directory frontend
   ```

7. Open [the website](http://localhost:3000/), [the admin dashboard](http://localhost:3000/admin.html), and [the API health page](http://127.0.0.1:8000/health). Sign in with an existing dashboard account. There is no default email or password.

Keep both windows open while using the site. Press Ctrl+C in each window to stop it.

## Use the dashboard

1. In site settings, enter the confirmed Hayah Care contact details, hours and branding.
2. In services and prices, set the service price, transport and supply details. Use area prices for exceptions.
3. In **الطاقم**, enter staff profiles, link services and areas, and set working hours and time off. Publish a profile only after the person has agreed to the displayed details.
4. Open a request to review its address and preferred staff member. Assign a staff member and time.
5. In **الجدول**, review the daily schedule and unassigned requests.

Public prices without an amount display **السعر عند الطلب**. A preferred staff member is a request, with confirmation handled by the administration team.

## API overview

All paths below are under /api/v1.

| Area | Paths |
| --- | --- |
| Public catalog | GET /services/, /service-categories/, /areas/, /quote/?service_id=…&area_id=… |
| Public staff | GET /staff/?service_id=…&area_id=…&available=now, /staff/{id} |
| Requests | POST /requests/ |
| Catalog administration | GET/POST /admin/categories/, PATCH /admin/categories/{id}, GET/PUT /admin/services/{id}/area-prices |
| Staff administration | /admin/staff/, /admin/staff/{id}, /credentials, /services, /areas, /availability, /time-off |
| Scheduling | GET /admin/schedule/, GET /admin/staff/{id}/free-slots/, PATCH /admin/requests/{id}/assignment |
| Assignment override | PATCH /admin/requests/{id}/assignment/override |

## Client preview and hosting

The client needs a hosted URL to access the site from another device. A preview can use a static host for the files in frontend, an application host for FastAPI, and separate staging PostgreSQL and Redis services.

1. Create an isolated staging environment with synthetic data and deploy the backend there.
2. Start the API with uvicorn app.main:app --host 0.0.0.0 --port $PORT on a host that supplies PORT.
3. Set API_BASE_URL in frontend/config.js to the hosted API base URL and publish the frontend directory.
4. Have the hosted frontend and API origin settings reviewed so the browser can connect. Confirm the hosted site and its API health page open from another device. Submit a clearly marked test request and check it in the staging dashboard.
5. Once the final domain is known, change the social image URL in frontend/index.html to the absolute HTTPS URL of share.png.

No hosting, deployment or external account changes were performed. Confirm the business details and obtain an appropriate production review before handling real customer information.

## Testing and migrations

The Phase 1 functional tests were run with disposable PostgreSQL and Redis instances. The report lists the selected commands and results. Test fixtures clear data, so use only a separate test database and Redis database 15. Never point tests at customer data.

The migration proof script requires a **new, empty** database named hayah_phase1_upgrade_test. It exercises upgrade and downgrade with synthetic baseline rows. Run it only with the intended isolated test configuration.

```powershell
.\.venv\Scripts\python.exe -m scripts.prove_phase1_migrations
```

The older [REPORT.md](REPORT.md) records earlier phases. The earlier opening and preview guides may describe older draft-mode behavior. Current public prices and branding are described above.

