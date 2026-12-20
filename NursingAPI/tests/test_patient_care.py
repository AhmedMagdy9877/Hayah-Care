from datetime import datetime, timedelta, timezone
import io
from zoneinfo import ZoneInfo

import pytest
from PIL import Image
from sqlalchemy import select

from app.patient_care.models import CareAudit, CareEntry

NOW = datetime.now(timezone.utc).replace(microsecond=0)
PASSWORD = 'CareTestPassword2026!'
ALL = ['profile', 'treatments', 'monitoring', 'reports', 'roster', 'appointments', 'documents']


def create_account(client, owner, role, email=None):
    response = client.post('/api/v1/care/accounts', headers=owner, json={'email': email or f'{role}@example.test', 'full_name': role.title(), 'role': role, 'password': PASSWORD})
    assert response.status_code == 201, response.text
    login = client.post('/api/v1/care/auth/login', data={'username': response.json()['email'], 'password': PASSWORD})
    assert login.status_code == 200, login.text
    return response.json(), {'Authorization': 'Bearer ' + login.json()['access_token']}


def create_patient(client, owner, name='Patient'):
    response = client.post('/api/v1/care/patients', headers=owner, json={'full_name': name, 'age': 65, 'medical_history': 'Private history', 'internal_notes': 'Hidden administration note'})
    assert response.status_code == 201, response.text
    return response.json()['id']


def grant(client, owner, pid, aid, permissions=ALL, active=True, consent=True):
    data = {'permissions': permissions, 'is_active': active}
    if consent:
        data.update(consent_reference='Patient signed authorization', consent_at=NOW.isoformat())
    return client.put(f'/api/v1/care/patients/{pid}/access/{aid}', headers=owner, json=data)


def entry(client, headers, pid, kind, data, **extra):
    return client.post(f'/api/v1/care/patients/{pid}/entries', headers=headers, json={'kind': kind, 'observed_at': NOW.isoformat(), 'data': data, **extra})


@pytest.fixture
def care(client, owner_headers):
    pid = create_patient(client, owner_headers)
    nurse, nh = create_account(client, owner_headers, 'nurse')
    family, fh = create_account(client, owner_headers, 'family')
    for account in (nurse, family):
        response = grant(client, owner_headers, pid, account['id'])
        assert response.status_code == 200, response.text
    return pid, nurse, nh, family, fh


def test_admin_created_accounts_and_token_separation(client, owner_headers, care):
    pid, nurse, nh, family, fh = care
    assert client.get('/api/v1/admin/requests/', headers=nh).status_code == 401
    assert client.post('/api/v1/care/accounts', headers=fh, json={'email': 'other@example.test', 'full_name': 'Other', 'role': 'nurse', 'password': PASSWORD}).status_code == 403
    assert client.get('/api/v1/care/accounts', headers=nh).status_code == 403
    assert client.get('/api/v1/care/patients').status_code == 401
    other = create_patient(client, owner_headers, 'Other patient')
    assert client.get(f'/api/v1/care/patients/{other}', headers=nh).status_code == 404
    assert [row['id'] for row in client.get('/api/v1/care/patients', headers=nh).json()] == [pid]
    account_rows = client.get('/api/v1/care/accounts', headers=owner_headers).json()
    assert all('password_hash' not in row and 'token_version' not in row for row in account_rows)


def test_consent_designated_family_and_immediate_revocation(client, owner_headers, care):
    pid, nurse, nh, family, fh = care
    another, ah = create_account(client, owner_headers, 'family', 'another@example.test')
    assert grant(client, owner_headers, pid, another['id'], consent=False).status_code == 422
    assert grant(client, owner_headers, pid, another['id']).status_code == 409
    assert grant(client, owner_headers, pid, family['id'], active=False).status_code == 200
    assert client.get(f'/api/v1/care/patients/{pid}', headers=fh).status_code == 404
    assert grant(client, owner_headers, pid, another['id']).status_code == 200
    assert client.get(f'/api/v1/care/patients/{pid}', headers=ah).status_code == 200


