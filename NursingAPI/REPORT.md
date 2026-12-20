# Hayah Care implementation report

## Revised three-interface workflow — 20 December 2026

### What changed after the client transcript review

- Reworked the same care portal around three main entry points: administration, nursing and patient/family. Existing doctor/therapist permissions remain within the same portal, not additional public dashboards.
- Added role-specific home screens with assigned patients, recent/approval-pending reports, nursing shifts and visits. Administration has a visible create-patient → account → assignment/consent setup flow; its valid existing admin session opens care administration automatically.
- Added account name/phone editing and an explicit patient selector for access assignment. An unassigned nurse now gets a clear explanation and refresh action instead of a blank generic patient viewer. No patient, consent or clinical order was fabricated in the development database.
- Added one-click **Done** to the prescribed medication schedule, with recorded status, recorder/time and immutable corrections. Nursing quick actions open daily/handover sheets, vitals and fluid recording.
- Split vitals and fluids into practical views. The fluid chart has 24 hourly table rows and an intake/output/net totals footer; unrecorded hours use **—**, and recorded zero amounts remain distinguishable. An explicit or medically authorized reporting start is still required.
- Replaced the care styling with a compact responsive Arabic/English quiet workspace, clear selected-patient states, useful empty states and tables. Existing service administration remains linked.
- Added owner-only private SMS configuration and an explicitly confirmed test-message action. Twilio credentials are never returned to the browser/audit payloads; the separate ignored JSON file does not change the original `.env`. Server environment settings retain priority. Account/admin phone updates requeue only missing-phone notifications, not unknown/accepted submissions.
- Fixed international/Egyptian phone normalization and provider acknowledgement checks. Twilio requires a message SID and an accepted submission status; webhook adapters must return `accepted: true`. Known provider rejection is distinguished from uncertain transport outcomes. Acceptance remains distinct from actual delivery; unknown sends are never automatically retried.
- Replaced the outdated opening instructions with the current local workflow, separate synthetic-preview credentials, SMS configuration/testing steps and explicit deployment limitations.

### Verification of this revision

```text
103 passed, 1 warning in 49.50s
StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.
```

The suite ran only on isolated `hayah_care_test_*` PostgreSQL and authenticated Redis DB 15. Both safety guards remain. New tests cover owner/non-owner SMS permissions, secret non-disclosure/private persistence/original-env preservation, server environment priority, explicit test-send confirmation, Twilio/webhook response handling, HTTP failure classification, WhatsApp normalization/acknowledgement, account phone updates, admin phone delivery, no retry of unknown messages, permission-filtered dashboards, report approval and hourly recorded-zero handling. No real provider request was made by these mocked transport tests.

- All frontend scripts passed JavaScript syntax checks. All 32 constant care-control references matched the rewritten HTML.
- The restarted actual development server on port 8000 returned healthy database/Redis status. Existing private admin/nurse logins were verified without displaying passwords; the nurse still has zero real patient grants. Automatic processing is enabled, but SMS remains unconfigured.
- A separate synthetic preview on port 8001 uses a distinct test database and Redis DB 15, with external messaging disabled. Its authorized nurse API returned one assigned fake patient, two reports, one shift, one scheduled medication row and 24 fluid hours: intake 700 mL, output 400 mL, recorded net 300 mL. It did not seed the development database. This local review fixture is not included as a production deployment/seed service in the delivery archive.
- Qoder Browser loaded the revised login screen without console errors and filled the synthetic login inputs. Its surface remained hidden; native language/login clicks and keyboard submission did not send the expected requests. Interactive admin/nurse/family golden paths, mobile visual review and screenshots remain **NOT VERIFIED**. No scripted click or alternative browser was used to bypass the hidden-surface restriction.

### Remaining external prerequisites

No real SMS/WhatsApp was sent or delivery verified: actual provider credentials, credit/sender activation or connected SIM hardware were not supplied. The owner can now configure/test SMS through the portal instead of editing the original `.env`; saving an enabled provider can activate pending notifications and incur provider charges. Provider acceptance is not proof of delivery.

No new public backend or Cloudflare deployment is claimed. Hosting authentication and hosted PostgreSQL/Redis/secrets remain unavailable. The Render blueprint is synthetic-preview configuration only; it is not suitable for persistent patient documents or dependable reminders on its free tier.

