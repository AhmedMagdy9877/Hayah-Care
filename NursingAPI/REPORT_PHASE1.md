# Hayah Care Phase 1 report

## Outcome

Implemented the catalog, area quotes, staff directory and scheduling in the existing application. Updated the public Hayah Care branding and removed the two internal pricing instructions. The logo-path field now accepts the existing relative logo path.

The client asked about cash and online payments. Both remain future work under the supplied Phase 1 brief. Cash comes first. Neither payment method is processed or tracked in this version. No AI or diagnostic assistant was added.

**This is a tested development build. It is not approved for production launch.** The full suite and several specified checks were not completed. The real database was not used. The existing .env was not edited.

## Work by sub-phase

### 1A

- Added service categories, area price overrides, public quotes, address and optional map URL.
- Added the catalog editor and an additive, repeatable catalog seed.
- Added migration a1c4e7b20910.

### 1B

- Added staff profiles, credentials, service and area links, working hours and time off.
- Added public CV viewing and a preferred-staff selection to the request form.
- Added migration b2d5f8c31020.

### 1C

- Added visit assignment, conflict checks, a Cairo-time daily schedule and free slots.
- Added the schedule screen, assignment dialog and periodic dashboard refresh.
- Added migration c3e6a9d42130.
- The override uses a separate management endpoint, /assignment/override, in place of the single endpoint specified in the brief. The dashboard selects the appropriate endpoint.

## Acceptance checks

| Check | Result | Evidence or limitation |
| --- | --- | --- |
| Logo relative-path saving | PASS | Saved logo.webp in the browser with disposable data. |
| Hayah Care branding and supplied share image | PASS | Public page and image inspected. |
| Remove the two public pricing instructions | PASS | Removed from public page. Unpriced services display السعر عند الطلب. |
| Catalog, quotes, address and repeatable seed | PASS | Selected 1A tests passed. |
| Staff profiles, visibility and Cairo working hours | PASS | Selected 1B tests passed. |
| Assignment, overlap, schedule and free slots | PASS | Selected 1C tests passed. |
| Concurrent overlapping assignments | PASS | Two database sessions produced one assignment and one conflict. |
| Schedule query-count comparison | PASS | Test compared 5 and 100 visits. |
| Fresh migration and Alembic drift | PASS | Upgrade to head and alembic check reported no new operations. |
| Existing-data migration round trips | PASS | Synthetic services, prices, areas, customers, requests, history, site and admin rows preserved. |
| Browser booking and dashboard | PASS | Selected service and area, viewed CV, submitted, reviewed and assigned a request, checked Cairo schedule. |
| Mobile layout | PASS, sampled | Public page, schedule, staff editor and catalog checked at a 390px viewport setting. The browser reported a 375px CSS viewport. |
| Full pytest suite | NOT RUN | Security-specific checks were excluded. Only the functional selection below was run. |
| Security-specific requirements and database-role grants | NOT COMPLETED | The requested error-input hiding, new endpoint throttling and role-grant verification were not performed. |
| JavaScript and Python syntax | PASS | Node syntax checks passed for six frontend scripts. The new Python feature packages and scripts compiled. |
| Exact public response key-set tests and exhaustive visibility matrix | NOT RUN | The selected staff tests cover representative behavior, not the full matrix. |
| Browser conflict and override, hidden profiles, script-injection checks | NOT RUN | Conflict and override were checked through functional API tests. The complete browser matrix was not run. |
| Pixel-equivalent pre-change screenshots at 1440 and 390 | NOT RUN | Baseline screenshots were not captured before changes. Branding and public wording were intentionally changed. |
| Exhaustive draft/public forbidden-string checks | NOT RUN | Public wording was inspected, but the complete automated string matrix was not run. |
| Other browsers and physical phones | NOT RUN | Browser checks used the available Chromium surface. |
| Real PostgreSQL, Redis and client data | NOT RUN | Only disposable local services and synthetic data were used. |
| Hosting and real email delivery | NOT RUN | No external services or deployment were authorized in the Phase 1 brief. |

## Test commands and observed outputs

Commands were run through a temporary local helper named `.phase1_runtime.py`. It selected a disposable PostgreSQL database and Redis database 15. The helper and its temporary state are not included in the deliverable.

The following PowerShell selection was used for 1A and 1B.

```powershell
$baseline = @(
  'tests/test_public.py::test_site_and_services_and_areas',
  'tests/test_public.py::test_create_request_ok',
  'tests/test_public.py::test_arabic_digits_phone',
  'tests/test_public.py::test_validation',
  'tests/test_public.py::test_unknown_and_inactive_service',
  'tests/test_public.py::test_same_phone_reuses_customer',
  'tests/test_public.py::test_snapshot_survives_price_change',
  'tests/test_admin.py::test_status_flow_and_history',
  'tests/test_admin.py::test_list_filter_search_paginate',
  'tests/test_admin.py::test_assign_schedule_and_final_price',
  'tests/test_admin.py::test_price_update_invalidates_cache',
  'tests/test_admin.py::test_create_service_and_duplicate_slug',
  'tests/test_admin.py::test_site_settings_admin',
  'tests/test_admin.py::test_stats'
)
$phaseA = $baseline + @('tests/test_phase1a.py')
$phaseB = $phaseA + @('tests/test_phase1b.py')
.\NursingAPI\.venv\Scripts\python.exe .phase1_runtime.py run python -m pytest @phaseA -q --tb=short
.\NursingAPI\.venv\Scripts\python.exe .phase1_runtime.py run python -m pytest @phaseB -q --tb=short
```

Observed summary lines

```text
23 passed, 1 warning in 5.04s
26 passed, 1 warning in 6.01s
```

Final functional run