def test_family_projection_permissions_and_unauthorized_writes(client, owner_headers, care):
    pid, nurse, nh, family, fh = care
    profile = client.get(f'/api/v1/care/patients/{pid}', headers=fh).json()
    assert set(profile) == {'id', 'full_name', 'age'}
    assert 'internal_notes' not in client.get(f'/api/v1/care/patients/{pid}', headers=nh).json()
    assert entry(client, fh, pid, 'vital', {'glucose': 100}).status_code == 403
    assert client.get(f'/api/v1/care/patients/{pid}/entries?kind=vital', headers=fh).status_code == 403
    assert grant(client, owner_headers, pid, nurse['id'], permissions=['profile']).status_code == 200
    assert entry(client, nh, pid, 'vital', {'glucose': 100}).status_code == 404


def test_clinical_reports_approval_correction_audit(client, db, owner_headers, care):
    pid, nurse, nh, family, fh = care
    report = entry(client, nh, pid, 'daily', {'general_condition': 'Stable'})
    assert report.status_code == 201, report.text
    rid = report.json()['id']
    assert client.get(f'/api/v1/care/patients/{pid}/entries?kind=daily', headers=fh).json() == []
    shared = client.patch(f'/api/v1/care/patients/{pid}/entries/{rid}/sharing', headers=owner_headers, json={'family_visible': True, 'reason': 'Approved for family'})
    assert shared.status_code == 200, shared.text
    assert len(client.get(f'/api/v1/care/patients/{pid}/entries?kind=daily', headers=fh).json()) == 1
    assert entry(client, nh, pid, 'daily', {'general_condition': 'Corrected'}, supersedes_id=rid).status_code == 422
    corrected = entry(client, nh, pid, 'daily', {'general_condition': 'Corrected'}, supersedes_id=rid, correction_reason='Corrected transcription')
    assert corrected.status_code == 201, corrected.text
    assert entry(client, nh, pid, 'daily', {'general_condition': 'Again'}, supersedes_id=rid, correction_reason='Another').status_code == 409
    records = client.get(f'/api/v1/care/patients/{pid}/entries?kind=daily', headers=nh).json()
    assert len(records) == 1 and records[0]['data']['general_condition'] == 'Corrected'
    assert client.get(f'/api/v1/care/patients/{pid}/entries?kind=daily', headers=fh).json() == []
    assert len(db.scalars(select(CareEntry)).all()) == 2
    audits = client.get(f'/api/v1/care/patients/{pid}/audit', headers=owner_headers).json()
    correction = next(row for row in audits if row['action'] == 'correct_entry')
    assert correction['before']['data']['general_condition'] == 'Stable'
    assert correction['after']['data']['general_condition'] == 'Corrected'
    assert correction['reason'] == 'Corrected transcription'
    assert client.get(f'/api/v1/care/patients/{pid}/audit', headers=fh).status_code == 403
    filtered = client.get(f'/api/v1/care/patients/{pid}/entries', headers=nh, params={'kind': 'daily', 'search': 'Corrected'})
    assert len(filtered.json()) == 1
    assert client.get(f'/api/v1/care/patients/{pid}/entries', headers=nh, params={'kind': 'daily', 'search': '%'}).json() == []


def test_vitals_fluid_summary_half_open_and_units(client, owner_headers, care):
    pid, nurse, nh, family, fh = care
    assert entry(client, nh, pid, 'vital', {'glucose': 100, 'spo2': 96, 'pain': 3}).status_code == 201
    assert entry(client, nh, pid, 'vital', {'glucose': 120}).status_code == 201
    assert entry(client, nh, pid, 'vital', {'spo2': 101}).status_code == 422
    assert entry(client, nh, pid, 'vital', {'pain': 11}).status_code == 422
    assert entry(client, nh, pid, 'vital', {}).status_code == 422
    assert entry(client, nh, pid, 'fluid', {'direction': 'intake', 'type': 'urine', 'quantity_ml': 1}).status_code == 422
    for direction, kind, qty in [('intake', 'oral', 500), ('intake', 'iv', 200), ('output', 'urine', 400)]:
        assert entry(client, nh, pid, 'fluid', {'direction': direction, 'type': kind, 'quantity_ml': qty}).status_code == 201
    at_end = client.post(f'/api/v1/care/patients/{pid}/entries', headers=nh, json={'kind': 'fluid', 'observed_at': (NOW + timedelta(hours=24)).isoformat(), 'data': {'direction': 'intake', 'type': 'oral', 'quantity_ml': 999}})
    assert at_end.status_code == 201
    summary = client.get(f'/api/v1/care/patients/{pid}/summary', headers=fh, params={'start': NOW.isoformat()})
    assert summary.status_code == 200, summary.text
    assert summary.json()['balance_ml'] == 300
    assert summary.json()['averages']['glucose'] == 110
    assert summary.json()['series'] == {} and summary.json()['hours'] == []
    assert client.get(f'/api/v1/care/patients/{pid}/summary', headers=nh, params={'start': NOW.replace(tzinfo=None).isoformat()}).status_code == 422
    assert client.get(f'/api/v1/care/patients/{pid}/summary', headers=nh).status_code == 422