The section below records the previous delivery and its earlier 77-test result; it is not the latest revision's verification.

## Previous patient-care delivery — 20 December 2026

### Scope delivered

Work was performed in `C:\Users\TEBA\Downloads\NursingZone\HayahCare_phase1\NursingAPI`, in the existing Hayah-Care repository. The older standalone project was not used. The client’s written answers govern this extension. No AI assistant, automated diagnosis, payment collection, or invented clinical thresholds were added.

- Added administration-created patient/family, nurse, doctor and physiotherapist accounts, password changes/recovery, suspension and immediate care-session invalidation.
- Added assigned-patient access with explicit revocable permissions, documented consent and one active designated family member. Family lists disclose minimal patient identifiers; internal administration notes and raw measurement histories are hidden.
- Added authorized diagnoses and treatment orders, prescribed dose schedules and manual administration statuses. Original reports/administrations remain preserved when corrected, with a required reason, actor and audit history. Family medication lists contain prescriptions current on the configured local date, not expired/future orders.
- Added daily nursing reports, end-shift handovers, vitals, pain/observations, hourly intake/output, 24-hour averages and fluid summaries, history/search and graphs. Clinical intervals/thresholds and the fluid-period start remain unset until an authorized care plan specifies them; an explicit reporting start can be supplied instead.
- Added 12-hour nursing rosters, overlap checks and attendance/departure. Administration can cancel an existing shift after the nurse’s access is revoked without granting access again.
- Added doctor, VAC, feeding-tube, allergy, physiotherapy, radiology, laboratory and home-visit requests; assignment/confirmation/status workflows; assigned-therapist progress; and private PDF/image results with administration approval before family visibility.
- Added audit records, persistent in-system notifications, delivery status visibility, and automatic configured SMS/official WhatsApp submission. Ordinary SMS wording is generic and excludes clinical details. Permission is rechecked before submission; uncertain sends are not automatically retried. Provider acceptance is not proof of delivery. Upcoming-visit lead time is unset until configured.
- Added a responsive Arabic/English care portal, existing-admin-session access, administration overview/account/permission controls, report approval, monitoring graphs, request forms and private downloads. Existing public/admin pages remain available. Some audit/record labels still fall back to English; this is not a claim of complete bilingual coverage across the old website.
- Unified the website, administration and care portal under FastAPI. Hosted frontend configuration no longer points to a visitor’s loopback address. Added an encrypted database/document backup utility and a free Render configuration for synthetic previews only.

### Database, backups and private accounts

The user-authorized `hayah_phase1_dev` database on `127.0.0.1:5439` was backed up before applying additive revision `e5a8c1f64350`, following `d4f7b0e53240`. It adds ten care tables; older migrations were not changed. A before/after comparison verified that every pre-existing application row was unchanged; only Alembic’s migration-version record advanced. The older `Nursing_Zone` database was not touched. No pytest, test seed, TRUNCATE or Redis flush was run against the development database.

- Encrypted pre-migration archive: `var/before-patient-care-20261220T125746.hayah`.
- Private environment-style credentials: `var/care-credentials-20261220T125746.env`. This contains the backup password and the newly created administration/nurse login values; it is intentionally excluded from Git and delivery archives. The original `.env` was not edited.
- Administration login identifier: `admin@hayah-care.local`; nurse identifier: `nurse@hayah-care.local`. These are local login identifiers, not newly provisioned email inboxes. Passwords were not printed or placed in frontend source. No real patient was created or assigned to the nurse.
- The development admin and nurse logins were verified through the running API, including care-role isolation and the nurse’s empty assigned-patient list.

Keep the encryption password separately from the archive. Restore remains restricted to a separate empty database whose name contains `test`; the utility never overwrites existing tables. This is an encrypted backup mechanism, not a configured backup schedule, retention policy or production disaster-recovery service.

### Verification actually performed

The full suite ran in a separate `hayah_care_test_*` PostgreSQL database with authenticated Redis DB 15 and external messaging disabled. Both test safety guards remain in place.

```text
77 passed, 1 warning in 55.84s
StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated; install httpx2 instead.
```