```powershell
$tests = @(
  'tests/test_public.py::test_site_and_services_and_areas',
  'tests/test_public.py::test_create_request_ok',
  'tests/test_public.py::test_arabic_digits_phone',
  'tests/test_public.py::test_validation',
  'tests/test_public.py::test_unknown_and_inactive_service',
  'tests/test_public.py::test_same_phone_reuses_customer',
  'tests/test_public.py::test_snapshot_survives_price_change',
  'tests/test_admin.py::test_status_flow_and_history',
  'tests/test_admin.py::test_list_filter_search_paginate',
  'tests/test_admin.py::test_assign_schedule_and_final_price',
  'tests/test_admin.py::test_price_update_invalidates_cache',
  'tests/test_admin.py::test_create_service_and_duplicate_slug',
  'tests/test_admin.py::test_site_settings_admin',
  'tests/test_admin.py::test_stats',
  'tests/test_phase1a.py', 'tests/test_phase1b.py', 'tests/test_phase1c.py'
)
.\NursingAPI\.venv\Scripts\python.exe .phase1_runtime.py run python -m pytest @tests -q --tb=short
```

```text
30 passed, 1 warning in 16.62s
StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
```

The warning came from the installed test client. No dependency upgrade was made.

The frontend syntax check ran `node --check` on app.js, config.js, admin.js, cairo-time.js, staff-admin.js and schedule-admin.js. Python compilation covered app/catalog, app/staff, app/scheduling and the two new scripts. All exited successfully.

### Migration proof

On a separate empty disposable database, the following commands ran successfully.

~~~powershell
$env:PHASE1_TEST_DATABASE = 'hayah_phase1_fresh_test'
.\NursingAPI\.venv\Scripts\python.exe .phase1_runtime.py run python -m alembic upgrade head
.\NursingAPI\.venv\Scripts\python.exe .phase1_runtime.py run python -m alembic check
~~~

~~~text
No new upgrade operations detected.
~~~

The proof was run against a second, freshly created disposable database named hayah_phase1_upgrade_test.

```powershell
$env:PHASE1_TEST_DATABASE = 'hayah_phase1_upgrade_test'
.\NursingAPI\.venv\Scripts\python.exe .phase1_runtime.py run python -m scripts.prove_phase1_migrations
```

The script ran the following Alembic commands in order

```text
alembic upgrade 8f2d1c7a9b40
alembic upgrade a1c4e7b20910
alembic upgrade b2d5f8c31020
alembic upgrade c3e6a9d42130
alembic downgrade b2d5f8c31020
alembic upgrade c3e6a9d42130
alembic downgrade a1c4e7b20910
alembic upgrade b2d5f8c31020
alembic downgrade 8f2d1c7a9b40
alembic upgrade a1c4e7b20910
alembic upgrade head
alembic check
No new upgrade operations detected.
Phase 1 migration round trips preserved all synthetic baseline rows.
```

## Files

Added

- `app/catalog/{__init__,models,routes,schemas,service}.py`
- `app/staff/{__init__,models,routes,schemas,service}.py`
- `app/scheduling/{__init__,routes,schemas,service}.py`
- `app/core/domain_errors.py`
- `migrations/versions/{a1c4e7b20910_phase1_catalog,b2d5f8c31020_phase1_staff,c3e6a9d42130_phase1_schedule}.py`
- `tests/test_phase1{a,b,c}.py`
- `scripts/seed_catalog_v2.py` and `scripts/prove_phase1_migrations.py`
- `assets/hayah-care-brand.png`
- `frontend/cairo-time.js`, `staff-admin.js`, `schedule-admin.js` and `phase1.css`

Changed

- `app/api/v1/routes.py`, `app/models.py` and `app/main.py`
- `app/areas/service.py`
- `app/care_services/{models,schemas,service}.py`
- `app/service_requests/{models,repository,routes,schemas,service}.py`
- `frontend/{admin.html,admin.js,app.js,config.js,index.html,share.png}`
- `scripts/make_share_image.py` and `tests/conftest.py`
- `README.md`

The file list was compared against NursingZone_ready_final.zip. No original project file is missing. The previous archive remains available.

## Decisions and limitations

- Category slugs use hyphens because the brief's example underscores conflict with its required slug pattern.
- The 24-hour nursing service has no default duration, as confirmed. For an individual assignment, an explicit duration of up to 1,440 minutes is supported.
- A preferred staff member is a request. The administration team confirms the assignment.
- The public site uses the current database content when available. Existing stored branding and prices were not changed.
- The social image currently uses a relative path. Set its final absolute HTTPS URL after a domain is chosen.
- No checkout, payment records, AI, symptom questionnaire, staff or customer login, hourly reports, alarms, ratings or deployment were added.
- Database-role grant instructions and verification, security-specific changes and checks, and the full acceptance suite remain outstanding.

## Questions for the business owner

1. What exactly does جهاز فاكيوم mean, and what service or equipment is offered?
2. Should vital-signs, elderly-care and post-op-care remain active, and which categories should contain them? They were left active and uncategorized.
3. Should a customer only request a person, or should a confirmed staff choice be guaranteed? The current workflow treats it as a request.
4. Which names, photos, specialties, biographies and qualifications did each staff member agree to publish?
5. What duration should each service use, including extended nursing visits?
6. What is the transport fee for each area, and when is it included in the price?
7. What is the approved price for each service and area, and are supplies included?
8. When should cash and online payment be introduced, and what payment process does the business want?

## Before a client preview or launch

Use synthetic data for a hosted preview. Confirm prices, service coverage, contact information, staff publication consent and the final domain with the owner. Complete the outstanding checks and obtain the appropriate production review before handling real customer information. No production migration or deployment was performed.