def test_authorized_thresholds_no_invented_defaults(client, owner_headers, care):
    pid, nurse, nh, family, fh = care
    data = {'full_name': 'Patient', 'age': 65, 'monitoring_plan': {'thresholds': {'glucose': {'maximum': 200}}}}
    assert client.put(f'/api/v1/care/patients/{pid}', headers=owner_headers, json=data).status_code == 422
    data['monitoring_plan'].update(authorized_by='Doctor', authorization_reference='Signed order 1', interval_minutes=120)
    assert client.put(f'/api/v1/care/patients/{pid}', headers=owner_headers, json=data).status_code == 200
    assert entry(client, nh, pid, 'vital', {'glucose': 250}).status_code == 201
    notices = client.get('/api/v1/care/notifications', headers=fh).json()
    assert any(row['event'] == 'important_update' for row in notices)
    assert all('glucose' not in str(row) and 'event_key' not in row for row in notices)


def test_treatment_dose_status_corrections(client, owner_headers, care):
    pid, nurse, nh, family, fh = care
    data = {'medication': 'Prescribed medication', 'dose': 'As prescribed', 'route': 'oral', 'frequency': 'Once daily', 'scheduled_times': [NOW.astimezone(ZoneInfo('Africa/Cairo')).time().isoformat()], 'start_date': (NOW - timedelta(days=1)).date().isoformat(), 'end_date': (NOW + timedelta(days=2)).date().isoformat(), 'prescribing_doctor': 'Doctor', 'authorization_reference': 'Signed order'}
    assert client.post(f'/api/v1/care/patients/{pid}/treatments', headers=nh, json=data).status_code == 403
    treatment = client.post(f'/api/v1/care/patients/{pid}/treatments', headers=owner_headers, json=data)
    assert treatment.status_code == 201, treatment.text
    dose = {'treatment_id': treatment.json()['id'], 'scheduled_at': NOW.isoformat(), 'status': 'not_given'}
    assert entry(client, nh, pid, 'medication', dose).status_code == 422
    dose.update(status='done')
    first = entry(client, nh, pid, 'medication', dose)
    assert first.status_code == 201, first.text
    assert entry(client, nh, pid, 'medication', dose).status_code == 409
    dose.update(status='not_given', reason='Patient declined')
    corrected = entry(client, nh, pid, 'medication', dose, supersedes_id=first.json()['id'], correction_reason='Wrong dose record')
    assert corrected.status_code == 201, corrected.text
    assert corrected.json()['data']['status'] == 'not_given'
    assert first.json()['data']['treatment_snapshot']['medication'] == data['medication']
    bad = {**dose, 'scheduled_at': (NOW + timedelta(minutes=1)).isoformat()}
    assert entry(client, nh, pid, 'medication', bad).status_code == 422
    scheduled = client.get(f'/api/v1/care/patients/{pid}/treatment-schedule', headers=nh, params={'start': (NOW - timedelta(minutes=1)).isoformat()})
    assert scheduled.status_code == 200 and scheduled.json()[0]['status'] == 'not_given'