Coverage includes old application regressions; account/token separation; consent, permissions and revocation; family projections; immutable corrections/approvals/audit; authorized monitoring and half-open fluid periods; medication dates/times/statuses/snapshots; roster conflicts/attendance/revoked-nurse cancellation; service-specific inputs; appointment/physiotherapy progress; private uploads/downloads; notification privacy, idempotency, revocation and uncertain-send behavior; configured reminders; and encrypted archive integrity.

Additional verified checks:

- Upgrade/downgrade/upgrade of the care revision on the disposable database preserved every existing non-care row; Alembic check reported no new upgrade operations.
- Encrypted backup/restore into a fresh empty test database preserved every database row and every byte of the synthetic PDF/JPEG documents. Restoration uses the existing public schema in one transaction, avoiding a duplicate-schema failure.
- JavaScript syntax checks passed for all frontend scripts using the installed Qoder Electron Node runtime.
- The current development server returned HTTP 200 for `/`, `/admin.html` and `/care.html`; `/health` returned `status=ok`, `database=true`, `redis=true`.
- Care login markup and script loading were inspected in Qoder’s Browser. Its surface remained hidden; native interactions did not produce the expected UI changes. Interactive login/dashboard golden paths, mobile visual review and screenshots are therefore **NOT VERIFIED**. API tests and syntax checks do not replace these browser checks.

### Open the verified local version

One server now serves the actual development database at `http://127.0.0.1:8000/`. Administration uses `http://127.0.0.1:8000/admin.html`, then **ملفات المرضى**; the nurse uses `http://127.0.0.1:8000/care.html`. Use the private file above for passwords, not the isolated synthetic preview accounts. The nurse has no patients until administration grants authorized access. Follow `HOW_TO_OPEN_AND_DEPLOY.md` to restart the server if necessary; do not start a second server on port 8000.

### External delivery and production limitations

The development notification status verified `worker_enabled=true`, `sms_configured=false`, `whatsapp_configured=false`, `visit_reminder_minutes=null`. Automatic processing is implemented, but no real SMS/WhatsApp submission or delivery is claimed. Supply gateway/Twilio credentials privately and obtain an approved official non-sensitive WhatsApp content template. Do not use an unofficial WhatsApp bot/session.

The repository’s `render.yaml` is configuration, not a completed deployment. Cloudflare authentication/deployment access and hosted PostgreSQL/Redis/secrets were not available to this session. No new public backend URL, Cloudflare redeployment or hosting success is claimed. A static Cloudflare site still needs a real public HTTPS API or `/api` proxy; changing its API origin alone does not host the backend.

Render free hosting is appropriate only for synthetic review: services sleep, local uploads disappear on restart/redeploy, and free PostgreSQL expires after thirty days. Real patient care needs persistent private document storage, reliable background processing, backups, monitoring, reviewed migration-owner/runtime roles, and an approved retention/privacy policy. The unchanged CPython app’s binary packages, filesystem and ongoing worker have not been ported or verified on Cloudflare Python Workers.

PDF upload checks cover size and file signature, not comprehensive malware scanning. Private downloads use attachment/no-store/nosniff/sandbox protections; production still needs document-security review. DST-sensitive dosing decisions, legal retention, organization branches and further clinical/business rules were not invented. Existing SMTP/Telegram request messages were not included in the new ordinary SMS/WhatsApp privacy review.

The historical report below describes earlier work and is not current evidence for this extension.

## Phase 0 — Baseline

- No Git repository was present in the project folder. Created a pre-change archive at `../NursingZone_phase0_baseline_2026-12-17.zip`. It excludes `.env`, `.venv`, Python bytecode, and test caches.
- The Python Playwright package is not installed in the project virtual environment (`playwright=False`); the browser Playwright interface was available for visual checks. Captured the unchanged public page at 390px and at the browser's maximum observed desktop width of 1280px. Both reported no horizontal overflow. An exact 1440px capture was **NOT RUN** because this browser surface capped the desktop viewport at 1280px. Captures were inspected in-session and were not saved as project files.
- Verified Redis database 15 was empty before testing. Ran the existing tests against an ephemeral PostgreSQL 16 container on `127.0.0.1:5543`, database `nursing_test`, plus the configured Redis credentials isolated to DB 15. The temporary PostgreSQL container was stopped and removed after the run. The saved `Nursing_Zone` database was not used.

### Baseline test command and output

