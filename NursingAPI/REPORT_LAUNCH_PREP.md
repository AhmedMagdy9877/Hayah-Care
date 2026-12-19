# Hayah Care — Launch Prep Report

Date: 2026-12-19  
Project: `C:\Users\TEBA\Downloads\NursingZone\HayahCare_phase1\NursingAPI`  
Database used for local verification: isolated `hayah_phase1_dev` (Docker `hayah-phase1-pg`, port `5439`, Alembic head `c3e6a9d42130`).  
**Note:** The saved `Nursing_Zone` database (`localhost:5433`, revision `8f2d1c7a9b40`) was left **completely untouched**.

---

## 1. What Was Changed

### A. Brand Logo & Visual Assets
Replaced all brand imagery using the newly provided Hayah Care logo artwork:
- `frontend/logo.webp` (`800×640`, RGBA, rounded corners) — hero logo.
- `frontend/logo-mark.png` (`160×160`, RGBA, rounded chip) — website header, footer, and admin dashboard header.
- `frontend/apple-touch-icon.png` (`180×180`, RGBA) — iOS home-screen icon.
- `frontend/favicon.png` (`64×64`, RGBA) — browser tab icon.
- `assets/hayah-care-brand.png` and `frontend/share.png` (`1200×630`, RGB) — social preview card with the teal-navy Hayah Care gradient backdrop.
- `frontend/styles.css` — added subtle rounded corners and soft shadow to `.hero-logo`.
- `frontend/index.html` and `frontend/admin.html` — added `?v=2` cache-busting query strings so browsers load the new logo, styles, and admin script immediately, and updated hero logo dimensions to `800×640`.

### B. Missing Service Emojis / Icons
Updated `scripts/seed_catalog_v2.py` to include emojis for every catalog service (without overwriting any existing admin-edited icons) and re-ran it against `hayah_phase1_dev`:
- `xray-home` (أشعة منزلية (X-Ray)): `🩻`
- `iv-cannula` (تركيب كانيولا): `💉`
- `iv-infusion` (تعليق محلول): `💧`
- `enema` (حقنة شرجية): `⚕️`
- `doctor-internal` (زيارة طبيب باطنة): `👨‍⚕️`
- `doctor-neurology` (زيارة طبيب مخ وأعصاب): `🧠`
- `doctor-urology` (زيارة طبيب مسالك بولية): `🩺`
- `doctor-surgery` (زيارة طبيب جراحة): `🏥`
- `vacuum-device` (جهاز فاكيوم): `🧰`
- `home-nursing-visits` (تمريض منزلي — زيارات): `🧑‍⚕️`

All 18 services now have non-empty icons in both the database and `/api/v1/services/`.

### C. Customer SMS & Admin Mobile Alerts (Backend)
Updated `app/core/config.py`, `.env.example`, `app/service_requests/notifications.py`, `app/service_requests/routes.py`, and `app/scheduling/routes.py`:
- **Pluggable Customer SMS (`SMS_PROVIDER`):**
  - Supports `twilio` (`TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`) or any local Egyptian/custom HTTP gateway via `webhook` (`SMS_WEBHOOK_URL`, optional `SMS_WEBHOOK_TOKEN`).
  - Automatic E.164 normalization for Egyptian mobile numbers (`010...` → `+2010...`).
  - Runs in FastAPI `BackgroundTasks` (never slows down or breaks the API if unconfigured or unreachable).
  - Rate-limited globally (`SMS_MAX_PER_HOUR`, default `60`) and per recipient (`6/hour`) via Redis.
  - Sends Arabic SMS to the customer on:
    - Request received (`POST /api/v1/requests/`)
    - Status confirmed / cancelled / completed (`PATCH /api/v1/admin/requests/{id}/status`)
    - Staff assigned (`PATCH /api/v1/admin/requests/{id}/assignment` and `/assignment/override`)
- **Optional Admin Instant Mobile Push (`TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID`):**
  - Sends free instant Telegram alerts to the admin/owner phone on new requests, status updates/confirmations, and staff assignments.
  - Plain text, throttled (`NOTIFY_MAX_PER_HOUR`), and safe no-op when blank.
- **Security Hygiene:**
  - All notification errors log only the exception class name — never tokens, credentials, phone numbers, chat IDs, or message bodies.
  - Kept existing SMTP email alerts (`send_new_request_email`) intact.

### D. 1-Click WhatsApp & SMS Customer Notification (Admin UI)
Updated `frontend/admin.js`:
- Added a dedicated **"إرسال إشعار للعميل (واتساب / SMS)"** section inside every request detail modal with:
  - A live Arabic message preview containing request ID, status, service, assigned staff name, Cairo scheduled date/time, area & address, and final/snapshot price.
  - **إرسال واتساب للعميل** (`https://wa.me/20...?text=...`)
  - **إرسال SMS للعميل** (`sms:+20...?body=...`)
  - **نسخ الرسالة** (one-click clipboard copy)