def test_roster_twelve_hours_overlap_attendance(client, owner_headers, care):
    pid, nurse, nh, family, fh = care
    shift = client.post(f'/api/v1/care/patients/{pid}/shifts', headers=owner_headers, json={'nurse_id': nurse['id'], 'starts_at': NOW.isoformat()})
    assert shift.status_code == 201, shift.text
    sid = shift.json()['id']
    assert datetime.fromisoformat(shift.json()['ends_at']) - datetime.fromisoformat(shift.json()['starts_at']) == timedelta(hours=12)
    assert client.post(f'/api/v1/care/patients/{pid}/shifts', headers=owner_headers, json={'nurse_id': nurse['id'], 'starts_at': (NOW + timedelta(hours=1)).isoformat()}).status_code == 409
    url = f'/api/v1/care/patients/{pid}/shifts/{sid}/attendance'
    assert client.post(url, headers=nh, json={'event': 'departure'}).status_code == 409
    assert client.post(url, headers=nh, json={'event': 'arrival'}).status_code == 200
    assert client.post(url, headers=nh, json={'event': 'arrival'}).status_code == 409
    assert client.post(url, headers=nh, json={'event': 'departure'}).status_code == 200
    assert client.get(f'/api/v1/care/patients/{pid}/shifts', headers=fh).status_code == 200
    assert any(row['event'] == 'roster_changed' for row in client.get('/api/v1/care/notifications', headers=fh).json())


def test_approved_diagnosis_and_doctor_access(client, owner_headers, care):
    pid, nurse, nh, family, fh = care
    doctor, dh = create_account(client, owner_headers, 'doctor')
    assert grant(client, owner_headers, pid, doctor['id']).status_code == 200
    data = {'diagnosis': 'Recorded medical diagnosis', 'approved_by': 'Doctor', 'approved_at': NOW.isoformat(), 'reason': 'Authorized clinical review'}
    assert client.put(f'/api/v1/care/patients/{pid}/diagnosis', headers=nh, json=data).status_code == 403
    assert client.put(f'/api/v1/care/patients/{pid}/diagnosis', headers=dh, json=data).status_code == 200
    assert client.put(f'/api/v1/care/patients/{pid}/diagnosis', headers=dh, json={**data, 'approved_by': 'Someone else'}).status_code == 422


def test_appointments_reports_upload_approval_and_security(client, owner_headers, care, tmp_path, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, 'CARE_UPLOAD_DIR', str(tmp_path))
    pid, nurse, nh, family, fh = care
    details = {'reason': 'Requested examination', 'location': 'Home', 'contact': 'Family phone', 'preferred_at': NOW.isoformat(), 'examination_name': 'Requested test', 'emergency_acknowledged': True}
    request = client.post(f'/api/v1/care/patients/{pid}/appointments', headers=fh, json={'kind': 'radiology', 'details': details})
    assert request.status_code == 201, request.text
    aid = request.json()['id']
    url = f'/api/v1/care/patients/{pid}/appointments/{aid}'
    assert client.put(url, headers=owner_headers, json={'status': 'confirmed', 'reason': 'Confirmed'}).status_code == 422
    assert client.put(url, headers=owner_headers, json={'status': 'confirmed', 'facility': 'Approved facility', 'scheduled_at': NOW.isoformat(), 'reason': 'Confirmed'}).status_code == 200
    docs = f'/api/v1/care/patients/{pid}/documents'
    assert client.post(docs, headers=fh, files={'file': ('bad.svg', b'<svg onload="alert(1)"></svg>', 'image/svg+xml')}, data={'consent_reference': 'Consent'}).status_code == 422
    uploaded = client.post(docs, headers=fh, files={'file': ('report.pdf', b'%PDF-1.4\nTest document', 'application/pdf')}, data={'consent_reference': 'Consent', 'appointment_id': aid})
    assert uploaded.status_code == 201, uploaded.text
    did = uploaded.json()['id']
    assert client.get(docs, headers=fh).json() == []
    assert client.get(f'{docs}/{did}/download', headers=fh).status_code == 404
    assert client.patch(f'{docs}/{did}/sharing', headers=owner_headers, json={'family_visible': True, 'reason': 'Approved report'}).status_code == 200
    response = client.get(f'{docs}/{did}/download', headers=fh)
    assert response.status_code == 200
    assert response.headers['cache-control'] == 'no-store'
    assert 'attachment' in response.headers['content-disposition']
    assert client.put(url, headers=owner_headers, json={'status': 'completed', 'reason': 'Exam completed'}).status_code == 200
    assert client.put(url, headers=owner_headers, json={'status': 'results_uploaded', 'reason': 'Approved report available'}).status_code == 200
    assert any(row['event'] == 'results_uploaded' for row in client.get('/api/v1/care/notifications', headers=fh).json())