PowerShell setup used a generated temporary PostgreSQL password, started `postgres:16` with database `nursing_test` bound only to `127.0.0.1:5543`, set `DATABASE_URL` to that test database, set `REDIS_URL` to the local `.env` Redis URL with path `/15`, then ran:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Actual output:

```text
24 passed, 1 warning in 10.69s
StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
```

No project source files have been changed for the requested work yet.

## Phase 1 — Backend

- Added `GET /api/v1/admin/users/` for any active signed-in admin/staff user. It returns only `id`, `full_name`, `role`, and `is_active`, case-insensitively ordered by name.
- Added `POST /api/v1/auth/change-password`. The current password is verified, new passwords must be 8–128 characters and differ from the current password, wrong current passwords return 400 `WRONG_CURRENT_PASSWORD`, and attempts are limited to five per admin per 15 minutes. Existing stateless JWTs remain valid until expiry.
- Added `ENVIRONMENT=development|production`. Production hides API docs and refuses placeholder signing keys or non-public/non-HTTPS CORS origins. This was tested using settings objects without editing `.env`.
- Added opt-in SMTP request notifications using FastAPI `BackgroundTasks`, a 10-second SMTP timeout, optional STARTTLS/login, and a Redis hourly limit. Email includes service, area, timestamp, and optional dashboard link only; it excludes requester name, phone, and notes. SMTP failure is caught and logged by exception type only, and does not change the 201 response.
- Updated `.env.example` and README for the new environment variables. No new third-party dependencies or schema changes were made.

### Phase 1 tests

The first expanded run exposed one case-order assertion mismatch (`1 failed, 37 passed`); the query and test were corrected to use case-insensitive alphabetical order. The follow-up run used the same isolated PostgreSQL 16 container + Redis DB 15 procedure from Phase 0 and passed:

```text
38 passed, 1 warning in 10.88s
StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
```

Checks added for admin list auth/privacy/order, password change/rate limit/login, production CORS/key/docs, notification opt-in/content/throttle/failure handling.

## Phase 2 — Admin dashboard

- Added `frontend/admin.html`, `frontend/admin.css`, and `frontend/admin.js`: Arabic RTL, responsive admin UI with session-only token storage, login/logout, request list/search/filters/pagination/details/history/status changes, assignment/scheduling/final price/notes, owner-only service/price, area and site editors, and password change.
- Admin pages include `noindex`; the public page does not link to the admin page. Admin DOM rendering uses `textContent`/DOM creation; static scan found no `innerHTML`, `insertAdjacentHTML`, `outerHTML`, `document.write`, `eval`, or inline `on*` handlers. Admin credentials are not displayed in the public page.
- Browser checks used temporary owner/staff accounts in the disposable `nursing_test` database. At 390px, requests, team, services, areas, site settings, trust/steps, and password screens had no horizontal overflow. A wrong password showed the expected Arabic error; a staff login hid prices, areas, and site settings. Backend tests verify staff-only route restrictions.
- E2E submitted a synthetic request from the public page, found it in admin, changed status and saw history, and saved assignment, schedule, final price, and internal notes. A price update appeared on the public pricing card after a full reload. A double-click on the price-save button produced exactly one `PATCH /api/v1/admin/services/1/price` request (HTTP 200) in the isolated API access log.
- Tested an HTML-like service title (`<img src=x onerror=alert(1)>`) on admin and public screens. It appeared literally as text, with zero injected `img` elements; restored the original test title afterward.
- Inspected each admin screen at phone width and the login at desktop width. The 390px widths did not scroll horizontally. Python Playwright is not installed; the browser Playwright interface was used for the UI checks.

## Phase 3 — Public launch polish

- Added `PRICE_ON_REQUEST_TEXT` to `frontend/config.js`. In launch mode, a missing price renders `السعر حسب الحالة والمنطقة`; draft-mode wording remains on the original path.
- In launch mode with no WhatsApp number, the public WhatsApp button and success CTA are hidden. The success/offline messages no longer tell customers to send through WhatsApp when that option is unavailable. Launch-mode browser checks found none of the eight prohibited draft strings in rendered text.
- Added Arabic description, Open Graph metadata (`website`, `ar_EG`), Twitter large-image metadata, and the absolute placeholder `https://YOUR-DOMAIN/share.png`. Added `scripts/make_share_image.py` and generated `frontend/share.png` at 1200×630 using the project logo and brand colors. Pillow 13.0.0 is a development-only dependency listed in `requirements-dev.txt`; it is not in production `requirements.txt`.
- Tested launch-mode with a configured test API, an unset WhatsApp number, a successful synthetic request, and an unavailable loopback API. The success and offline fallback did not show a WhatsApp action or draft wording. The native browser `input[type=date]` popup from the screenshot is not page CSS; the date field already sets `min` to the local current day and the API validates past dates. Browser locale controls the native popup format.