- Works immediately with zero external paid API account required.

---

## 2. Verification Performed
- **Database & API icons:** Confirmed all `18` services have non-empty icons (`xray-home` = `🩻`) and zero missing icons.
- **Notification unit tests (mocked HTTP & Redis):** Verified E.164 normalization, safe no-op when disabled, Telegram `sendMessage` JSON payload, Twilio Basic-Auth form payload, and webhook Bearer JSON payload.
- **Python syntax:** `py_compile` passed for all modified backend and seed modules.
- **Visual inspection:** Reviewed generated `frontend/logo-mark.png`, `frontend/logo.webp`, and `frontend/share.png`.
- **Live servers:** Verified `http://127.0.0.1:8000/health`, `/api/v1/services/`, and static frontend files on `http://localhost:3000/`.
- **Not run in this session:**
  - Real external SMS/Telegram/SMTP delivery (requires client provider credentials).
  - Full `pytest` suite & production security audit noted in `REPORT_PHASE1.md`.
  - Real mobile browser checks (Safari / physical Android & iOS) and production hosting.
  - `node --check` was unavailable because `node` is not installed in this environment's PATH.

---

## 3. Exact Steps to Deploy Live
1. **Provision Hosting (HTTPS):**
   - Managed PostgreSQL (16+) and Redis (with password/TLS).
   - Host FastAPI backend (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`).
   - Host `frontend/` on a static host over HTTPS, and set `API_BASE_URL` in `frontend/config.js` to the HTTPS backend URL.
   - Update `og:image` / `twitter:image` in `frontend/index.html` to the absolute HTTPS URL of `share.png`.
2. **Production `.env`:**
   - Set `ENVIRONMENT=production`, a strong random `SECRET_KEY`, strict HTTPS `CORS_ORIGINS`, and `ADMIN_DASHBOARD_URL`.
3. **Enable Notifications (fill in only what you want):**
   - **Real automatic SMS:** Set `SMS_PROVIDER=twilio` with `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER` — **or** `SMS_PROVIDER=webhook` with `SMS_WEBHOOK_URL` (and optional `SMS_WEBHOOK_TOKEN`) for a local Egyptian SMS gateway.
   - **Instant free admin phone alerts:** Create a bot via `@BotFather` on Telegram and set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`.
   - **Admin email alerts:** Fill `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `NOTIFY_EMAIL_TO`.
4. **Database Setup:**
   - For a **brand new** production DB: run `alembic upgrade head`, `python -m scripts.seed`, `python -m scripts.seed_catalog_v2`, and `python -m scripts.create_admin`.
   - If reusing `Nursing_Zone` (`8f2d1c7a9b40`): **take a full backup first**, review schema differences, then run `alembic upgrade head` and `python -m scripts.seed_catalog_v2`.
5. **Final Business & QA Sign-Off:**
   - Fill in real Hayah Care phone/WhatsApp/hours in Site Settings, confirm final prices & transport fees, add consented staff profiles, clarify `جهاز فاكيوم` and the 3 uncategorized services, and run one full end-to-end test request on the hosted site (including real phone SMS/WhatsApp check) before sharing with customers.

---

## 4. Follow-Up Fixes (2026-12-19)

### E. Hero Logo Card Blending (`frontend/styles.css`, `frontend/index.html`)
- Changed `.hero-visual` from the cool mint-blue gradient (`#DFF8F2` → `#DDEBF5`) to a matching warm studio stone gradient (`#E6DED2` → `#CFC4B4`) with tighter padding (`18px`) and soft border so `logo.webp` blends cleanly without a contrasting square box.
- Updated `.hero-logo` to `width: 100%; max-height: 280px; object-fit: contain; border-radius: 20px;` and centered `.visual-note` on a crisp `#FFFFFFEB` card.
- Bumped cache-busters to `styles.css?v=3` and `logo.webp?v=3` in `frontend/index.html`.

### F. Real Backend SMS Endpoint & Removed Windows `sms:` Popup
- Updated `app/service_requests/notifications.py`: `_send_sms()` now returns `(ok, reason)` (`NOT_CONFIGURED`, `INCOMPLETE_CONFIG`, `RATE_LIMITED`, `SEND_FAILED`, or provider name) and added `send_manual_customer_sms()`.
- Added `POST /api/v1/admin/requests/{request_id}/send-sms` (admin auth required) in `app/service_requests/routes.py` returning HTTP `200` when sent, HTTP `503` with a clear Arabic message when `SMS_PROVIDER` is not configured, HTTP `429` when rate-limited, or HTTP `502` on provider failure.
- Updated `frontend/admin.js` (and bumped `admin.js?v=4` in `frontend/admin.html`): replaced the desktop `sms:` link (which opened Windows' *"Select an app to open this 'sms' link"* dialog) with an **إرسال SMS تلقائي** button calling the backend directly, plus live message editing that dynamically updates the **إرسال واتساب للعميل** link.

### G. PostgreSQL & Redis Connection Verification
- Confirmed the running backend writes persistently to **`hayah_phase1_dev`** (`127.0.0.1:5439`, Docker `hayah-phase1-pg`, Alembic `c3e6a9d42130`): verified `1` customer (`Ahmed Magdy`) and `2` service requests stored persistently.
- Confirmed **Redis** (`127.0.0.1:6380`, Docker `hayah-phase1-redis`) returns `PING = True` with active public catalog cache keys (`cache:services:public`, `cache:categories:public`, `cache:areas:public`, `cache:site:public`, `cache:catalog:version`).
- Explained why pgAdmin showed `0` rows in `Nursing_Zone` (`localhost:5433`, PostgreSQL 19, older revision `8f2d1c7a9b40`): that is the separate, untouched legacy database — connect pgAdmin to `127.0.0.1:5439` (`hayah_phase1_dev`, user `hayah_app`) to inspect the live Phase 1 data.

### H. External Deployment & Automatic SMS Requirements (Cannot Be Faked Locally)
- Automatic real SMS delivery to Egyptian mobile numbers requires real credentials in `.env` (`SMS_PROVIDER=twilio` with Twilio keys, or `SMS_PROVIDER=webhook` with an Egyptian SMS gateway like SMSMisr / VictoryLink).
- No hosting/tunnel CLI (`cloudflared`, `ngrok`, `railway`, `flyctl`, `vercel`, `gh`) is installed on this machine, so public deployment requires provisioning a cloud host (e.g., Railway/Render/VPS with managed PostgreSQL & Redis + HTTPS domain).

---

## 5. Cash & Online Payment Options (2026-12-19)

Implemented both **Cash on Visit** (`cash`) and **Online / Electronic Payment** (`online`) per client request ("متاح الاتنين — مش كل الناس ف الفيوم يقدروا يتعاملوا اونلاين ومش كله بيتعامل كاش"):

- **Database Migration (`migrations/versions/d4f7b0e53240_add_payment_fields.py`):**
  - Added `payment_method` (`cash` | `online`, default `cash`), `payment_status` (`unpaid` | `pending_verification` | `paid` | `refunded`, default `unpaid`), and `payment_reference` (nullable, max `120` chars) with PostgreSQL `CHECK` constraints on `service_requests`.
  - Applied cleanly to `hayah_phase1_dev` (`c3e6a9d42130` → `d4f7b0e53240`). Legacy `Nursing_Zone` remains untouched.
- **Backend (`app/service_requests/{models,schemas,service}.py`):**
  - Public `POST /api/v1/requests/` accepts `payment_method` and optional `payment_reference`. When `online` is chosen with a reference number, `payment_status` automatically starts as `pending_verification`; otherwise `unpaid`.
  - Admin `PATCH /api/v1/admin/requests/{id}` can update `payment_method`, `payment_status`, and `payment_reference`.
  - Request list & detail responses expose payment fields persistently.
- **Website (`frontend/index.html`, `frontend/styles.css`, `frontend/app.js`):**
  - Added a 2-option card selector (**💵 كاش عند الزيارة** / **💳 دفع إلكتروني (أونلاين)**) in `#request`.
  - Selecting **أونلاين** displays an info box for InstaPay / Vodafone Cash / payment link coordination and an optional **رقم مرجع التحويل** field (explicitly reminding visitors not to enter bank card numbers or CVVs).
  - Included payment method in the WhatsApp fallback summary.
- **Admin Dashboard (`frontend/admin.html`, `frontend/admin.css`, `frontend/admin.js`):**
  - Added color-coded payment badges (`💵 كاش` / `💳 أونلاين` + payment status) on every request card.
  - Added payment details in the request detail view and editable **طريقة الدفع**, **حالة الدفع**, and **رقم مرجع التحويل** controls in the update form.
  - Included payment method & status in **WhatsApp / SMS** confirmation messages and **CSV export**.
- **Note on Online Card Gateway:** Electronic transfers (InstaPay / Vodafone Cash) work immediately without a gateway contract. Automatic card/wallet checkout (e.g., Paymob / Fawry) requires merchant onboarding & API keys and can be connected on top of these fields next.