def test_account_reset_disable_and_password_change_invalidate_tokens(client, owner_headers, care):
    pid, nurse, nh, family, fh = care
    response = client.post(f"/api/v1/care/accounts/{nurse['id']}/reset-password", headers=owner_headers, json={'password': 'NewCarePassword2026!', 'reason': 'Verified account recovery'})
    assert response.status_code == 204
    assert client.get('/api/v1/care/me', headers=nh).status_code == 401
    login = client.post('/api/v1/care/auth/login', data={'username': nurse['email'], 'password': 'NewCarePassword2026!'})
    headers = {'Authorization': 'Bearer ' + login.json()['access_token']}
    assert client.post('/api/v1/care/auth/change-password', headers=headers, json={'current_password': 'NewCarePassword2026!', 'new_password': 'AnotherCarePassword2026!'}).status_code == 204
    assert client.get('/api/v1/care/me', headers=headers).status_code == 401
    assert client.patch(f"/api/v1/care/accounts/{family['id']}", headers=owner_headers, json={'is_active': False}).status_code == 200
    assert client.get('/api/v1/care/me', headers=fh).status_code == 401


@pytest.mark.parametrize('kind,details', [('vac', {}), ('feeding_tube', {}), ('allergy', {}), ('doctor', {'emergency_acknowledged': False})])
def test_service_specific_required_fields(client, owner_headers, care, kind, details):
    pid, nurse, nh, family, fh = care
    data = {'reason': 'Service request', 'location': 'Home', 'contact': 'Phone', 'preferred_at': NOW.isoformat(), 'emergency_acknowledged': True, **details}
    assert client.post(f'/api/v1/care/patients/{pid}/appointments', headers=fh, json={'kind': kind, 'details': data}).status_code == 422


def test_notification_delivery_is_generic_idempotent_and_revocable(client, db, owner_headers, care, monkeypatch):
    from app.core.config import settings
    from app.patient_care import notifications as delivery, service as svc
    from app.patient_care.models import CareAccount, CareNotification, PatientAccess
    pid, nurse, nh, family, fh = care
    db.get(CareAccount, family['id']).phone = '+201000000000'
    monkeypatch.setattr(settings, 'SMS_PROVIDER', 'webhook')
    monkeypatch.setattr(settings, 'SMS_WEBHOOK_URL', 'https://sms.example.test/send')
    sent = []
    monkeypatch.setattr(delivery, '_send_sms', lambda phone, body: (sent.append((phone, body)) or True, 'webhook'))
    svc.notify(db, pid, 'important_update', 'private:glucose:250')
    db.commit()
    row = db.scalar(select(CareNotification).where(CareNotification.recipient == f"care:{family['id']}", CareNotification.event_key == 'private:glucose:250'))
    delivery.deliver(db, row.id, 'sms')
    delivery.deliver(db, row.id, 'sms')
    assert row.sms_status == 'accepted' and len(sent) == 1
    assert 'glucose' not in sent[0][1] and '250' not in sent[0][1]
    svc.notify(db, pid, 'important_update', 'after-revocation')
    db.commit()
    other = db.scalar(select(CareNotification).where(CareNotification.recipient == f"care:{family['id']}", CareNotification.event_key == 'after-revocation'))
    db.get(PatientAccess, (pid, family['id'])).is_active = False
    db.commit()
    delivery.deliver(db, other.id, 'sms')
    assert other.sms_status == 'revoked' and len(sent) == 1
    assert client.get('/api/v1/care/notifications', headers=fh).json() == []