## Phase 4 — Final verification

The final suite ran through `scripts/_run_final_tests.ps1`. It started an ephemeral PostgreSQL 16 container with database `nursing_test` on loopback port 5544, used the configured Redis credentials on DB 15, disabled SMTP for the test server, ran pytest, then started a production-mode API smoke test against the same disposable database. The helper and container were removed/stopped after the run. Redis DB 15 was verified at 8 test keys after the browser checks and flushed back to 0; Redis DB 0 was not used.

Exact commands from `NursingAPI`:

```powershell
& .\scripts\_run_final_tests.ps1
```

The helper ran:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

For the production smoke it set temporary test-only environment values, then started:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8011
```

Other checks run from `NursingAPI`:

```powershell
node --check frontend\app.js
node --check frontend\admin.js
node --check frontend\config.js
.\.venv\Scripts\python.exe -m py_compile scripts\make_share_image.py
.\.venv\Scripts\python.exe -m scripts.make_share_image
```

### Final pytest output

```text
38 passed, 1 warning in 12.84s
StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
```

The production-mode smoke test returned:

```json
{"production_health":"ok; database=true; redis=true","docs":[404,404,404]}
```

`node --check frontend/app.js`, `node --check frontend/admin.js`, `node --check frontend/config.js`, `python -m py_compile scripts/make_share_image.py`, and the PNG dimension check all exited successfully. Image check: `PNG 1200x630 bytes=36052`.

### Acceptance table

| Check | Result | Evidence / limit |
|---|---|---|
| Baseline API suite on isolated `nursing_test` + Redis DB 15 | PASS | 24 passed, 1 warning in 10.69s. |
| Final API suite, including auth, role/privacy, services/site, public areas, requests, rate limits, cache, SMTP mocks, production settings, invalid tokens | PASS | 38 passed, 1 warning in 12.84s. |
| PostgreSQL + Redis connectivity in final isolated production-mode smoke | PASS | `/health`: database=true and redis=true. No saved `Nursing_Zone` database connection was opened. |
| Production docs routes hidden | PASS | `/docs`, `/redoc`, `/openapi.json` all returned 404. |
| Invalid production signing keys and unsafe CORS settings rejected | PASS | Config validation tests reject placeholder secrets and non-HTTPS/local/wildcard origins. Separate subprocess startup attempts for invalid configs were NOT RUN. |
| SMTP notification disabled by default; content/throttle/failure behavior | PASS | Mocked SMTP tests; no email was sent during verification. |
| Admin login, wrong-password feedback, owner/staff visibility | PASS | Wrong-password message verified in UI; staff sees no prices/areas/site controls. |
| Staff API access boundary | PASS | Test suite verifies manager routes return 403 to staff; staff may read safe user labels for assignment. |
| Request submit → admin list → status/history → assignment/schedule/price/notes | PASS | Browser E2E on disposable data. |
| Service price update appears publicly; double-click sends one save | PASS | Price visible after full page reload; API log showed one 200 PATCH. |
| XSS-safe service title on public and admin screens | PASS | Literal text only, zero injected image nodes; restored test title. |
| Admin responsive screens at 390px | PASS | Every dashboard screen checked with no horizontal overflow. |
| Launch-mode missing price, missing WhatsApp, success and offline fallback | PASS | Correct price wording; no WhatsApp action/message when unavailable; banned draft strings absent. |
| 390px public page and 1280px desktop baseline visual inspection | PASS | Captured and inspected at baseline. The exact 1440px viewport was unavailable. |
| Exact DRAFT_MODE screenshot equality against Phase 0 | NOT RUN | Phase 0 images were inspected but not saved, so a pixel comparison is unavailable. |
| Expired/forged token API behavior | PASS | Unit tests assert 401 for expired, invalid, malformed, and wrong-key tokens. |
| Expired/forged-token behavior through browser login redirect | NOT RUN | API contract is tested; the browser flow with a deliberately forged session token was not exercised. |
| Direct pgAdmin `Nursing_Zone` and live Redis DB 0 connection check | NOT RUN | Explicit safety rule required tests on isolated DB names containing `test` and Redis DB 15. No direct queries or tests were run against the saved database or Redis DB 0. |
| Client deployment / public URL | NOT RUN | No external deploy, Git push, or service setup was performed. Instructions are in `DEPLOY_CLIENT_PREVIEW.md`. |

## Files changed from the Phase 0 archive

No Git repository exists, so `git diff --stat` is unavailable. The baseline archive comparison found 21 modified files and 7 added files, no deletions. Modified: `.env.example`, `DEPLOY_CLIENT_PREVIEW.md`, `README.md`, `requirements-dev.txt`, `app/api/v1/routes.py`, `app/auth/{repository,routes,schemas,service}.py`, `app/core/{config,exceptions,handlers}.py`, `app/main.py`, `app/service_requests/routes.py`, `frontend/{app.js,config.js,index.html,styles.css}`, and `tests/{test_admin,test_core,test_public}.py`. Added: `HOW_TO_OPEN_AND_DEPLOY.md`, `app/service_requests/notifications.py`, `frontend/{admin.css,admin.html,admin.js,share.png}`, and `scripts/make_share_image.py`.

Confirmed unchanged: `tests/conftest.py`, `migrations/`, and `.env`. The saved `.env` contents were never printed or changed. No schema migration was added.

## Decisions before a public launch

- Confirm the final public brand name; the database currently supplies the visible brand. The social metadata uses generic Arabic service wording to avoid guessing a brand.
- Confirm all prices, units, transport/supply inclusion, covered areas and fees, phone/WhatsApp number, working hours, public text, and whether email notifications should be enabled and sent to which business inbox.
- Replace the `og:image` placeholder with the final absolute HTTPS URL. Confirm the final frontend and API hostnames.
- Rotate the PostgreSQL password visible in the supplied screenshot before internet-facing production use; use a restricted runtime database role and separately protected migration credentials.
- Create separate staging and production admin accounts. There is no default email/password and no public sign-up. Delete preview records by disposing the staging database after review; the dashboard does not include a request-delete action.

## Go-live checklist

1. Confirm the business details above with the owner; fill final prices, area coverage, phone/WhatsApp, hours, and copy in the database/admin dashboard.
2. Use a private Git repository that excludes `.env`, `.venv`, dumps, and customer information.
3. Provision separate hosted PostgreSQL and Redis-compatible services for staging and production. Back up the production database and keep the app role restricted.
4. Rotate the visible database password; generate a separate production `SECRET_KEY`; set `ENVIRONMENT=production` and exact HTTPS `CORS_ORIGINS` in the API host's secret settings.
5. Run Alembic against the newly provisioned database using migration-owner credentials. Do not grant the running API migration/superuser credentials.
6. Set the frontend API base URL. Keep `DRAFT_MODE=true` for the client preview; use `false` only after all public content and prices are approved.
7. Replace `https://YOUR-DOMAIN/share.png` with the final absolute HTTPS share image URL. Verify the static site and `/health` from another device/network.
8. Create a unique owner account by the private admin CLI prompt; create separate staff accounts as needed. Never use the disposable `owner@test.com` or `staff@test.com` test accounts.
9. Submit clearly labeled staging requests only; dispose of staging data when the review ends. Configure SMTP notifications only after choosing a recipient and mail provider.

## Known limitations

- Browser Python Playwright was not installed. Browser checks used the available in-app Playwright interface. Exact 1440px screenshots and pixel equality to unsaved baseline captures were not available.
- The screenshot's date picker is the native browser control. Its popup appearance and localized display are controlled by the user's browser/OS; this project can set valid date bounds but cannot theme the native popup consistently.
- No real admin credentials were inspected or generated in the saved `Nursing_Zone` database. The temporary test logins were confined to and removed with the disposable database.
- SMTP credentials/recipient, production hostnames, final public-domain metadata, prices, and business contact data remain owner decisions.
