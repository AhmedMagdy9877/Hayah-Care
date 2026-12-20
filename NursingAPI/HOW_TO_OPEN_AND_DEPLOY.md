# Open and review Hayah Care — 20 December 2026

## Your actual development site

Work only in `C:\Users\TEBA\Downloads\NursingZone\HayahCare_phase1\NursingAPI`.

The unified server is running at [http://127.0.0.1:8000/](http://127.0.0.1:8000/). It serves the public website, administration and care portal from the same origin, using the authorized `hayah_phase1_dev` database. Do not start another server on this port.

If the server has stopped, run this in PowerShell:

```powershell
Set-Location "C:\Users\TEBA\Downloads\NursingZone\HayahCare_phase1\NursingAPI"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Keep PostgreSQL and Redis running. [Health](http://127.0.0.1:8000/health) should report `status: ok`, `database: true`, `redis: true`. Do not run migrations, seeds, tests, TRUNCATE or Redis flush against the development/live database. The original `.env` must not be changed.

## Three main interfaces

### 1. Administration

Open [administration](http://127.0.0.1:8000/admin.html). Use the existing private login, then select **ملفات المرضى**. The valid administration session opens care administration automatically.

The ignored private file `var/care-credentials-20261220T125746.env` contains the local administration/nurse passwords and backup password. Administration's login identifier is `admin@hayah-care.local`; nursing's is `nurse@hayah-care.local`. These are login identifiers, not newly created email inboxes. Open the file locally; never paste its contents into chat, Git or screenshots.

1. Select **إضافة مريض** and enter the name, age, medical history and current condition. The new record opens automatically.
2. Select **إسناد الحسابات**. Choose the patient in the account screen, then find the existing nurse or create an individual account.
3. Open **تعديل صلاحية المريض** on that account. Select the actual permissions and save. For patient/family access, document the consent reference and time; only one designated family member can be active.
4. In **العلاجات**, enter the authorized treatment, dose, route, exact dose times, dates, prescribing doctor and authorization reference. Do not invent orders or monitoring thresholds.
5. In **جدول التمريض**, assign a nurse who already has patient access. A shift lasts 12 hours; overlapping assignments are rejected.
6. Review submitted daily/handover reports. Use **اعتماد للأسرة**, with a reason, only when authorized. Corrected reports need fresh approval.

Creating an account alone does not grant patient access. No real patient has been fabricated or assigned to the provisioned development nurse.

### 2. Nursing

Open [nursing](http://127.0.0.1:8000/care.html?view=nurse) and sign in with the private nurse account. Refresh after administration grants patient access.

- The home screen shows assigned patients, reports and upcoming shifts. Open the patient record.
- **العلاجات** shows the prescribed orders and a 24-hour dose schedule. Select its reporting start; an ongoing assigned shift can supply that start. After administering a prescribed dose, press **Done · تم الإعطاء**. Recorded doses show the recorder/time. Not-given/delayed doses require a reason; corrections preserve the original.
- **التقرير اليومي** and **تسليم الوردية** submit nursing sheets to administration. Family visibility still requires administration approval.
- **العلامات الحيوية** records blood pressure, glucose, heart/respiratory rates and other observations.
- **خريطة السوائل** shows 24 hourly rows, intake/output in mL and the intake-minus-output total. Choose an explicit reporting start unless an authorized care plan already defines it. **—** means unrecorded, not zero. Totals include recorded amounts only.

### 3. Patient / family

Open [patient/family](http://127.0.0.1:8000/care.html?view=family) with an administration-created, consented account. Only assigned permissions are visible: approved daily/handover reports, current prescribed treatments, nursing roster, fluid/vital summaries, private approved results and service/visit requests. Raw measurements and internal administration notes remain private.

## Populated synthetic preview on this computer

A separate preview server is running at [http://127.0.0.1:8001/care.html](http://127.0.0.1:8001/care.html), using a separate database whose name contains `test` and Redis DB 15. It contains a clearly labelled fake patient, assigned accounts, a medication schedule, a shift, nursing reports, vitals and fluid entries. It does not populate your development database. External messaging is disabled.

Synthetic preview logins only:

- Administration: `owner@preview.test` at [preview administration](http://127.0.0.1:8001/admin.html), then **ملفات المرضى**.
- Nursing: `nurse@preview.test` at the preview care portal.
- Family: `family@preview.test` at the preview care portal.
- All three synthetic accounts use `CarePreviewPassword2026!`.

These deliberately published test credentials must never be used for genuine care or a public production deployment. They do not work on port 8000. The preview server/database setup is local to this review and is not a production service or packaged deployment.

## Configure and test real SMS

Software alone cannot supply a cellular sender or gateway credit. The server integration is implemented, but no actual gateway credentials/account or SIM hardware were supplied, so no real SMS was sent or delivery verified.

1. Sign in as the administration **owner**, open patient-care administration, then **إعداد SMS**.
2. Select **تهيئة الإرسال** and choose **Twilio**. Enter the actual Account SID, Auth Token and SMS-enabled sender from your provider account; enter your administration notification phone. Egyptian local mobile numbers and explicit international `+` numbers are supported.
3. Save. Credentials are written to the ignored private `var/care-notifications.json`, outside the public frontend, without changing the original `.env`. They are not returned to the browser or stored in audit payloads. Blank credential fields preserve existing values. Process environment settings take precedence; a hosting-level `SMS_PROVIDER` override must be removed or intentionally configured by the server operator before the portal can change the provider.
4. Saving an enabled provider activates automatic notifications, including pending notifications to configured recipients, and can incur provider charges. Enter individual recipient phone numbers through **الحسابات والصلاحيات → بيانات الحساب ورقم الهاتف**.
5. Select **إرسال SMS اختباري**, enter your own authorized recipient number, and explicitly approve one real message/provider charges. Check the phone. Provider acceptance is **not** proof of delivery; uncertain sends are not automatically retried. Owner tests are rate-limited.
6. Optional visit-reminder timing remains unset unless you configure it. SMS messages are generic: clinical details stay in the authenticated portal.

Twilio account restrictions, sender capabilities, verified trial recipients, destination-country permissions and credit must be checked with the provider. Real delivery still needs a successful phone test.

An approved webhook gateway is also supported if its HTTPS endpoint/token are configured privately in the server environment, not by changing the original `.env`. Its adapter receives JSON containing `to`, `message`, and `sender`; a successful submission must return JSON with `accepted: true`. A 2xx response alone is not treated as acceptance. No SMS Misr endpoint or undocumented parameters were guessed.

Official WhatsApp requires a provider account and an approved non-sensitive content template, configured privately on the server. No unofficial WhatsApp bot/session is used.

## Sharing with the client

`127.0.0.1` works only on this computer. The repository's `render.yaml` is a deployment blueprint, not evidence of a deployed backend. No new Cloudflare/public backend deployment is claimed: authenticated hosting access and hosted PostgreSQL/Redis/secrets were not available.

For a public synthetic review, supply separate hosted databases, a fresh production secret, an exact public HTTPS origin and reviewed migrations. Use the unified FastAPI service or a correctly configured HTTPS `/api` proxy; a static Cloudflare frontend alone cannot run the backend.

Render free services sleep, lose local uploads after restart/redeploy, and free PostgreSQL expires after 30 days. Do not use that setup for real patient documents or dependable reminders. Production requires persistent private storage, reliable background processing, backups and approved privacy/retention policies.

## Verification limits

Regression tests run only against isolated test PostgreSQL and Redis DB 15; both safety guards remain. JavaScript syntax and care markup/control references were checked. The local site's database/Redis health and existing private logins were verified.

Qoder's Browser loaded the new login screen without console errors, but its surface remained hidden and native clicks/keyboard submission did not produce the expected UI changes. Interactive nursing/admin/family golden paths, mobile visual review and screenshots therefore remain **not verified**; API tests are not a substitute. See `REPORT.md` for the exact latest test result.

Sources: [Twilio Message resource](https://www.twilio.com/docs/messaging/api/message-resource), [message status tracking](https://www.twilio.com/docs/messaging/guides/track-outbound-message-status), [Render free limits](https://render.com/docs/free).
