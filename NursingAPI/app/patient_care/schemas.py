from datetime import date, datetime, time
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, SecretStr, model_validator

Role = Literal['patient', 'family', 'nurse', 'doctor', 'therapist']
Permission = Literal['profile', 'treatments', 'monitoring', 'reports', 'roster', 'appointments', 'documents']
Short = Annotated[str, Field(min_length=1, max_length=500)]
Note = Annotated[str, Field(max_length=5000)]


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, allow_inf_nan=False)


class AccountCreate(Input):
    email: str | None = Field(default=None, min_length=5, max_length=254, pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    username: str | None = Field(default=None, pattern=r'^[A-Za-z0-9._-]{3,50}$')
    full_name: Short
    role: Role
    password: str = Field(min_length=12, max_length=128)
    phone: str | None = Field(default=None, pattern=r'^\+?[0-9]{10,15}$')

    @model_validator(mode='after')
    def identifier_required(self):
        if not self.email and not self.username:
            raise ValueError('Provide a username or an email address')
        if self.username:
            self.username = self.username.lower()
        return self


class FamilyRegister(Input):
    full_name: Short
    phone: str = Field(pattern=r'^\+?[0-9]{10,15}$')
    username: str | None = Field(default=None, pattern=r'^[A-Za-z0-9._-]{3,50}$')
    email: str | None = Field(default=None, min_length=5, max_length=254, pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    password: str = Field(min_length=8, max_length=128)

    @model_validator(mode='after')
    def identifier_required(self):
        if not self.email and not self.username:
            raise ValueError('Provide a username or an email address')
        if self.username:
            self.username = self.username.lower()
        return self


class AccountUpdate(Input):
    is_active: bool | None = None
    full_name: Short | None = None
    username: str | None = Field(default=None, pattern=r'^[A-Za-z0-9._-]{3,50}$')
    phone: str | None = Field(default=None, pattern=r'^\+?[0-9]{10,15}$')

    @model_validator(mode='after')
    def changes(self):
        if not self.model_fields_set or ('is_active' in self.model_fields_set and self.is_active is None) or ('full_name' in self.model_fields_set and self.full_name is None):
            raise ValueError('Provide a valid account change')
        if self.username:
            self.username = self.username.lower()
        return self


class NotificationSetup(Input):
    provider: Literal['', 'twilio', 'webhook']
    account_sid: SecretStr | None = None
    auth_token: SecretStr | None = None
    from_number: str | None = Field(default=None, pattern=r'^\+[1-9][0-9]{7,14}$')
    admin_phone: str | None = Field(default=None, pattern=r'^\+?[0-9]{10,15}$')
    visit_reminder_minutes: int | None = Field(default=None, ge=1, le=10080)

    @model_validator(mode='after')
    def credentials(self):
        import re
        if self.account_sid and not re.fullmatch(r'AC[0-9a-fA-F]{32}', self.account_sid.get_secret_value()):
            raise ValueError('Use a valid Twilio Account SID')
        if self.auth_token and not 16 <= len(self.auth_token.get_secret_value()) <= 128:
            raise ValueError('Use a valid provider authentication token')
        if self.admin_phone:
            from app.service_requests.notifications import _to_e164_eg
            if not _to_e164_eg(self.admin_phone):
                raise ValueError('Use a valid administration phone number')
        return self


class NotificationTest(Input):
    phone: str = Field(pattern=r'^\+?[0-9]{10,15}$')
    confirm_send: Literal[True]


class PasswordReset(Input):
    password: str = Field(min_length=12, max_length=128)
    reason: Short


class PasswordChange(Input):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class Threshold(Input):
    minimum: float | None = None
    maximum: float | None = None

    @model_validator(mode='after')
    def order(self):
        if self.minimum is None and self.maximum is None:
            raise ValueError('A threshold needs a minimum or maximum')
        if self.minimum is not None and self.maximum is not None and self.minimum >= self.maximum:
            raise ValueError('Minimum must be below maximum')
        return self


class MonitoringPlan(Input):
    interval_minutes: int | None = Field(default=None, ge=1, le=10080)
    thresholds: dict[Literal['systolic', 'diastolic', 'heart_rate', 'respiratory_rate', 'temperature', 'spo2', 'glucose', 'pain'], Threshold] = Field(default_factory=dict)
    authorized_by: Short | None = None
    authorization_reference: Short | None = None
    period_start: time | None = None

    @model_validator(mode='after')
    def authorization(self):
        if (self.thresholds or self.interval_minutes or self.period_start) and not (self.authorized_by and self.authorization_reference):
            raise ValueError('Monitoring settings require medical authorization')
        return self


class PatientCreate(Input):
    full_name: Short
    identification: str | None = Field(default=None, max_length=100)
    age: int = Field(ge=0, le=130)
    medical_history: Note = ''
    current_condition: Note = ''
    internal_notes: Note | None = None
    monitoring_plan: MonitoringPlan = Field(default_factory=MonitoringPlan)


class Diagnosis(Input):
    diagnosis: Short
    approved_by: Short
    approved_at: AwareDatetime
    reason: Short


class AccessGrant(Input):
    permissions: list[Permission] = Field(min_length=1, max_length=7)
    is_active: bool = True
    consent_reference: Short | None = None
    consent_at: AwareDatetime | None = None


class Vital(Input):
    systolic: float | None = Field(default=None, ge=0)
    diastolic: float | None = Field(default=None, ge=0)
    heart_rate: float | None = Field(default=None, ge=0)
    respiratory_rate: float | None = Field(default=None, ge=0)
    temperature: float | None = None
    spo2: float | None = Field(default=None, ge=0, le=100)
    glucose: float | None = Field(default=None, ge=0)
    pain: int | None = Field(default=None, ge=0, le=10)
    consciousness: Short | None = None
    skin: Note | None = None
    wound_location: Short | None = None
    wound_size: Short | None = None
    wound_appearance: Note | None = None
    pressure_ulcer: Note | None = None
    edema: Note | None = None
    skin_color: Short | None = None
    observations: Note | None = None

    @model_validator(mode='after')
    def nonempty(self):
        if not any(value is not None for value in self.model_dump().values()):
            raise ValueError('At least one measurement or observation is required')
        return self


class Fluid(Input):
    direction: Literal['intake', 'output']
    type: Literal['iv', 'oral', 'enteral', 'other_intake', 'urine', 'vomiting', 'drainage', 'diarrhea', 'other_output']
    quantity_ml: float = Field(ge=0, le=100000)
    notes: Note = ''

    @model_validator(mode='after')
    def direction_matches(self):
        intake = self.type in ('iv', 'oral', 'enteral', 'other_intake')
        if intake != (self.direction == 'intake'):
            raise ValueError('Fluid type does not match direction')
        return self


class DailyReport(Input):
    general_condition: Short
    consciousness: Note = ''
    complaints_symptoms: Note = ''
    vital_signs: Note = ''
    skin_assessment: Note = ''
    wound_pressure_ulcer: Note = ''
    medications: Note = ''
    fluid_intake_output: Note = ''
    interventions: Note = ''
    patient_response: Note = ''
    significant_changes: Note = ''
    recommendations: Note = ''


class HandoverReport(Input):
    beginning_condition: Short
    ending_condition: Short
    medications_administered_pending: Note = ''
    vital_signs: Note = ''
    fluid_balance: Note = ''
    skin_wound: Note = ''
    events_complications: Note = ''
    pending_tasks: Note = ''
    incoming_instructions: Note = ''
    outgoing_nurse: Short
    incoming_nurse: Short


class Treatment(Input):
    medication: Short
    dose: Short
    route: Short
    frequency: Short
    scheduled_times: list[time] = Field(min_length=1, max_length=24)
    start_date: date
    end_date: date
    prescribing_doctor: Short
    authorization_reference: Short
    instructions: Note = ''

    @model_validator(mode='after')
    def dates(self):
        if self.end_date < self.start_date:
            raise ValueError('End date is before start date')
        return self


class Administration(Input):
    treatment_id: int = Field(gt=0)
    scheduled_at: AwareDatetime
    status: Literal['pending', 'done', 'not_given', 'delayed']
    reason: Short | None = None

    @model_validator(mode='after')
    def reason_required(self):
        if self.status in ('not_given', 'delayed') and not self.reason:
            raise ValueError('A reason is required')
        return self


class PhysioSession(Input):
    appointment_id: int = Field(gt=0)
    assessment_before: Short
    assessment_after: Short
    progress_notes: Note
    total_sessions: int = Field(ge=1, le=1000)
    completed_sessions: int = Field(ge=1, le=1000)

    @model_validator(mode='after')
    def totals(self):
        if self.completed_sessions > self.total_sessions:
            raise ValueError('Completed sessions exceed total')
        return self


EntryData = Vital | Fluid | DailyReport | HandoverReport | Administration | PhysioSession
ENTRY_SCHEMAS = {'vital': Vital, 'fluid': Fluid, 'daily': DailyReport, 'handover': HandoverReport, 'medication': Administration, 'physiotherapy': PhysioSession}


class EntryCreate(Input):
    kind: Literal['vital', 'fluid', 'daily', 'handover', 'medication', 'physiotherapy']
    observed_at: AwareDatetime
    data: dict
    supersedes_id: UUID | None = None
    correction_reason: Short | None = None

    @model_validator(mode='after')
    def typed_data(self):
        self.data = ENTRY_SCHEMAS[self.kind].model_validate(self.data).model_dump(mode='json')
        if self.supersedes_id and not self.correction_reason:
            raise ValueError('Corrections require a reason')
        return self


class ShareUpdate(Input):
    family_visible: bool
    reason: Short


class ShiftCreate(Input):
    nurse_id: int = Field(gt=0)
    starts_at: AwareDatetime


class ShiftUpdate(Input):
    nurse_id: int = Field(gt=0)
    starts_at: AwareDatetime
    cancelled: bool = False
    reason: Short


class Attendance(Input):
    event: Literal['arrival', 'departure']


class AppointmentDetails(Input):
    home_service: Literal['iron_infusion', 'random_glucose'] | None = None
    patient_identification: Short | None = None
    reason: Short
    complaint: Note = ''
    symptoms: Note = ''
    symptom_duration: Short | None = None
    current_condition: Note = ''
    stability: Literal['stable', 'deteriorating', 'unknown'] = 'unknown'
    latest_vitals: Vital | None = None
    medications: Note = ''
    previous_reports: Note = ''
    examination_name: Short | None = None
    examination_details: Note = ''
    location: Short
    contact: Short
    preferred_at: AwareDatetime
    wound_location: Short | None = None
    wound_type: Literal['post_surgical', 'pressure_ulcer', 'other'] | None = None
    surgery_date: date | None = None
    wound_size_condition: Note = ''
    existing_vac: bool | None = None
    tube_type: Short | None = None
    tube_existing: bool | None = None
    last_tube_replacement: date | None = None
    allergy_test_type: Short | None = None
    suspected_allergen: Short | None = None
    previous_reactions: Note = ''
    known_allergies: Note = ''
    triage: dict | None = None
    emergency_acknowledged: bool

    @model_validator(mode='after')
    def acknowledge(self):
        if not self.emergency_acknowledged:
            raise ValueError('Emergency warning must be acknowledged')
        return self


class AppointmentCreate(Input):
    kind: Literal['doctor', 'vac', 'feeding_tube', 'allergy', 'physiotherapy', 'radiology', 'laboratory', 'home_visit']
    details: AppointmentDetails

    @model_validator(mode='after')
    def required_fields(self):
        if self.details.home_service is not None and self.kind != 'home_visit':
            raise ValueError('Home services require a home visit request')
        fields = {'vac': ['wound_location', 'wound_type', 'existing_vac'], 'feeding_tube': ['tube_type', 'tube_existing'], 'allergy': ['allergy_test_type', 'suspected_allergen'], 'radiology': ['examination_name'], 'laboratory': ['examination_name']}
        for field in fields.get(self.kind, []):
            if getattr(self.details, field) is None:
                raise ValueError(f'{field} is required for this service')
        return self


class AppointmentUpdate(Input):
    status: Literal['under_review', 'confirmed', 'completed', 'results_uploaded', 'cancelled']
    provider_id: int | None = Field(default=None, gt=0)
    facility: Short | None = None
    scheduled_at: AwareDatetime | None = None
    reason: Short