def test_notification_permissions_and_no_automatic_retry_of_uncertain_send(client, db, owner_headers, care, monkeypatch):
    from app.core.config import settings
    from app.patient_care import notifications as delivery, service as svc
    from app.patient_care.models import CareAccount, CareNotification
    pid, nurse, nh, family, fh = care
    db.get(CareAccount, family['id']).phone = '+201000000000'
    monkeypatch.setattr(settings, 'SMS_PROVIDER', 'webhook')
    monkeypatch.setattr(settings, 'SMS_WEBHOOK_URL', 'https://sms.example.test/send')
    calls = []
    monkeypatch.setattr(delivery, '_send_sms', lambda phone, body: (calls.append(phone) and False, 'SEND_FAILED'))
    svc.notify(db, pid, 'daily_report', 'uncertain')
    db.commit()
    row = db.scalar(select(CareNotification).where(CareNotification.recipient == f"care:{family['id']}", CareNotification.event_key == 'uncertain'))
    delivery.deliver(db, row.id, 'sms')
    delivery.deliver(db, row.id, 'sms')
    assert row.sms_status == 'unknown' and len(calls) == 1
    assert grant(client, owner_headers, pid, family['id'], ['reports']).status_code == 200
    assert client.post(f'/api/v1/care/notifications/{row.id}/read', headers=fh).status_code == 204
    assert client.get(f'/api/v1/care/patients/{pid}', headers=fh).status_code == 404
    assert all('diagnosis' not in item for item in client.get('/api/v1/care/patients', headers=fh).json())
    assert client.get('/api/v1/care/overview', headers=fh).status_code == 403


def test_reminders_require_configuration_and_are_deduplicated(client, db, owner_headers, care, monkeypatch):
    from app.core.config import settings
    from app.patient_care import notifications as delivery
    from app.patient_care.models import CareAppointment, CareNotification, Patient
    pid, nurse, nh, family, fh = care
    db.add(CareAppointment(patient_id=pid, kind='doctor', details={}, status='confirmed', facility='Synthetic facility', scheduled_at=NOW + timedelta(minutes=30)))
    db.commit()
    monkeypatch.setattr(settings, 'CARE_VISIT_REMINDER_MINUTES', None)
    delivery.generate_reminders(db, NOW)
    assert not db.scalar(select(CareNotification.id).where(CareNotification.event == 'upcoming_visit'))
    monkeypatch.setattr(settings, 'CARE_VISIT_REMINDER_MINUTES', 60)
    delivery.generate_reminders(db, NOW)
    initial = len(db.scalars(select(CareNotification).where(CareNotification.event == 'upcoming_visit')).all())
    delivery.generate_reminders(db, NOW)
    assert initial > 0 and len(db.scalars(select(CareNotification).where(CareNotification.event == 'upcoming_visit')).all()) == initial
    assert entry(client, nh, pid, 'vital', {'glucose': 100}).status_code == 201
    delivery.generate_reminders(db, NOW + timedelta(hours=5))
    assert not db.scalar(select(CareNotification.id).where(CareNotification.event == 'monitoring_due'))
    db.get(Patient, pid).monitoring_plan = {'interval_minutes': 120, 'authorized_by': 'Doctor', 'authorization_reference': 'Synthetic order'}
    db.commit()
    delivery.generate_reminders(db, NOW + timedelta(hours=5))
    assert db.scalar(select(CareNotification.id).where(CareNotification.event == 'monitoring_due'))


def test_physio_assignment_progress_and_appointment_schedule_preservation(client, owner_headers, care):
    pid, nurse, nh, family, fh = care
    therapist, th = create_account(client, owner_headers, 'therapist')
    assert grant(client, owner_headers, pid, therapist['id']).status_code == 200
    response = client.post(f'/api/v1/care/patients/{pid}/appointments', headers=fh, json={'kind': 'physiotherapy', 'details': {'reason': 'Synthetic rehabilitation request', 'location': 'Home', 'contact': 'Phone', 'preferred_at': NOW.isoformat(), 'emergency_acknowledged': True}})
    aid = response.json()['id']
    url = f'/api/v1/care/patients/{pid}/appointments/{aid}'
    assert client.put(url, headers=owner_headers, json={'status': 'confirmed', 'provider_id': therapist['id'], 'scheduled_at': NOW.isoformat(), 'reason': 'Assigned therapist'}).status_code == 200
    data = {'appointment_id': aid, 'assessment_before': 'Before', 'assessment_after': 'After', 'progress_notes': 'Synthetic progress', 'total_sessions': 10, 'completed_sessions': 2}
    assert entry(client, nh, pid, 'physiotherapy', data).status_code == 403
    assert entry(client, th, pid, 'physiotherapy', {**data, 'completed_sessions': 11}).status_code == 422
    assert entry(client, th, pid, 'physiotherapy', data).status_code == 201
    completed = client.put(url, headers=owner_headers, json={'status': 'completed', 'reason': 'Session completed'})
    assert completed.status_code == 200
    assert completed.json()['provider_id'] == therapist['id'] and completed.json()['scheduled_at'] is not None


def test_private_headers_and_image_reencoding(client, owner_headers, care, tmp_path, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, 'CARE_UPLOAD_DIR', str(tmp_path))
    pid, nurse, nh, family, fh = care
    response = client.get(f'/api/v1/care/patients/{pid}', headers=owner_headers)
    assert response.headers['cache-control'] == 'no-store'
    image = Image.new('RGB', (10, 10), 'red')
    raw = io.BytesIO()
    image.save(raw, 'PNG')
    docs = f'/api/v1/care/patients/{pid}/documents'
    response = client.post(docs, headers=fh, files={'file': ('../../photo.png', raw.getvalue(), 'image/png')}, data={'consent_reference': 'Synthetic consent'})
    assert response.status_code == 201
    assert response.json()['filename'] == 'photo.png' and response.json()['content_type'] == 'image/jpeg'
    other = create_patient(client, owner_headers, 'Other')
    assert client.get(f'/api/v1/care/patients/{other}/documents/{response.json()["id"]}/download', headers=owner_headers).status_code == 404


def test_encrypted_backup_integrity():
    from scripts.care_backup import decrypt, encrypt
    value = b'SyntheticBackupPassword2026!'
    payload = encrypt(b'synthetic private archive', value)
    assert b'synthetic private archive' not in payload
    assert decrypt(payload, value) == b'synthetic private archive'
    with pytest.raises(Exception):
        decrypt(payload, b'WrongSyntheticPassword')
    with pytest.raises(Exception):
        decrypt(payload[:-1] + bytes([payload[-1] ^ 1]), value)


def test_family_sees_only_current_prescriptions(client, owner_headers, care):
    pid, nurse, nh, family, fh = care
    today = datetime.now(timezone.utc).astimezone(ZoneInfo('Africa/Cairo')).date()
    base = {'dose': 'Authorized dose', 'route': 'oral', 'frequency': 'Daily', 'scheduled_times': ['09:00:00'], 'prescribing_doctor': 'Doctor', 'authorization_reference': 'Signed order'}
    for name, start, end in [('Expired', today - timedelta(days=2), today - timedelta(days=1)), ('Current', today, today), ('Future', today + timedelta(days=1), today + timedelta(days=2))]:
        response = client.post(f'/api/v1/care/patients/{pid}/treatments', headers=owner_headers, json={**base, 'medication': name, 'start_date': start.isoformat(), 'end_date': end.isoformat()})
        assert response.status_code == 201, response.text
    url = f'/api/v1/care/patients/{pid}/treatments'
    assert [row['data']['medication'] for row in client.get(url, headers=fh).json()] == ['Current']
    assert len(client.get(url, headers=nh).json()) == 3


def test_admin_can_cancel_shift_after_nurse_access_revocation(client, owner_headers, care):
    pid, nurse, nh, family, fh = care
    data = {'nurse_id': nurse['id'], 'starts_at': NOW.isoformat()}
    response = client.post(f'/api/v1/care/patients/{pid}/shifts', headers=owner_headers, json=data)
    assert response.status_code == 201, response.text
    sid = response.json()['id']
    assert grant(client, owner_headers, pid, nurse['id'], active=False).status_code == 200
    response = client.put(f'/api/v1/care/patients/{pid}/shifts/{sid}', headers=owner_headers, json={**data, 'cancelled': True, 'reason': 'Nurse access revoked'})
    assert response.status_code == 200, response.text
    assert response.json()['cancelled'] is True
    assert client.post(f'/api/v1/care/patients/{pid}/shifts', headers=owner_headers, json=data).status_code == 422
