"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const base = String(window.APP_CONFIG?.API_BASE_URL || "").replace(/\/+$/, "") + "/api/v1/care";
  const key = "hayah_care_token";
  let token = sessionStorage.getItem(key), actor, patientId, activeTab = "overview", language = sessionStorage.getItem("hayah_care_language") || "ar", permissions = [], patients = [], accountRows = [], view = "dashboard", dashboardTab = "patients", reportKind = "daily";
  const rawView = new URLSearchParams(location.search).get("view");
  const isStaffView = ["staff", "admin", "nurse"].includes(rawView);
  const loginMode = isStaffView ? "staff" : "family";
  const periodStarts = new Map(), doseStarts = new Map();
  const words = {
    portal: ["الرعاية والمتابعة", "Care and monitoring"], administration: ["الإدارة", "Administration"], logout: ["خروج", "Sign out"], admin_created: ["الحسابات تنشئها الإدارة فقط. لاستعادة الحساب تواصل مع الإدارة.", "Administration creates all accounts. Contact administration for account recovery."], email: ["البريد الإلكتروني", "Email"], password: ["كلمة المرور", "Password"], login: ["دخول", "Sign in"], continue_admin: ["المتابعة بحساب الإدارة", "Continue as administrator"], change_password: ["تغيير كلمة المرور", "Change password"], notifications: ["الإشعارات", "Notifications"], patients: ["المرضى", "Patients"], search: ["بحث", "Search"], add_patient: ["إضافة مريض", "Add patient"], accounts: ["الحسابات والصلاحيات", "Accounts and access"], choose_patient: ["اختر مريضًا لعرض ملفه.", "Choose a patient to view their record."], save: ["حفظ", "Save"], profile: ["ملف المريض", "Patient profile"], treatments: ["العلاجات", "Treatments"], monitoring: ["المتابعة والسوائل", "Monitoring and fluids"], reports: ["تقارير التمريض", "Nursing reports"], roster: ["جدول التمريض", "Nursing roster"], appointments: ["الخدمات والزيارات", "Services and visits"], documents: ["الملفات والنتائج", "Documents and results"], audit: ["سجل المراجعة", "Audit trail"], add: ["إضافة", "Add"], edit: ["تعديل", "Edit"], empty: ["لا توجد سجلات.", "No records."], reason: ["السبب", "Reason"], full_name: ["الاسم", "Name"], age: ["العمر", "Age"], identification: ["معرّف المريض", "Patient identification"], medical_history: ["التاريخ المرضي", "Medical history"], current_condition: ["الحالة الحالية", "Current condition"], internal_notes: ["ملاحظات إدارية داخلية", "Internal administration notes"], diagnosis: ["التشخيص المعتمد", "Approved diagnosis"], approved_by: ["الطبيب المعتمد", "Approving doctor"], approved_at: ["وقت الاعتماد", "Approval time"], monitoring_plan: ["خطة المتابعة المعتمدة", "Authorized monitoring plan"], role: ["الدور", "Role"], family: ["فرد الأسرة", "Family member"], patient: ["المريض", "Patient"], nurse: ["التمريض", "Nurse"], doctor: ["الطبيب", "Doctor"], therapist: ["أخصائي العلاج الطبيعي", "Physiotherapist"], admin: ["الإدارة", "Administration"], phone: ["الهاتف", "Phone"], is_active: ["نشط", "Active"], consent_reference: ["مرجع الموافقة / التفويض القانوني", "Consent / legal authorization reference"], consent_at: ["وقت الموافقة", "Consent time"], permissions: ["الصلاحيات", "Permissions"], account_id: ["الحساب", "Account"], medication: ["اسم الدواء", "Medication"], dose: ["الجرعة الموصوفة", "Prescribed dose"], route: ["طريقة الإعطاء", "Route"], frequency: ["التكرار", "Frequency"], scheduled_times: ["أوقات الجرعات (مفصولة بفواصل)", "Dose times (comma-separated)"], start_date: ["تاريخ البداية", "Start date"], end_date: ["تاريخ النهاية", "End date"], prescribing_doctor: ["الطبيب الواصف", "Prescribing doctor"], authorization_reference: ["مرجع الأمر الطبي", "Medical authorization reference"], instructions: ["تعليمات واحتياطات", "Instructions and precautions"], treatment_id: ["العلاج", "Treatment"], scheduled_at: ["الموعد المحدد", "Scheduled time"], observed_at: ["وقت التسجيل / القياس", "Observation time"], status: ["الحالة", "Status"], pending: ["معلق", "Pending"], done: ["تم الإعطاء", "Done"], not_given: ["لم يُعطَ", "Not given"], delayed: ["متأخر", "Delayed"], daily: ["التقرير اليومي", "Daily nursing report"], handover: ["تسليم الوردية", "Shift handover"], vital: ["العلامات الحيوية", "Vital signs"], fluid: ["السوائل", "Fluid"], physiotherapy: ["العلاج الطبيعي", "Physiotherapy"], general_condition: ["الحالة العامة", "General condition"], consciousness: ["مستوى الوعي", "Consciousness"], complaints_symptoms: ["الشكاوى والأعراض", "Complaints and symptoms"], vital_signs: ["ملخص العلامات الحيوية", "Vital-sign summary"], skin_assessment: ["تقييم الجلد", "Skin assessment"], wound_pressure_ulcer: ["الجروح وقرح الضغط", "Wounds and pressure ulcers"], medications: ["الأدوية", "Medications"], fluid_intake_output: ["السوائل الداخلة والخارجة", "Fluid intake and output"], interventions: ["التدخلات والإجراءات", "Interventions and procedures"], patient_response: ["استجابة المريض", "Patient response"], significant_changes: ["التغيرات المهمة", "Significant changes"], recommendations: ["التوصيات والملاحظات", "Recommendations and notes"], beginning_condition: ["الحالة بداية الوردية", "Start-of-shift condition"], ending_condition: ["الحالة نهاية الوردية", "End-of-shift condition"], medications_administered_pending: ["الأدوية المعطاة والمعلقة", "Administered and pending medications"], fluid_balance: ["ملخص توازن السوائل", "Fluid balance summary"], skin_wound: ["حالة الجلد والجروح", "Skin and wound condition"], events_complications: ["الأحداث والمضاعفات", "Events and complications"], pending_tasks: ["المهام المعلقة", "Pending tasks"], incoming_instructions: ["تعليمات للتمريض المستلم", "Incoming nurse instructions"], outgoing_nurse: ["التمريض المسلّم", "Outgoing nurse"], incoming_nurse: ["التمريض المستلم", "Incoming nurse"], systolic: ["الضغط الانقباضي mmHg", "Systolic BP mmHg"], diastolic: ["الضغط الانبساطي mmHg", "Diastolic BP mmHg"], heart_rate: ["نبض القلب / دقيقة", "Heart rate / min"], respiratory_rate: ["التنفس / دقيقة", "Respiratory rate / min"], temperature: ["الحرارة °C", "Temperature °C"], spo2: ["تشبع الأكسجين %", "SpO2 %"], glucose: ["السكر mg/dL", "Glucose mg/dL"], pain: ["الألم 0–10", "Pain 0–10"], skin: ["حالة الجلد", "Skin condition"], wound_location: ["مكان الجرح", "Wound location"], wound_size: ["حجم الجرح", "Wound size"], wound_appearance: ["مظهر الجرح", "Wound appearance"], pressure_ulcer: ["قرح الضغط", "Pressure ulcers"], edema: ["الوذمة والتورم", "Edema and swelling"], skin_color: ["لون الجلد", "Skin color"], observations: ["ملاحظات إضافية", "Additional observations"], direction: ["الاتجاه", "Direction"], intake: ["داخل", "Intake"], output: ["خارج", "Output"], type: ["النوع", "Type"], quantity_ml: ["الكمية مل", "Quantity mL"], notes: ["ملاحظات", "Notes"], iv: ["سوائل وريدية", "IV fluids"], oral: ["سوائل بالفم", "Oral fluids"], enteral: ["تغذية معوية", "Enteral feeding"], other_intake: ["داخل آخر", "Other intake"], urine: ["بول", "Urine"], vomiting: ["قيء", "Vomiting"], drainage: ["تصريف", "Drainage"], diarrhea: ["إسهال", "Diarrhea"], other_output: ["خارج آخر", "Other output"], nurse_id: ["التمريض", "Nurse"], nurse_name: ["اسم التمريض", "Nurse name"], starts_at: ["بداية الوردية", "Shift start"], ends_at: ["نهاية الوردية", "Shift end"], arrived_at: ["الحضور", "Arrival"], departed_at: ["المغادرة", "Departure"], cancelled: ["ملغي", "Cancelled"], arrival: ["تسجيل الحضور", "Record arrival"], departure: ["تسجيل المغادرة", "Record departure"], kind: ["الخدمة", "Service"], vac: ["جهاز فاكيوم الجروح", "Wound VAC"], feeding_tube: ["أنبوب التغذية", "Feeding tube"], allergy: ["اختبار حساسية", "Allergy testing"], radiology: ["الأشعة", "Radiology"], laboratory: ["التحاليل", "Laboratory"], home_visit: ["زيارة منزلية", "Home visit"], complaint: ["الشكوى الرئيسية", "Main complaint"], symptoms: ["الأعراض الحالية", "Current symptoms"], symptom_duration: ["مدة الأعراض", "Symptom duration"], stability: ["استقرار الحالة", "Stability"], stable: ["مستقر", "Stable"], deteriorating: ["تدهور", "Deteriorating"], unknown: ["غير معلوم", "Unknown"], previous_reports: ["تقارير وتحاليل سابقة", "Previous reports and laboratory results"], examination_name: ["اسم الفحص المحدد", "Exact examination or test"], examination_details: ["تفاصيل الفحص", "Examination details"], location: ["الموقع", "Location"], contact: ["بيانات الاتصال", "Contact details"], preferred_at: ["الموعد المفضل", "Preferred visit time"], wound_type: ["نوع الجرح", "Wound type"], post_surgical: ["بعد جراحة", "Post-surgical"], surgery_date: ["تاريخ الجراحة", "Surgery date"], wound_size_condition: ["حجم الجرح وحالته", "Wound size and condition"], existing_vac: ["يستخدم جهاز VAC بالفعل", "Already using VAC"], tube_type: ["نوع أنبوب التغذية", "Feeding-tube type"], tube_existing: ["الأنبوب موجود بالفعل", "Tube already present"], last_tube_replacement: ["آخر تغيير للأنبوب", "Last tube replacement"], allergy_test_type: ["نوع اختبار الحساسية", "Allergy-test type"], suspected_allergen: ["المادة المشتبه بها", "Suspected allergen"], previous_reactions: ["تفاعلات حساسية سابقة", "Previous allergic reactions"], known_allergies: ["حساسيات معروفة", "Known allergies"], emergency_acknowledged: ["أقر أن الطلب ليس بديلًا عن خدمات الطوارئ", "I understand this request does not replace emergency care"], provider_id: ["مقدم الخدمة", "Provider"], facility: ["المرفق / موقع مقدم الخدمة", "Facility / provider location"], under_review: ["قيد المراجعة", "Under review"], new: ["جديد", "New request"], confirmed: ["مؤكد", "Confirmed"], completed: ["مكتمل", "Completed"], results_uploaded: ["النتائج مرفوعة", "Results uploaded"], filename: ["اسم الملف", "Filename"], family_visible: ["معتمد للأسرة", "Authorized for family"], download: ["تنزيل", "Download"], approve: ["اعتماد للأسرة", "Authorize for family"], revoke: ["إلغاء العرض للأسرة", "Revoke family visibility"], correct: ["تصحيح مع الاحتفاظ بالأصل", "Correct, preserving original"], correction_reason: ["سبب التصحيح", "Correction reason"], author_name: ["المسجل", "Author"], assessment_before: ["التقييم قبل الجلسة", "Assessment before session"], assessment_after: ["التقييم بعد الجلسة", "Assessment after session"], progress_notes: ["ملاحظات التقدم", "Progress notes"], total_sessions: ["إجمالي الجلسات", "Total sessions"], completed_sessions: ["الجلسات المكتملة", "Completed sessions"], appointment_id: ["الزيارة", "Appointment"], interval_minutes: ["فاصل المتابعة بالدقائق", "Monitoring interval in minutes"], authorized_by: ["اسم المفوّض الطبي", "Medical authorizer"], period_start: ["بداية فترة السوائل اليومية", "Daily fluid-period start"], emergency: ["إذا كانت الحالة طارئة أو تتدهور، اطلب الرعاية الطبية الطارئة فورًا ولا تنتظر مراجعة الطلب عبر الموقع. هذا النظام لا يشخّص الحالة.", "For an emergency or deterioration, seek immediate emergency medical care. Do not wait for online review. This system does not diagnose conditions."], saved: ["تم الحفظ.", "Saved."], loading: ["جارٍ التحميل…", "Loading…"], network: ["تعذر الوصول للخادم. يجب تشغيل أو نشر الـ API واستخدام عنوان HTTPS صالح.", "Server unreachable. Start or deploy the API and configure a valid HTTPS address."], current_password: ["كلمة المرور الحالية", "Current password"], new_password: ["كلمة المرور الجديدة", "New password"], reset_password: ["استعادة الحساب", "Recover account"], deactivate: ["إيقاف الحساب", "Suspend account"], activate: ["تفعيل الحساب", "Activate account"], grant: ["تعديل صلاحية المريض", "Manage patient access"], print: ["طباعة التقرير", "Print report"], summary: ["ملخص فترة 24 ساعة", "24-hour summary"], intake_ml: ["إجمالي الداخل مل", "Total intake mL"], output_ml: ["إجمالي الخارج مل", "Total output mL"], balance_ml: ["الصافي = الداخل − الخارج", "Net = intake − output"], previous_balance_ml: ["صافي الفترة السابقة", "Previous period balance"], chart: ["اتجاه القياسات", "Measurement trend"], hourly: ["السوائل حسب الساعة", "Hourly fluid chart"], mark_read: ["تمت القراءة", "Mark read"], session_remaining: ["الجلسات المتبقية", "Remaining sessions"]
  };
  Object.assign(words, {
    new_request: ["طلب جديد", "New request"], appointment_confirmed: ["تأكيد موعد", "Appointment confirmed"], appointment_changed: ["تغيير موعد", "Appointment changed"], appointment_cancelled: ["إلغاء موعد", "Appointment cancelled"], roster_changed: ["تحديث جدول التمريض", "Nursing roster changed"], nurse_assigned: ["تعيين التمريض", "Nurse assigned"], important_update: ["تحديث مهم في الملف الآمن", "Important secure-record update"], monitoring_due: ["موعد متابعة مستحق وفق الخطة", "Monitoring due under the care plan"], upcoming_visit: ["تذكير بزيارة قادمة", "Upcoming visit reminder"], daily_report: ["تقرير يومي معتمد متاح", "Approved daily report available"], handover_report: ["تسليم وردية معتمد متاح", "Approved shift handover available"], therapy_report: ["تقرير علاج طبيعي معتمد متاح", "Approved physiotherapy report available"], report_submitted: ["تقرير ينتظر مراجعة الإدارة", "Report awaiting administration review"], profile_updated: ["تحديث ملف المريض", "Patient profile updated"], treatment_changed: ["تحديث علاج معتمد", "Authorized treatment changed"], not_configured: ["غير مهيأ", "Not configured"], accepted: ["قبله مقدم الخدمة؛ ليس تأكيد تسليم", "Provider accepted; not confirmed delivered"], missing_phone: ["لا يوجد رقم هاتف", "Missing phone"], revoked: ["ألغيت الصلاحية", "Access revoked"], unknown: ["نتيجة الإرسال غير مؤكدة", "Submission outcome uncertain"], rate_limited: ["ينتظر حد الإرسال", "Waiting for rate limit"], delivery_setup: ["SMS / WhatsApp غير مهيأ: يلزم حساب رسمي وبيانات مزود الخدمة. الإشعارات داخل النظام تعمل.", "SMS / WhatsApp is not configured: official provider credentials are required. In-system notifications work."]
  });
  Object.assign(words, {
    dashboard: ["الرئيسية", "Dashboard"], refresh: ["تحديث", "Refresh"], close: ["إغلاق", "Close"], nurse_dashboard: ["واجهة التمريض", "Nursing workspace"], family_dashboard: ["واجهة المريض والأسرة", "Patient and family workspace"], admin_dashboard: ["إدارة رعاية المرضى", "Patient-care administration"], doctor_dashboard: ["الملفات الطبية المسندة", "Assigned medical records"], therapist_dashboard: ["متابعة العلاج الطبيعي", "Physiotherapy workspace"], service_admin: ["طلبات الموقع والخدمات", "Website requests and services"], vitals: ["العلامات الحيوية", "Vital signs"], fluids: ["خريطة السوائل", "Fluid balance chart"], quick_actions: ["إجراءات سريعة", "Quick actions"], mark_done: ["Done · تم الإعطاء", "Done · administered"], dose_schedule: ["جدول العلاجات خلال 24 ساعة", "24-hour medication schedule"], period_from: ["بداية فترة الـ 24 ساعة", "24-hour period starts at"], choose_period: ["حدّد بداية الفترة لعرض 24 ساعة وحساب الإجمالي. لا توجد بداية يوم مفترضة.", "Choose the reporting start to view 24 hours and totals. No daily start is assumed."], total: ["الإجمالي", "Total"], hour: ["الساعة", "Hour"], record_fluid: ["تسجيل سوائل", "Record fluids"], report_review_notice: ["التقرير يصل للإدارة فور إرساله، ويظهر للأسرة بعد اعتماد الإدارة حسب الصلاحيات.", "Reports reach administration on submission and become visible to family after administration approval."], no_assigned_patients: ["لم تُسند إليك حالة بعد", "No patient has been assigned yet"], assignment_help: ["حسابك يعمل، لكن الإدارة لم تمنحك الوصول إلى ملف مريض. اطلب منها فتح ملف المريض ثم «إسناد الحسابات» واختيار حسابك. بعد ذلك اضغط تحديث.", "Your account works, but administration has not granted patient access. Ask them to open the patient record, choose Assign accounts and select your account, then refresh."], no_search_matches: ["لا توجد نتائج لهذا الاسم. امسح البحث لعرض الحالات المسندة.", "No names match. Clear the search to show assigned patients."], no_patients_admin: ["ابدأ بإنشاء أول ملف مريض", "Start with your first patient record"], setup_patient: ["1 · ملف المريض", "1 · Patient record"], setup_patient_help: ["أدخل الاسم والسن والتاريخ المرضي والحالة الحالية.", "Enter name, age, medical history and current condition."], setup_accounts: ["2 · حسابات فردية", "2 · Individual accounts"], setup_accounts_help: ["أنشئ حساب التمريض وحساب المريض أو فرد الأسرة المصرّح له.", "Create the nurse and authorized patient/family accounts."], setup_access: ["3 · إسناد وموافقة", "3 · Assignment and consent"], setup_access_help: ["اختر المريض ثم الحساب والصلاحيات، ووثّق موافقة الأسرة.", "Select patient, account and permissions, documenting family consent."], assign_accounts: ["إسناد الحسابات", "Assign accounts"], assigned_patients: ["الحالات المسندة", "Assigned patients"], recent_reports: ["التقارير اليومية وتسليم الوردية", "Daily and handover reports"], pending_approval: ["تقارير تنتظر الاعتماد", "Reports awaiting approval"], upcoming_shifts: ["ورديات التمريض القادمة", "Upcoming nursing shifts"], view_record: ["فتح الملف", "Open record"], review_report: ["مراجعة التقرير", "Review report"], patient_context: ["اختر مريضًا لإسناد الحساب", "Choose the patient to assign this account"], permission_required: ["اختر صلاحية واحدة على الأقل.", "Choose at least one permission."], account_details: ["بيانات الحساب ورقم الهاتف", "Account details and phone"], sms_settings: ["إعداد SMS", "SMS setup"], sms_setup_help: ["الإرسال الحقيقي يحتاج حساب بوابة SMS ورصيدًا ورقم مُرسِل مفعّلًا. لا تحتاج تثبيت برنامج: التكامل يعمل من الخادم. احفظ بيانات Twilio هنا بشكل خاص أو استخدم بوابة webhook المهيأة على الخادم.", "Real SMS requires a gateway account, credit and an enabled sender. No extra app is needed: the server integration is ready. Save Twilio credentials privately here or use a server-configured approved webhook gateway."], provider: ["مزود SMS", "SMS provider"], account_sid: ["Twilio Account SID — اتركه فارغًا للاحتفاظ بالحالي", "Twilio Account SID — blank keeps current"], auth_token: ["Twilio Auth Token — اتركه فارغًا للاحتفاظ بالحالي", "Twilio Auth Token — blank keeps current"], from_number: ["رقم Twilio المُرسِل بصيغة + دولية", "Twilio SMS sender in international + format"], admin_phone: ["رقم هاتف الإدارة لاستقبال التنبيهات", "Your administration notification phone"], visit_reminder_minutes: ["تذكير الزيارة قبلها بالدقائق — اختياري", "Visit reminder lead time in minutes — optional"], configure: ["تهيئة الإرسال", "Configure messaging"], send_test: ["إرسال SMS اختباري", "Send test SMS"], confirm_send: ["أوافق على إرسال رسالة حقيقية واحدة لهذا الرقم وعلى رسوم المزود", "I approve one real SMS to this number and any provider charges"], sms_test_notice: ["قبول المزود للرسالة ليس تأكيد وصولها. افحص الهاتف؛ لا تُعاد محاولة الرسالة غير المؤكدة تلقائيًا.", "Provider acceptance is not delivery confirmation. Check the phone; uncertain sends are not automatically retried."], owner_settings: ["مالك الحساب فقط يمكنه تغيير بيانات مزود SMS.", "Only the owner can change SMS provider credentials."], rejected: ["رفض المزود الرسالة — تحقق من الحساب والرقم والرصيد", "Provider rejected the message — check account, number and balance"], sms_disabled: ["إيقاف الإرسال الخارجي", "Disable external messaging"], sms_ready: ["SMS مهيأ — أرسل اختبارًا للتحقق", "SMS configured — send a test to verify"], sms_missing: ["SMS لم يُهيّأ بعد", "SMS is not configured yet"], account_created_notice: ["أنشئ الحساب ثم أسنده إلى مريض؛ إنشاء الحساب وحده لا يتيح مشاهدة ملفات المرضى.", "Create the account, then assign it to a patient. Account creation alone does not grant patient access."], select_patient: ["اختيار المريض", "Select patient"], medication_notice: ["اضغط Done بعد إعطاء الجرعة الموصوفة. عدم التسجيل يظل معلقًا؛ عدم الإعطاء أو التأخير يحتاج سببًا. أي تصحيح يحتفظ بالأصل.", "Press Done after administering the prescribed dose. Unrecorded doses stay pending; not-given/delayed doses require a reason. Corrections preserve the original."], medical_summary: ["ملخص الحالة", "Patient summary"]
  });
  const t = name => words[name]?.[language === "ar" ? 0 : 1] || String(name).replace(/_/g, " ");
  const node = (tag, text, className) => { const el = document.createElement(tag); if (text !== undefined) el.textContent = String(text); if (className) el.className = className; return el; };
  const action = (label, fn) => { const b = node("button", t(label)); b.type = "button"; b.onclick = async () => { b.disabled = true; try { await fn(); } catch (e) { error(e); } finally { b.disabled = false; } }; return b; };
  const error = e => { const area = actor ? $("message") : $("login-message"); area.textContent = e.message || String(e); area.classList.add("error"); };
  const icons = {
    overview: "M3 10 12 3l9 7v11H3z M9 21v-8h6v8", patients: "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2 M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M20 21v-2a4 4 0 0 0-3-4 M16 3a4 4 0 0 1 0 8", treatments: "M9 15 15 9 M7 17a5 5 0 0 1-7-7l10-10a5 5 0 0 1 7 7L7 17", vitals: "M2 12h5l3-8 4 16 3-8h5", fluids: "M12 3S5 11 5 15a7 7 0 0 0 14 0c0-4-7-12-7-12z", reports: "M7 3h10v3H7z M7 5H4v16h16V5h-3 M8 11h8 M8 15h8", roster: "M4 5h16v16H4z M8 3v4 M16 3v4 M4 10h16 M8 14h2 M14 14h2", appointments: "M8 3v6a4 4 0 0 0 8 0V3 M5 3h5 M14 3h5 M12 13v4a4 4 0 0 0 8 0v-2 M20 11a2 2 0 1 0 0 4 2 2 0 0 0 0-4", documents: "M5 3h9l5 5v13H5z M14 3v6h5 M9 14h6 M9 18h6", profile: "M5 3h14v18H5z M12 7a3 3 0 1 0 0 6 3 3 0 0 0 0-6 M8 18v-1a4 4 0 0 1 8 0v1", audit: "M12 3a9 9 0 1 0 9 9 M12 7v5l3 2 M17 3h4v4", accounts: "M12 3a4 4 0 1 0 0 8 4 4 0 0 0 0-8 M4 21v-3a8 8 0 0 1 16 0v3"
  };
  function icon(name) { const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), line = document.createElementNS(svg.namespaceURI, "path"); svg.setAttribute("viewBox", "0 0 24 24"); svg.setAttribute("fill", "none"); svg.setAttribute("stroke", "currentColor"); svg.setAttribute("stroke-width", "1.6"); svg.setAttribute("stroke-linecap", "round"); svg.setAttribute("stroke-linejoin", "round"); svg.setAttribute("aria-hidden", "true"); svg.classList.add("nav-icon"); line.setAttribute("d", icons[name] || icons.appointments); svg.append(line); return svg; }
  function page(title, description, current = "home") { $("workspace-title").textContent = t(title); $("workspace-subtitle").textContent = t(description); $("patient-banner").hidden = true; const pfn = $("patient-file-nav"); if (pfn) pfn.hidden = true; $("patient-navigation").hidden = true; ["home", "accounts", "sms-settings"].forEach(id => { $(id).classList.toggle("active", id === current); }); }
  function badge(status, label = status) { return node("span", t(label), "status " + status); }
  function section(title, description, ...actions) { const card = node("section", undefined, "card"), heading = node("div", undefined, "section-heading"), text = node("div"); text.append(node("h2", t(title))); if (description) text.append(node("p", t(description))); heading.append(text); if (actions.length) { const controls = node("div", undefined, "header-actions"); controls.append(...actions); heading.append(controls); } card.append(heading); return card; }
  function segmented(container, names, selected, choose) { const tabs = node("nav", undefined, "segmented"); names.forEach(name => { const button = action(name, () => choose(name)); button.classList.toggle("active", name === selected); button.setAttribute("aria-pressed", String(name === selected)); tabs.append(button); }); container.append(tabs); }
  function defaultCairoDayStart() {
    const day = inputTime(new Date().toISOString()).slice(0, 10);
    return day + "T00:00";
  }
  function isOutOfRange(metricName, value, plan) {
    if (value === null || value === undefined || !plan?.thresholds) return false;
    const b = plan.thresholds[metricName];
    if (!b) return false;
    return (b.minimum != null && value < b.minimum) || (b.maximum != null && value > b.maximum);
  }
  function isBloodPressureAlert(data, plan) {
    return isOutOfRange("systolic", data?.systolic, plan) || isOutOfRange("diastolic", data?.diastolic, plan);
  }
  function renderOnboardingSteps(container) {
    const steps = node("div", undefined, "onboarding-steps");
    [["setup_patient", "setup_patient_help"], ["setup_accounts", "setup_accounts_help"], ["setup_access", "setup_access_help"]].forEach(([title, help]) => {
      const box = node("div", undefined, "onboarding-step");
      box.append(node("strong", t(title)), node("p", t(help)));
      steps.append(box);
    });
    container.append(steps);
  }
  function openTabButton(labelKey, fn, primary = false) {
    const b = action(labelKey, fn);
    if (primary) b.classList.add("primary");
    return b;
  }
  function shortTime(value) { return value ? new Intl.DateTimeFormat(language === "ar" ? "ar-EG" : "en-GB", {timeZone:"Africa/Cairo", hour:"2-digit", minute:"2-digit"}).format(new Date(value)) : "—"; }
  const isAdmin = () => actor?.role === "admin";
  const isFamily = () => ["family", "patient"].includes(actor?.role);
  const writer = () => ["admin", "nurse", "therapist"].includes(actor?.role);
  const path = suffix => `/patients/${patientId}/${suffix}`;
  const localTime = value => value ? new Intl.DateTimeFormat(language === "ar" ? "ar-EG" : "en-GB", { timeZone: "Africa/Cairo", dateStyle: "short", timeStyle: "short" }).format(new Date(value)) : "—";
  const inputTime = value => window.HayahTime.input(value || new Date().toISOString());
  const fromTime = value => { const result = window.HayahTime.fromInput(value); if (!result) throw Error(language === "ar" ? "وقت غير صالح بتوقيت القاهرة؛ اختر وقتًا آخر." : "Invalid Cairo local time; choose another time."); return result; };
  async function api(url, options = {}) {
    const headers = new Headers({ Accept: "application/json" });
    if (token) headers.set("Authorization", `Bearer ${token}`);
    let body;
    if (options.form) { headers.set("Content-Type", "application/x-www-form-urlencoded"); body = new URLSearchParams(options.form); }
    else if (options.multipart) body = options.multipart;
    else if (options.body !== undefined) { headers.set("Content-Type", "application/json"); body = JSON.stringify(options.body); }
    let response;
    try { response = await fetch((options.adminAuth ? base.replace(/\/care$/, "") : base) + url, { method: options.method || "GET", headers, body }); } catch { throw Error(t("network")); }
    if (options.blob && response.ok) return response.blob();
    const result = response.status === 204 ? null : await response.json().catch(() => null);
    if (!response.ok) {
      if (response.status === 401) signOut();
      let detail = result?.message || `HTTP ${response.status}`;
      if (result?.fields) detail += "\n" + Object.entries(result.fields).map(([k, v]) => `${t(k)}: ${v}`).join("\n");
      throw Error(detail);
    }
    return result;
  }
  function translate() {
    document.documentElement.lang = language; document.documentElement.dir = language === "ar" ? "rtl" : "ltr"; $("language").textContent = language === "ar" ? "🌐 English" : "🌐 العربية";
    document.querySelectorAll("[data-label]").forEach(el => { el.textContent = t(el.dataset.label); });
    $("search").placeholder = language === "ar" ? "البحث باسم المريض" : "Search patients";
    $("login-title").textContent = loginMode === "staff"
      ? (language === "ar" ? "بوابة الإدارة والتمريض" : "Staff Portal (Admin & Nurse)")
      : (language === "ar" ? "بوابة المريض والأسرة" : "Patient & Family Portal");
    const ldesc = $("login-description");
    if (ldesc) ldesc.textContent = loginMode === "staff"
      ? (language === "ar" ? "بوابة خاصة بفريق أمان كير: أدخل بيانات الإدارة أو التمريض ليتم تحويلك تلقائيًا لواجهتك." : "Private Aman Care staff portal: enter Admin or Nurse credentials to open your workspace automatically.")
      : (language === "ar" ? "لمتابعة جدول التمريض والعلاجات والتقارير المعتمدة. طلب الخدمات من الموقع متاح بدون حساب." : "Follow schedules, treatments and approved reports. Ordering services on the website does not require an account.");
    const modeTabs = $("login-mode-tabs");
    if (modeTabs) modeTabs.hidden = true; // Keep staff login separate from patient/family portal
    const toggleReg = $("toggle-register");
    if (toggleReg) toggleReg.hidden = isStaffView;
    const regForm = $("register-form");
    if (isStaffView && regForm) regForm.hidden = true;
    document.querySelectorAll("[data-login-mode]").forEach(link => { link.classList.toggle("active", link.dataset.loginMode === loginMode); if (link.dataset.loginMode === loginMode) link.setAttribute("aria-current", "page"); });
    [["home", "overview"], ["add-patient", "patients"], ["accounts", "accounts"]].forEach(([id, name]) => $(id).prepend(icon(name)));
  }
  const roleTitle = () => isAdmin() ? "admin_dashboard" : isFamily() ? "family_dashboard" : actor?.role === "doctor" ? "doctor_dashboard" : actor?.role === "therapist" ? "therapist_dashboard" : "nurse_dashboard";
  const permissionFor = tab => ["vitals", "fluids"].includes(tab) ? "monitoring" : tab;
  function signOut() {
    if (isAdmin()) sessionStorage.removeItem("hayah_admin_token");
    document.body.classList.remove("family-mode", "nurse-mode", "admin-mode");
    const fnav = $("family-nav"); if (fnav) { fnav.hidden = true; fnav.replaceChildren(); }
    const topWrap = $("top-patient-nav-wrap"), topNav = $("top-patient-nav");
    if (topWrap) topWrap.hidden = true;
    if (topNav) topNav.replaceChildren();
    token = null; actor = null; patientId = null; permissions = []; patients = []; accountRows = []; view = "dashboard";
    sessionStorage.removeItem(key); $("workspace").hidden = true; $("login").hidden = false; $("logout").hidden = true;
    const hp = $("header-user-pill"), hn = $("header-user-name"); if (hp) hp.hidden = true; if (hn) hn.textContent = "";
    $("admin-session").hidden = !sessionStorage.getItem("hayah_admin_token"); $("content").replaceChildren(); $("patient-list").replaceChildren(); $("notification-list").replaceChildren(); $("actor-name").textContent = ""; $("notifications").hidden = true; const pfn = $("patient-file-nav"); if (pfn) pfn.hidden = true; $("patient-navigation").replaceChildren(); $("patient-banner").replaceChildren(); $("login-message").textContent = ""; $("search").value = ""; periodStarts.clear(); doseStarts.clear();
    if ($("editor").open) $("editor").close();
  }
  async function start() {
    actor = await api("/me"); $("login").hidden = true; $("workspace").hidden = false; $("logout").hidden = false; $("login-message").textContent = ""; $("message").textContent = "";
    document.body.classList.toggle("family-mode", isFamily());
    document.body.classList.toggle("nurse-mode", actor.role === "nurse" || actor.role === "therapist" || actor.role === "doctor");
    document.body.classList.toggle("admin-mode", isAdmin());
    ["add-patient", "accounts", "sms-settings", "legacy-admin"].forEach(id => { $(id).hidden = !isAdmin(); });
    $("password-change").hidden = isAdmin(); $("role").textContent = t(roleTitle()); $("actor-name").textContent = actor.name; $("actor-avatar").textContent = actor.name.slice(0, 1); const hp = $("header-user-pill"), hn = $("header-user-name"); if (hp && hn) { hn.textContent = actor.name; hp.hidden = false; } $("workspace-date").textContent = new Intl.DateTimeFormat(language === "ar" ? "ar-EG" : "en-GB", {timeZone:"Africa/Cairo",dateStyle:"medium"}).format(new Date());
    await loadPatients(); if (!isAdmin() && patients.length === 1) await selectPatient(patients[0].id); else await renderDashboard(); await notifications(); const requested = new URLSearchParams(location.search).get("service"); if (patientId && permissions.includes("appointments") && (isAdmin() || isFamily()) && kinds.includes(requested)) { await openTab("appointments"); appointmentForm(requested); }
  }
  async function loadPatients() {
    patients = await api("/patients?search=" + encodeURIComponent($("search").value)); $("patient-count").textContent = patients.length;
    const list = $("patient-list"); list.replaceChildren();
    patients.forEach(p => { const b = action(p.full_name, () => selectPatient(p.id)); b.className = "patient-button" + (p.id === patientId ? " active" : ""); b.setAttribute("aria-pressed", String(p.id === patientId)); b.append(node("small", `${t("age")}: ${p.age} · #${p.id}`)); list.append(b); });
    if (!patients.length) list.append(node("p", t($("search").value ? "no_search_matches" : isAdmin() ? "no_patients_admin" : "no_assigned_patients"), "empty"));
  }
  async function selectPatient(id, tab) {
    patientId = Number(id); permissions = await api(path("permissions"));
    activeTab = tab && (tab === "overview" || permissions.includes(permissionFor(tab)) || (isAdmin() && tab === "audit")) ? tab : "overview";
    view = "patient"; await loadPatients(); await render();
  }
  async function refreshView() {
    if (view === "patient" && patientId) { try { permissions = await api(path("permissions")); } catch (e) { if (!actor) throw e; patientId = null; permissions = []; await loadPatients(); await renderDashboard(); throw e; } if (activeTab !== "overview" && activeTab !== "audit" && !permissions.includes(permissionFor(activeTab))) activeTab = "overview"; await render(); }
    else if (view === "accounts") await manageAccounts();
    else if (view === "sms") await messagingSettings();
    else await renderDashboard();
    await notifications();
  }
  function table(headers) {
    const wrap = node("div", undefined, "table-wrap"), el = node("table"), head = node("thead"), row = node("tr"), body = node("tbody");
    headers.forEach(label => { const cell = node("th", t(label)); cell.scope = "col"; row.append(cell); }); head.append(row); el.append(head, body); wrap.append(el); return {wrap, el, body};
  }
  function cells(body, values) { const row = node("tr"); values.forEach(value => { const cell = node("td"); cell.append(value instanceof Node ? value : document.createTextNode(String(value ?? "—"))); row.append(cell); }); body.append(row); return row; }
  function metric(container, label, value) { const box = node("div", t(label), "metric"); box.append(node("strong", value)); container.append(box); }
  function emptyState(container, title, description, ...actions) { const box = node("div", undefined, "empty-state"); box.append(node("h3", t(title)), node("p", t(description))); if (actions.length) buttons(box, ...actions); container.append(box); }
  async function renderDashboard() {
    view = "dashboard";
    const tw = $("top-patient-nav-wrap"); if (tw) tw.hidden = true;
    page(roleTitle(), isAdmin() ? "admin_home_description" : "clinical_home_description"); $("workspace-breadcrumb").textContent = t("care_workspace"); const content = $("content"); content.replaceChildren(node("p", t("loading")));
    const [data, overview] = await Promise.all([api("/dashboard"), isAdmin() ? api("/overview") : Promise.resolve(null)]), fragment = document.createDocumentFragment();
    const metrics = node("div", undefined, "metrics"); metric(metrics, isAdmin() ? "patients" : "assigned_patients", overview?.patients ?? data.patients.length); metric(metrics, isAdmin() ? "pending_approval" : "recent_reports", overview?.reports_waiting_approval ?? data.reports.length); metric(metrics, "upcoming_shifts", data.shifts.length); metric(metrics, isAdmin() ? "active_accounts" : "appointments", overview?.active_accounts ?? data.appointments.length); fragment.append(metrics);
    const card = section("care_activity", "home_table_description");
    const names = new Map(data.patients.map(p => [p.id, p.full_name]));
    segmented(card, ["patients", "reports", "roster", "appointments"], dashboardTab, async name => { dashboardTab = name; await renderDashboard(); });
    if (dashboardTab === "patients") {
      const filter = node("form", undefined, "toolbar"), label = node("label", t("search"), "search-field"), search = node("input"); search.type = "search"; search.maxLength = 100; search.value = $("search").value; search.placeholder = language === "ar" ? "ابحث باسم المريض" : "Search patient names"; label.append(search); const submit = node("button", t("search")); submit.type = "submit"; filter.append(label, submit); if (isAdmin()) { const add = action("add_patient", () => $("add-patient").click()); add.classList.add("primary"); filter.append(add); } filter.onsubmit = async event => { event.preventDefault(); $("search").value = search.value; try { await loadPatients(); await renderDashboard(); } catch (e) { error(e); } }; card.append(filter);
      const rows = data.patients.filter(p => !search.value || p.full_name.toLocaleLowerCase().includes(search.value.toLocaleLowerCase())), list = table(["full_name", "age", ...(isAdmin() ? ["diagnosis", "current_condition"] : []), "medical_file"]);
      rows.forEach(p => { const name = node("div"); name.append(node("strong", p.full_name), node("small", `${t("patient_record")} #${p.id}`)); const diagnosis = node("div"); diagnosis.append(node("span", p.diagnosis || t("not_recorded"))); if (p.diagnosis_approved_by) diagnosis.append(node("small", p.diagnosis_approved_by)); const openBtn = action("medical_file", () => selectPatient(p.id)); openBtn.classList.add("primary"); cells(list.body, [name, p.age, ...(isAdmin() ? [diagnosis, p.current_condition || "—"] : []), openBtn]); });
      if (rows.length) card.append(list.wrap);
      else if (isAdmin() && !search.value) {
        const box = node("div", undefined, "empty-state");
        box.append(node("h3", t("no_patients_admin")), node("p", t("admin_home_description")));
        renderOnboardingSteps(box);
        buttons(box, openTabButton("add_patient", () => $("add-patient").click(), true), openTabButton("accounts", () => manageAccounts()));
        card.append(box);
      } else emptyState(card, search.value ? "no_search_matches" : isAdmin() ? "no_patients_admin" : "no_assigned_patients", isAdmin() ? "setup_patient_help" : "assignment_help", ...(isAdmin() ? [openTabButton("add_patient", () => $("add-patient").click(), true)] : []));
    } else if (dashboardTab === "reports") {
      const list = table(["patients", "report_type", "observed_at", "author_name", "status", "review_report"]);
      data.reports.forEach(r => cells(list.body, [names.get(r.patient_id) || `#${r.patient_id}`, t(r.kind), localTime(r.observed_at), r.author_name, badge(r.family_visible ? "approved" : "pending", r.family_visible ? "family_visible" : "awaiting_review"), action("review_report", async () => { reportKind = r.kind; await selectPatient(r.patient_id, "reports"); })])); if (data.reports.length) card.append(list.wrap); else emptyState(card, "no_reports", "reports_empty_help");
    } else if (dashboardTab === "roster") {
      const list = table(["patients", "nurse_name", "starts_at", "ends_at", "view_record"]); data.shifts.forEach(r => cells(list.body, [names.get(r.patient_id) || `#${r.patient_id}`, r.nurse_name, localTime(r.starts_at), localTime(r.ends_at), action("roster", () => selectPatient(r.patient_id, "roster"))])); if (data.shifts.length) card.append(list.wrap); else emptyState(card, "no_shifts", "roster_empty_help");
    } else {
      const list = table(["patients", "kind", "status", "scheduled_at", "view_record"]); data.appointments.forEach(r => cells(list.body, [names.get(r.patient_id) || `#${r.patient_id}`, t(appointmentKind(r)), badge(r.status), localTime(r.scheduled_at), action("appointments", () => selectPatient(r.patient_id, "appointments"))])); if (data.appointments.length) card.append(list.wrap); else emptyState(card, "no_visits", "visits_empty_help");
    }
    fragment.append(card); content.replaceChildren(fragment);
  }
  function field(name, type = "text", required = false, options = null) { return { name, type, required, options }; }
  function openForm(title, fields, values, save) {
    $("editor-title").textContent = t(title); $("editor-context").textContent = patients.find(p => p.id === patientId)?.full_name || t(roleTitle()); $("editor-error").textContent = ""; const area = $("editor-fields"); area.replaceChildren();
    const primaryFields = { daily: ["observed_at", "general_condition", "interventions", "medications", "fluid_intake_output", "recommendations"], handover: ["observed_at", "beginning_condition", "ending_condition", "outgoing_nurse", "incoming_nurse", "pending_tasks", "incoming_instructions"], vital: ["observed_at", "systolic", "diastolic", "heart_rate", "respiratory_rate", "temperature", "spo2", "glucose", "pain"] }[title];
    const optional = node("details", undefined, "form-section"), extra = node("div", undefined, "form-grid"); optional.append(node("summary", t("additional_details")), extra);
    fields.forEach(f => {
      const label = node("label"); label.append(node("span", t(f.name))); let control;
      if (f.type === "select") { control = node("select"); if (f.required) { const placeholder = node("option", language === "ar" ? "اختر…" : "Choose…"); placeholder.value = ""; placeholder.disabled = true; placeholder.selected = true; control.append(placeholder); } (f.options || []).forEach(o => { const opt = node("option", typeof o === "object" ? o.label : t(o)); opt.value = typeof o === "object" ? o.value : o; control.append(opt); }); }
      else if (f.type === "textarea") { control = node("textarea"); label.className = "wide-field"; control.maxLength = 5000; }
      else { control = node("input"); control.type = f.type === "boolean" ? "checkbox" : f.type; if (f.type === "number") { control.step = "any"; if (!f.name.startsWith("temperature")) control.min = "0"; if (f.name === "pain") control.max = "10"; if (f.name === "spo2") control.max = "100"; } if (["password", "text", "email"].includes(f.type)) control.maxLength = f.type === "password" ? 128 : 500; if (f.type === "password") { control.minLength = f.name === "current_password" ? 1 : 12; control.autocomplete = f.name === "current_password" ? "current-password" : "new-password"; } }
      control.name = f.name; control.required = f.required; if (["treatment_id", "scheduled_at"].includes(f.name) && values?.treatment_snapshot) control.readOnly = true; const value = values?.[f.name];
      if (f.type === "boolean") control.checked = !!value; else if (value !== undefined && value !== null) control.value = f.type === "datetime-local" ? inputTime(value) : String(value);
      if (["age", "nurse_id", "treatment_id", "appointment_id", "total_sessions", "completed_sessions", "interval_minutes", "visit_reminder_minutes"].includes(f.name)) control.step = "1"; if (f.name === "age") control.max = "130"; if (f.name === "quantity_ml") control.max = "100000"; if (f.name === "pain") control.step = "1";
      if (f.name === "scheduled_times") control.placeholder = "HH:MM, HH:MM"; if (["reason", "correction_reason", "outgoing_nurse", "incoming_nurse", "wound_location", "wound_size"].includes(f.name) && f.type === "textarea") control.maxLength = 500;
      if (f.type === "boolean") { label.className = "checkbox-field"; label.prepend(control); } else label.append(control);
      if (primaryFields && !primaryFields.includes(f.name) && !f.required) extra.append(label); else area.append(label);
    });
    if (extra.childNodes.length) { if (values && fields.some(f => !primaryFields?.includes(f.name) && values[f.name])) optional.open = true; area.append(optional); }
    if (title === "fluid") {
      const direction = $("editor-form").elements.namedItem("direction"), type = $("editor-form").elements.namedItem("type");
      const filterTypes = () => { const previous = type.value; type.replaceChildren(); const placeholder = node("option", t("select_type")); placeholder.value = ""; placeholder.disabled = true; type.append(placeholder); entryFields.fluid[1].options.filter(name => direction.value === "intake" ? ["iv", "oral", "enteral", "other_intake"].includes(name) : direction.value === "output" ? !["iv", "oral", "enteral", "other_intake"].includes(name) : false).forEach(name => { const option = node("option", t(name)); option.value = name; type.append(option); }); type.value = [...type.options].some(option => option.value === previous) ? previous : ""; }; direction.onchange = filterTypes; filterTypes();
    }
    $("editor-form").querySelector('[type="submit"]').textContent = t(["daily", "handover"].includes(title) ? "submit_report" : "save");
    $("editor-form").onsubmit = async e => { e.preventDefault(); const submit = e.submitter || e.target.querySelector('[type="submit"]'); submit.disabled = true; try {
      const data = {}; fields.forEach(f => { const control = e.target.elements.namedItem(f.name); if (f.type === "boolean") data[f.name] = control.checked; else if (f.type === "number") data[f.name] = control.value === "" ? null : Number(control.value); else if (f.type === "datetime-local") data[f.name] = control.value ? fromTime(control.value) : null; else data[f.name] = control.value; });
      const result = await save(data); $("editor").close(); $("message").classList.remove("error"); $("message").textContent = typeof result === "string" ? result : t(["daily", "handover"].includes(title) ? "report_submitted_notice" : "saved"); if (actor) await refreshView();
    } catch (e) { $("editor-error").textContent = e.message; } finally { submit.disabled = false; } };
    $("editor").showModal();
  }
  function record(data, keys) { const box = node("article", undefined, "record"), dl = node("dl"); (keys || Object.keys(data)).forEach(k => { if (["id", "patient_id", "author", "supersedes_id", "token_version"].includes(k) || data[k] === undefined || data[k] === null) return; const group = node("div"); group.append(node("dt", t(k))); const value = data[k]; const shown = /(_at|starts_at|ends_at)$/.test(k) && typeof value === "string" && value.includes("T") ? localTime(value) : typeof value === "object" ? JSON.stringify(value, null, 2) : typeof value === "boolean" ? (value ? (language === "ar" ? "نعم" : "Yes") : (language === "ar" ? "لا" : "No")) : ["kind", "role", "status", "direction", "type", "stability"].includes(k) && words[value] ? t(value) : value; group.append(node("dd", shown)); dl.append(group); }); box.append(dl); return box; }
  function buttons(box, ...items) { const row = node("div", undefined, "record-actions"); row.append(...items); box.append(row); }
  function listEmpty(container, rows) { if (!rows.length) container.append(node("p", t("empty"), "empty")); }
  async function openTab(name) { activeTab = name; await render(); }
  async function render() {
    view = "patient";
    const fnav = $("family-nav");
    const topWrap = $("top-patient-nav-wrap"), topNav = $("top-patient-nav"), topBar = $("top-patient-progress-bar");
    if (isFamily()) {
      if (topWrap) topWrap.hidden = true;
      if (topNav) topNav.replaceChildren();
      const fTitles = { overview: "family_tab_home", roster: "family_tab_roster", treatments: "family_tab_meds", vitals: "family_tab_summary", reports: "family_tab_reports", appointments: "family_tab_visits", documents: "family_tab_docs" };
      page(fTitles[activeTab] || "family_dashboard", "family_login_help", null);
      $("workspace-breadcrumb").textContent = t("family_dashboard");
      const content = $("content"); content.replaceChildren(node("p", t("loading")));
      const p = patients.find(item => item.id === patientId);
      const banner = node("div", undefined, "patient-banner"), identity = node("div", undefined, "patient-identity"), name = node("div");
      name.append(node("h2", `${t("family_welcome")} ${p?.full_name || ""}`), node("p", `${t("age")}: ${p?.age ?? "—"} · ${t("family_subtitle")}`));
      identity.append(node("span", p?.full_name.slice(0, 1) || "♥", "avatar"), name);
      const bActions = node("div", undefined, "header-actions");
      if (patients.length > 1) bActions.append(action("back_to_patients", () => renderDashboard()));
      bActions.append(action("change_password", () => $("password-change").click()));
      banner.append(identity, bActions);
      $("patient-banner").replaceChildren(banner); $("patient-banner").hidden = false;
      $("patient-file-nav").hidden = true; $("patient-navigation").hidden = true;
      const fNames = ["overview", "roster", "treatments", "vitals", "reports", "appointments", "documents"].filter(n => n === "overview" || permissions.includes(permissionFor(n)));
      fnav.replaceChildren();
      fNames.forEach(n => {
        const btn = action(fTitles[n] || n, () => openTab(n));
        btn.classList.toggle("active", activeTab === n);
        btn.setAttribute("aria-current", activeTab === n ? "page" : "false");
        fnav.append(btn);
      });
      fnav.hidden = false;
      const body = node("div"), renderers = { overview: familyHome, roster, treatments, vitals: b => familyMonitoring(b), reports, appointments, documents };
      content.replaceChildren(body);
      try { if (renderers[activeTab]) await renderers[activeTab](body); } catch (e) { body.append(node("p", e.message, "warning")); }
      return;
    }
    if (fnav) { fnav.hidden = true; fnav.replaceChildren(); }
    const titles = {overview:"patient_overview", treatments:"medication_screen", vitals:"vitals", fluids:"fluids", reports:"reports", roster:"roster", appointments:"appointments", documents:"documents", profile:"profile", audit:"audit"};
    page(titles[activeTab] || activeTab, `${activeTab}_description`, null); $("workspace-breadcrumb").textContent = t("medical_file"); const content = $("content"); content.replaceChildren(node("p", t("loading")));
    const p = patients.find(p => p.id === patientId), banner = node("div", undefined, "patient-banner"), identity = node("div", undefined, "patient-identity"), name = node("div"); name.append(node("h2", p?.full_name || `#${patientId}`), node("p", `${t("age")}: ${p?.age ?? "—"} · ${t("patient_record")} #${patientId}`)); identity.append(node("span", p?.full_name.slice(0, 1) || "—", "avatar"), name); const bannerActions = node("div", undefined, "header-actions"); bannerActions.append(action("back_to_patients", () => renderDashboard())); if (isAdmin()) bannerActions.append(action("assign_accounts", () => manageAccounts(true))); banner.append(identity, bannerActions); $("patient-banner").replaceChildren(banner); $("patient-banner").hidden = false;
    const navigation = $("patient-navigation"); navigation.replaceChildren();
    const names = ["overview", "vitals", "treatments", "fluids", "reports", "roster", "appointments", "documents", "profile", ...(isAdmin() ? ["audit"] : [])].filter(name => name === "overview" || name === "audit" || permissions.includes(permissionFor(name)));
    names.forEach((name, idx) => { const button = action(titles[name] || name, () => openTab(name)); const step = node("span", String(idx + 1), "nav-step-num"); button.prepend(step); button.classList.toggle("active", activeTab === name); button.setAttribute("aria-current", activeTab === name ? "page" : "false"); navigation.append(button); });
    const pfn = $("patient-file-nav"); if (pfn) pfn.hidden = true; navigation.hidden = true;
    if (topWrap && topNav) {
      topNav.replaceChildren();
      names.forEach((name, idx) => {
        const button = action(titles[name] || name, () => openTab(name));
        const step = node("span", String(idx + 1), "nav-step-num");
        button.prepend(step);
        button.classList.toggle("active", activeTab === name);
        button.setAttribute("aria-current", activeTab === name ? "page" : "false");
        topNav.append(button);
      });
      const activeIdx = Math.max(0, names.indexOf(activeTab));
      const pct = names.length ? Math.round(((activeIdx + 1) / names.length) * 100) : 100;
      if (topBar) topBar.style.width = `${pct}%`;
      topWrap.hidden = false;
    }
    const body = node("div"), renderers = {overview:patientOverview, profile, treatments, vitals: body => monitoring(body, "vitals"), fluids: body => monitoring(body, "fluids"), reports, roster, appointments, documents, audit}; content.replaceChildren(body);
    try { if (renderers[activeTab]) await renderers[activeTab](body); } catch (e) { body.append(node("p", e.message, "warning")); }
  }
  async function familyHome(body) {
    const permitted = name => permissions.includes(name);
    const [shifts, medRows, medLogs, daily, handover, summary] = await Promise.all([
      permitted("roster") ? api(path("shifts")) : [],
      permitted("treatments") ? api(path("treatments")) : [],
      permitted("treatments") ? api(path("entries?kind=medication")).catch(() => []) : [],
      permitted("reports") ? api(path("entries?kind=daily")) : [],
      permitted("reports") ? api(path("entries?kind=handover")) : [],
      permitted("monitoring") ? api(path("summary?start=" + encodeURIComponent(fromTime(defaultCairoDayStart())))).catch(() => null) : null
    ]);
    const heroGrid = node("div", undefined, "family-hero-grid");
    if (permitted("roster")) {
      const card = node("section", undefined, "family-roster-card");
      card.append(node("h2", t("family_roster_title")), node("p", t("family_roster_help"), "muted"));
      const upcoming = shifts.filter(s => !s.cancelled && new Date(s.ends_at) > new Date()).sort((a, b) => new Date(a.starts_at) - new Date(b.starts_at)).slice(0, 3);
      if (upcoming.length) {
        const todayStr = inputTime(new Date().toISOString()).slice(0, 10);
        const tomorrowDate = new Date(); tomorrowDate.setDate(tomorrowDate.getDate() + 1);
        const tomorrowStr = inputTime(tomorrowDate.toISOString()).slice(0, 10);
        upcoming.forEach(s => {
          const row = node("div", undefined, "family-roster-row"), left = node("div");
          const sDay = inputTime(s.starts_at).slice(0, 10);
          const dayLabel = sDay === todayStr ? (language === "ar" ? "اليوم" : "Today") : sDay === tomorrowStr ? (language === "ar" ? "غدًا" : "Tomorrow") : sDay;
          left.append(node("strong", s.nurse_name), node("small", `${localTime(s.starts_at)} — ${localTime(s.ends_at)}`));
          row.append(left, node("span", dayLabel, "family-day-tag"));
          card.append(row);
        });
      } else card.append(node("p", t("no_shifts"), "empty"));
      buttons(card, action("family_tab_roster", () => openTab("roster")));
      heroGrid.append(card);
    }
    if (permitted("monitoring") && summary) {
      const card = node("section", undefined, "family-fluid-card");
      card.append(node("h2", t("family_fluid_title")), node("p", `${localTime(summary.start)} — ${localTime(summary.end)}`, "muted"));
      const m = node("div", undefined, "metrics");
      metric(m, "intake_ml", summary.intake_ml);
      metric(m, "output_ml", summary.output_ml);
      metric(m, "balance_ml", (summary.balance_ml > 0 ? "+" : "") + summary.balance_ml);
      card.append(m, node("p", t("recorded_only"), "muted"));
      buttons(card, action("family_tab_summary", () => openTab("vitals")));
      heroGrid.append(card);
    }
    body.append(heroGrid);
    if (permitted("monitoring") && summary) {
      const vCard = section("family_vitals_title", "daily_average");
      vitalCards(vCard, null, summary.averages, null);
      body.append(vCard);
    }
    const lowerGrid = node("div", undefined, "family-hero-grid");
    if (permitted("reports")) {
      const rCard = section("family_tab_reports", "approved_reports_only");
      const latest = [...daily, ...handover].sort((a, b) => new Date(b.observed_at) - new Date(a.observed_at)).slice(0, 2);
      if (latest.length) latest.forEach(row => { const box = node("div", undefined, "report-body"); box.append(node("strong", `${t(row.kind)} · ${localTime(row.observed_at)}`), node("p", row.data.general_condition || row.data.ending_condition)); rCard.append(box); });
      else rCard.append(node("p", t("no_reports"), "empty"));
      buttons(rCard, action("family_tab_reports", () => openTab("reports")));
      lowerGrid.append(rCard);
    }
    if (permitted("treatments")) {
      const mCard = section("family_tab_meds", "medication_overview_help");
      mCard.append(node("div", `${medRows.length} ${t("prescribed_orders")}`, "metric-value"));
      medRows.slice(0, 3).forEach(r => mCard.append(node("p", `${r.data.medication} · ${r.data.dose} (${r.data.scheduled_times.map(v => v.slice(0, 5)).join(" · ")})`)));
      if (!medRows.length) mCard.append(node("p", t("no_treatments"), "empty"));
      if (medLogs && medLogs.length) {
        const logWrap = node("div", undefined, "family-dose-log");
        logWrap.append(node("h3", language === "ar" ? "آخر الجرعات المسجلة" : "Latest recorded doses"));
        medLogs.slice().sort((a, b) => new Date(b.observed_at) - new Date(a.observed_at)).slice(0, 3).forEach(row => {
          const snap = row.data.treatment_snapshot || medRows.find(r => r.id === row.data.treatment_id)?.data || {};
          const item = node("div", undefined, "family-roster-row");
          const left = node("div");
          left.append(node("strong", snap.medication || t("medication")), node("small", `${localTime(row.observed_at)} · ${row.author_name || ""}`));
          item.append(left, badge(row.data.status));
          logWrap.append(item);
        });
        mCard.append(logWrap);
      } else {
        mCard.append(node("p", language === "ar" ? "لم تُعتمد جرعات مسجلة للعرض بعد — تظهر هنا فور اعتماد الإدارة." : "No approved dose records shared yet.", "muted"));
      }
      buttons(mCard, action("family_tab_meds", () => openTab("treatments")));
      lowerGrid.append(mCard);
    }
    body.append(lowerGrid);
    if (permitted("appointments")) {
      const cta = section("family_tab_visits", "services_overview_help", openTabButton("request_service", () => openTab("appointments"), true));
      cta.append(node("p", t("service_list_summary")));
      body.append(cta);
    }
  }
  async function familyMonitoring(container) {
    const card = section("family_tab_summary", "daily_average");
    const data = await api(path("summary?start=" + encodeURIComponent(fromTime(defaultCairoDayStart()))));
    card.append(node("p", `${localTime(data.start)} — ${localTime(data.end)}`, "muted"));
    vitalCards(card, null, data.averages, null);
    const fMetrics = node("div", undefined, "metrics");
    metric(fMetrics, "intake_ml", data.intake_ml);
    metric(fMetrics, "output_ml", data.output_ml);
    metric(fMetrics, "balance_ml", (data.balance_ml > 0 ? "+" : "") + data.balance_ml);
    metric(fMetrics, "previous_balance_ml", data.previous_balance_ml);
    card.append(node("h3", t("family_fluid_title")), fMetrics, node("p", t("recorded_only"), "notice"));
    fluidComparison(card, data);
    container.append(card);
  }
  function vitalCards(container, rows, averages, plan) {
    const strip = node("div", undefined, "vital-strip"), definitions = [["blood_pressure", "systolic", "mmHg"], ["heart_rate", "heart_rate", "bpm"], ["spo2", "spo2", "%"], ["temperature", "temperature", "°C"], ["respiratory_rate", "respiratory_rate", "/min"], ["glucose", "glucose", "mg/dL"]];
    const alerts = [];
    definitions.forEach(([label, metricName, unit]) => {
      const latest = rows?.find(row => metricName === "systolic" ? row.data.systolic != null || row.data.diastolic != null : row.data[metricName] != null);
      const data = averages || latest?.data || {};
      const hasValue = metricName === "systolic" ? (data.systolic != null || data.diastolic != null) : data[metricName] != null;
      const value = metricName === "systolic" ? `${data.systolic ?? "—"}/${data.diastolic ?? "—"}` : data[metricName] ?? "—";
      const isAlert = hasValue && (metricName === "systolic" ? isBloodPressureAlert(data, plan) : isOutOfRange(metricName, data[metricName], plan));
      if (isAlert) alerts.push(t(label));
      const card = node("div", undefined, "vital-card" + (isAlert ? " alert" : !hasValue ? " empty-reading" : ""));
      card.append(node("span", t(label)), node("strong", value), node("small", unit), node("small", averages ? t("daily_average") : latest ? localTime(latest.observed_at) : t("not_recorded")));
      if (isAlert) card.append(node("span", t("out_of_range"), "alert-tag"));
      strip.append(card);
    });
    if (alerts.length && !averages) container.append(node("div", `${t("out_of_range_banner")}: ${alerts.join(" · ")}`, "alert-banner"));
    container.append(strip);
  }
  async function patientOverview(body) {
    const permitted = name => permissions.includes(name);
    const [detail, treatments, daily, handover, shifts, vitals] = await Promise.all([permitted("profile") ? api(`/patients/${patientId}`) : null, permitted("treatments") ? api(path("treatments")) : [], permitted("reports") ? api(path("entries?kind=daily")) : [], permitted("reports") ? api(path("entries?kind=handover")) : [], permitted("roster") ? api(path("shifts")) : [], permitted("monitoring") && !isFamily() ? api(path("entries?kind=vital")) : []]);
    const plan = detail?.monitoring_plan || null;
    if (actor.role === "nurse" && permitted("roster")) {
      const now = Date.now();
      const myShift = shifts.find(s => !s.cancelled && s.nurse_id === actor.id && !s.departed_at && new Date(s.ends_at).getTime() > now);
      if (myShift) {
        const strip = node("div", undefined, "nurse-shift-strip"), info = node("div");
        info.append(node("strong", `${t(new Date(myShift.starts_at).getTime() <= now ? "ongoing_shift" : "next_shift")} · ${myShift.nurse_name}`), node("small", `${localTime(myShift.starts_at)} — ${localTime(myShift.ends_at)}`));
        const btn = openTabButton(myShift.arrived_at ? "departure" : "arrival", async () => { await api(path(`shifts/${myShift.id}/attendance`), { method: "POST", body: { event: myShift.arrived_at ? "departure" : "arrival" } }); await render(); }, true);
        strip.append(info, btn);
        body.append(strip);
      }
    }
    if (permitted("monitoring") && !isFamily()) { body.append(node("p", t("latest_recorded_vitals"), "eyebrow")); vitalCards(body, [...vitals].sort((a,b) => new Date(b.observed_at)-new Date(a.observed_at)), null, plan); }
    const grid = node("div", undefined, "overview-grid");
    if (permitted("treatments")) { const card = section("medication_screen", "medication_overview_help"), currentDate = inputTime(new Date().toISOString()).slice(0,10), current = treatments.filter(row => row.data.start_date <= currentDate && row.data.end_date >= currentDate); card.append(node("div", `${current.length} ${t("prescribed_orders")}`, "metric-value")); current.slice(0,3).forEach(row => card.append(node("p", `${row.data.medication} · ${row.data.dose}`))); if (!current.length) card.append(node("p", t("no_treatments"), "empty")); buttons(card, openTabButton("open_medication", () => openTab("treatments"), true)); grid.append(card); }
    if (permitted("reports")) { const card = section("nursing_sheet", isFamily() ? "approved_reports_only" : "reports_overview_help"), latest = [...daily, ...handover].sort((a,b) => new Date(b.observed_at)-new Date(a.observed_at)).slice(0,2); latest.forEach(row => { const box = node("div", undefined, "report-body"); box.append(node("strong", t(row.kind)), node("p", row.data.general_condition || row.data.ending_condition), node("small", `${row.author_name} · ${localTime(row.observed_at)}`)); card.append(box); }); if (!latest.length) card.append(node("p", t("no_reports"), "empty")); buttons(card, action("open_reports", () => openTab("reports")), ...(!isFamily() && writer() && actor.role !== "therapist" ? [openTabButton("new_daily", () => entryForm("daily"), true)] : [])); grid.append(card); }
    if (permitted("roster")) { const card = section("nursing_roster", "roster_overview_help"), next = shifts.filter(row => !row.cancelled && new Date(row.ends_at) > new Date()).sort((a,b) => new Date(a.starts_at)-new Date(b.starts_at))[0]; if (next) { card.append(node("div", next.nurse_name, "metric-value"), badge(new Date(next.starts_at) <= new Date() ? "done" : "pending", new Date(next.starts_at) <= new Date() ? "ongoing_shift" : "next_shift"), node("p", `${localTime(next.starts_at)} — ${localTime(next.ends_at)}`)); } else card.append(node("p", t("no_shifts"), "empty")); buttons(card, action("open_roster", () => openTab("roster"))); grid.append(card); }
    if (permitted("monitoring")) {
      const card = section("daily_monitoring", "summary_period_help"), label = node("label", t("period_from")), input = node("input"), results = node("div"), toolbar = node("div", undefined, "toolbar"); input.type = "datetime-local"; input.required = true; input.value = periodStarts.get(patientId) || defaultCairoDayStart(); card.classList.add("wide-card"); label.append(input); toolbar.append(label, action("summary", load)); card.append(toolbar, results); grid.append(card);
      async function load() { const data = await api(path("summary?start=" + encodeURIComponent(fromTime(input.value || defaultCairoDayStart())))); input.value = inputTime(data.start); periodStarts.set(patientId,input.value); results.replaceChildren(); const metrics = node("div", undefined, "metrics"); ["intake_ml","output_ml","balance_ml"].forEach(name => metric(metrics,name,data[name])); results.append(metrics); if (isFamily()) vitalCards(results,null,data.averages,null); }
      await load(); buttons(card, openTabButton("fluids", () => openTab("fluids"), true), action(isFamily() ? "vital_averages" : "vitals", () => openTab("vitals")));
    }
    if (detail && !isFamily()) { const card = section("medical_summary", null); card.append(node("h3", t("current_condition")), node("p", detail.current_condition || t("not_recorded")), node("h3", t("medical_history")), node("p", detail.medical_history || t("not_recorded"))); buttons(card,action("profile", () => openTab("profile"))); grid.append(card); }
    if (permitted("appointments")) { const card = section("services_visits", "services_overview_help"); card.append(node("p", t("service_list_summary"))); buttons(card, action("appointments", () => openTab("appointments"))); grid.append(card); }
    body.append(grid);
  }
  const patientFields = [field("full_name", "text", true), field("age", "number", true), field("identification"), ...["medical_history", "current_condition", "internal_notes"].map(k => field(k, "textarea"))];
  async function profile(container) {
    const body = section("profile", "profile_description"); container.append(body);
    const data = await api(`/patients/${patientId}`); body.append(node("h3", t("medical_summary")), record(data, ["full_name", "age", "identification", "medical_history", "current_condition", "diagnosis", "diagnosis_approved_by", "diagnosis_approved_at", ...(isAdmin() ? ["internal_notes"] : [])]));
    if (isAdmin()) body.append(action("edit", () => openForm("profile", patientFields, data, async d => { d.monitoring_plan = data.monitoring_plan; await api(`/patients/${patientId}`, { method: "PUT", body: d }); await loadPatients(); })));
    if (["admin", "doctor"].includes(actor.role)) body.append(action("diagnosis", () => openForm("diagnosis", [field("diagnosis", "textarea", true), field("approved_by", "text", true), field("approved_at", "datetime-local", true), field("reason", "text", true)], { approved_by: actor.role === "doctor" ? actor.name : data.diagnosis_approved_by, approved_at: new Date().toISOString(), diagnosis: data.diagnosis }, d => api(path("diagnosis"), { method: "PUT", body: d }))));
    if (isAdmin()) body.append(action("monitoring_plan", () => {
      const metricNames = ["systolic", "diastolic", "heart_rate", "respiratory_rate", "temperature", "spo2", "glucose", "pain"];
      const fields = [field("interval_minutes", "number"), field("period_start", "time"), field("authorized_by"), field("authorization_reference")]; const values = { ...data.monitoring_plan };
      metricNames.forEach(k => { words[k + "_min"] = [t(k) + " — الحد الأدنى", t(k) + " — minimum"]; words[k + "_max"] = [t(k) + " — الحد الأعلى", t(k) + " — maximum"]; fields.push(field(k + "_min", "number"), field(k + "_max", "number")); values[k + "_min"] = data.monitoring_plan.thresholds?.[k]?.minimum; values[k + "_max"] = data.monitoring_plan.thresholds?.[k]?.maximum; });
      openForm("monitoring_plan", fields, values, d => { const thresholds = {}; metricNames.forEach(k => { if (d[k + "_min"] !== null || d[k + "_max"] !== null) thresholds[k] = { minimum: d[k + "_min"], maximum: d[k + "_max"] }; }); return api(`/patients/${patientId}`, { method: "PUT", body: { ...Object.fromEntries(patientFields.map(f => [f.name, data[f.name] ?? ""])), monitoring_plan: { interval_minutes: d.interval_minutes, period_start: d.period_start || null, authorized_by: d.authorized_by || null, authorization_reference: d.authorization_reference || null, thresholds } } }); });
    }));
  }
  const treatmentFields = ["medication", "dose", "route", "frequency", "scheduled_times", "prescribing_doctor", "authorization_reference"].map(k => field(k, "text", true)).concat([field("start_date", "date", true), field("end_date", "date", true), field("instructions", "textarea")]);
  const saveTreatment = d => ({ ...d, scheduled_times: d.scheduled_times.split(",").map(s => s.trim()) });
  async function treatments(container) {
    const [rows, administrations] = await Promise.all([api(path("treatments")), api(path("entries?kind=medication"))]);
    if (isFamily()) {
      const body = section("family_tab_meds", "authorized_orders_only");
      if (!rows.length) emptyState(body, "no_treatments", "authorized_orders_only");
      else {
        const grid = node("div", undefined, "family-med-grid");
        rows.forEach(row => {
          const card = node("article", undefined, "family-med-card");
          card.append(node("h3", row.data.medication));
          const meta = node("div", undefined, "family-med-meta");
          meta.append(
            node("span", `${t("dose")}: ${row.data.dose}`, "family-med-pill"),
            node("span", row.data.route, "family-med-pill"),
            node("span", row.data.frequency, "family-med-pill")
          );
          card.append(meta, node("p", `${t("dose_times_display")}: ${row.data.scheduled_times.map(v => v.slice(0, 5)).join(" · ")}`), node("small", `${t("prescribing_doctor")}: ${row.data.prescribing_doctor} · ${row.data.start_date} → ${row.data.end_date}`));
          if (row.data.instructions) card.append(node("p", row.data.instructions, "muted"));
          grid.append(card);
        });
        body.append(grid);
      }
      container.append(body);
      const hist = section("administration_history", "approved_reports_only");
      if (administrations.length) {
        const hList = table(["medication", "scheduled_at", "status", "observed_at", "author_name", "reason"]);
        administrations.slice().sort((a, b) => new Date(b.observed_at) - new Date(a.observed_at)).forEach(row => {
          const snap = row.data.treatment_snapshot || rows.find(r => r.id === row.data.treatment_id)?.data || {};
          cells(hList.body, [snap.medication || "—", localTime(row.data.scheduled_at), badge(row.data.status), localTime(row.observed_at), row.author_name || "—", row.data.reason || "—"]);
        });
        hist.append(hList.wrap);
      } else {
        hist.append(node("p", language === "ar" ? "لم تُعتمد جرعات مسجلة للعرض بعد — تظهر هنا فور إعطاء التمريض للجرعة واعتماد الإدارة." : "No approved dose records shared yet — they appear here once administered and approved.", "muted"));
      }
      container.append(hist);
      return;
    }
    const body = section("medication_screen", "treatments_description", ...(isAdmin() ? [openTabButton("add_prescription", () => openForm("treatments", treatmentFields, {}, d => api(path("treatments"), {method:"POST",body:saveTreatment(d)})), true)] : [])); container.append(body);
    body.append(node("p", t("medication_notice"), "notice"));
    let filterStatus = "all_doses";
    const emarBar = node("div", undefined, "emar-bar"), searchBox = node("input"), pills = node("div", undefined, "emar-pills");
    searchBox.type = "search"; searchBox.className = "emar-search"; searchBox.placeholder = language === "ar" ? "بحث في أسماء الأدوية، الجرعة، أو المسار..." : "Search medications, dose, or route...";
    const pillButtons = {};
    ["all_doses","pending","done","delayed","not_given"].forEach(name => {
      const btn = node("button", t(name), "emar-pill" + (name === filterStatus ? " active" : "")); btn.type = "button";
      btn.onclick = () => { filterStatus = name; Object.entries(pillButtons).forEach(([k, el]) => el.classList.toggle("active", k === name)); load().catch(error); };
      pillButtons[name] = btn; pills.append(btn);
    });
    emarBar.append(searchBox, pills);
    const toolbar = node("div", undefined, "toolbar"), label = node("label", t("period_from")), start = node("input"), scheduled = node("div"); start.type = "datetime-local"; start.required = true; start.value = doseStarts.get(patientId) || ""; label.append(start); toolbar.append(label, action("show_schedule", load));
    body.append(emarBar, toolbar, scheduled);
    searchBox.oninput = () => load().catch(error);
    if (!start.value && actor.role === "nurse" && permissions.includes("roster")) { const shifts = await api(path("shifts")), now = Date.now(), shift = shifts.find(s => !s.cancelled && s.nurse_id === actor.id && new Date(s.starts_at).getTime() <= now && new Date(s.ends_at).getTime() > now); if (shift) start.value = inputTime(shift.starts_at); }
    if (!start.value) start.value = defaultCairoDayStart();
    async function load() {
      if (!start.reportValidity()) return; doseStarts.set(patientId, start.value);
      const items = await api(path("treatment-schedule?start=" + encodeURIComponent(fromTime(start.value)))), list = table(["scheduled_at", "medication", "dose", "status", "observed_at", "author_name", "dose_action"]); scheduled.replaceChildren();
      const counts = node("div", undefined, "metrics"); ["pending","done","not_given","delayed"].forEach(name => metric(counts,name,items.filter(item => item.status === name).length)); scheduled.append(counts);
      const q = searchBox.value.trim().toLocaleLowerCase();
      const visible = items.filter(item => (filterStatus === "all_doses" || item.status === filterStatus) && (!q || `${item.medication} ${item.dose}`.toLocaleLowerCase().includes(q)));
      visible.forEach(item => { const recorded = administrations.find(r => r.id === item.entry_id), state = badge(item.status), controls = node("div", undefined, "header-actions");
        if (writer() && actor.role !== "therapist") {
          if (!item.entry_id) controls.append(openTabButton("mark_done", async () => { await api(path("entries"), { method: "POST", body: { kind: "medication", observed_at: new Date().toISOString(), data: { treatment_id: item.treatment_id, scheduled_at: item.scheduled_at, status: "done", reason: null } } }); await refreshView(); }, true), action("dose_options", () => entryForm("medication", { data: { treatment_id: item.treatment_id, scheduled_at: item.scheduled_at, status: "pending" } })));
          else if (recorded) controls.append(action("correct", () => entryForm("medication", recorded)));
        }
        cells(list.body, [localTime(item.scheduled_at), item.medication, item.dose, state, localTime(recorded?.observed_at), recorded?.author_name, controls]);
      }); if (visible.length) scheduled.append(list.wrap); else emptyState(scheduled, "no_matching_doses", "medication_empty_help");
    }
    await load();
    const orders = section("prescribed_orders", "authorized_orders_only"), list = table(["medication","dose","route","scheduled_times","start_date","end_date","prescribing_doctor",...(isAdmin() ? ["edit"] : [])]);
    rows.forEach(row => { const medication = node("div"); medication.append(node("strong", row.data.medication)); if (row.data.instructions) medication.append(node("small", row.data.instructions)); cells(list.body,[medication,row.data.dose,row.data.route,row.data.scheduled_times.map(time => time.slice(0,5)).join(" · "),row.data.start_date,row.data.end_date,row.data.prescribing_doctor,...(isAdmin() ? [action("edit", () => openForm("treatments", treatmentFields, {...row.data,scheduled_times:row.data.scheduled_times.join(",")}, d => api(path(`treatments/${row.id}`),{method:"PUT",body:saveTreatment(d)})))] : [])]); });
    if (rows.length) orders.append(list.wrap); else emptyState(orders,"no_treatments","authorized_orders_only"); container.append(orders);
    if (administrations.length) { const history = node("details", undefined, "card"), list = table(["medication","scheduled_at","status","observed_at","author_name","reason",...(!isFamily() && writer() && actor.role !== "therapist" ? ["correct"] : []),...(isAdmin() ? ["family_visible"] : [])]); history.append(node("summary",t("administration_history"))); administrations.forEach(row => { const snapshot = row.data.treatment_snapshot || rows.find(r => r.id === row.data.treatment_id)?.data || {}; cells(list.body,[snapshot.medication,localTime(row.data.scheduled_at),badge(row.data.status),localTime(row.observed_at),row.author_name,row.data.reason || "—",...(!isFamily() && writer() && actor.role !== "therapist" ? [action("correct",() => entryForm("medication",row))] : []),...(isAdmin() ? [sharing(row,"entries")] : [])]); }); history.append(list.wrap); container.append(history); }
  }
  const entryFields = {
    vital: ["systolic", "diastolic", "heart_rate", "respiratory_rate", "temperature", "spo2", "glucose", "pain"].map(k => field(k, "number")).concat(["consciousness", "skin", "wound_location", "wound_size", "wound_appearance", "pressure_ulcer", "edema", "skin_color", "observations"].map(k => field(k, "textarea"))),
    fluid: [field("direction", "select", true, ["intake", "output"]), field("type", "select", true, ["iv", "oral", "enteral", "other_intake", "urine", "vomiting", "drainage", "diarrhea", "other_output"]), field("quantity_ml", "number", true), field("notes", "textarea")],
    daily: ["general_condition", "consciousness", "complaints_symptoms", "vital_signs", "skin_assessment", "wound_pressure_ulcer", "medications", "fluid_intake_output", "interventions", "patient_response", "significant_changes", "recommendations"].map((k, i) => field(k, "textarea", i === 0)),
    handover: ["beginning_condition", "ending_condition", "medications_administered_pending", "vital_signs", "fluid_balance", "skin_wound", "events_complications", "pending_tasks", "incoming_instructions", "outgoing_nurse", "incoming_nurse"].map(k => field(k, "textarea", ["beginning_condition", "ending_condition", "outgoing_nurse", "incoming_nurse"].includes(k))),
    medication: [field("treatment_id", "number", true), field("scheduled_at", "datetime-local", true), field("status", "select", true, ["pending", "done", "not_given", "delayed"]), field("reason", "textarea")],
    physiotherapy: [field("appointment_id", "number", true), field("assessment_before", "textarea", true), field("assessment_after", "textarea", true), field("progress_notes", "textarea", true), field("total_sessions", "number", true), field("completed_sessions", "number", true)]
  };
  function entryForm(kind, row) { openForm(kind, [field("observed_at", "datetime-local", true), ...entryFields[kind], ...(row?.id ? [field("correction_reason", "textarea", true)] : [])], { ...row?.data, observed_at: row?.observed_at || new Date().toISOString(), outgoing_nurse: row?.data?.outgoing_nurse || actor.name }, d => { const observed_at = d.observed_at, correction_reason = d.correction_reason; delete d.observed_at; delete d.correction_reason; if (kind === "vital") Object.keys(d).forEach(k => { if (d[k] === "") d[k] = null; }); if (kind === "medication") d.reason ||= null; return api(path("entries"), { method: "POST", body: { kind, observed_at, data: d, ...(row?.id ? { supersedes_id: row.id, correction_reason } : {}) } }); }); }
  function sharing(row, resource) { return action(row.family_visible ? "revoke" : "approve", () => openForm("approve", [field("reason", "textarea", true)], {}, d => api(path(`${resource}/${row.id}/sharing`), { method: "PATCH", body: { family_visible: !row.family_visible, reason: d.reason } }))); }
  async function reports(container) {
    const kinds = actor.role === "therapist" ? ["physiotherapy"] : ["daily", "handover", "physiotherapy"]; if (!kinds.includes(reportKind)) reportKind = kinds[0];
    const body = section(isFamily() ? "family_tab_reports" : "nursing_sheet", isFamily() ? "approved_reports_only" : "reports_description", action("print", () => window.print())); container.append(body);
    if (!isFamily()) body.append(node("p",t("report_review_notice"),"notice"));
    segmented(body,kinds,reportKind,async kind => { reportKind = kind; await render(); });
    if (writer() && (actor.role !== "nurse" || reportKind !== "physiotherapy")) { const add = action(reportKind === "daily" ? "new_daily" : reportKind === "handover" ? "new_handover" : "new_session",() => entryForm(reportKind)); add.classList.add("primary"); body.append(add); }
    const toolbar = node("form",undefined,"toolbar"), search = node("input"), start = node("input"), end = node("input"), results = node("div"); search.type = "search"; search.maxLength = 100; start.type = end.type = "datetime-local";
    [["search",search],["from_date",start],["to_date",end]].forEach(([name,input]) => { const label = node("label",t(name),name === "search" ? "search-field" : undefined); label.append(input); toolbar.append(label); }); const submit = node("button",t("search")); submit.type = "submit"; toolbar.append(submit); toolbar.onsubmit = async event => { event.preventDefault(); try { await load(); } catch (e) { error(e); } }; body.append(toolbar,results);
    async function load() {
      const query = new URLSearchParams({search:search.value}); if (start.value) query.set("start",fromTime(start.value)); if (end.value) query.set("end",fromTime(end.value)); if (start.value && end.value && fromTime(start.value) >= fromTime(end.value)) throw Error(t("invalid_range"));
      const rows = await api(path(`entries?kind=${reportKind}&${query}`)); results.replaceChildren();
      rows.forEach(row => { const box = node("article",undefined,"record report-card"), header = node("div",undefined,"report-header"), title = node("div"); title.append(node("h3",t(row.kind)),node("small",`${row.author_name} · ${localTime(row.observed_at)}`)); header.append(title,badge(row.family_visible ? "approved" : "pending",row.family_visible ? "family_visible" : "awaiting_review")); box.append(header); const data = node("div",undefined,"report-body data-grid"); Object.entries(row.data).filter(([,value]) => value !== "" && value !== null).forEach(([name,value]) => { const item = node("div"); item.append(node("strong",t(name)),node("p",value)); data.append(item); }); box.append(data); if (row.kind === "physiotherapy") box.append(node("p",`${t("session_remaining")}: ${row.data.total_sessions-row.data.completed_sessions}`));
        if (writer() && (actor.role !== "nurse" || row.kind !== "physiotherapy")) buttons(box,action("correct",() => entryForm(row.kind,row))); if (isAdmin()) buttons(box,sharing(row,"entries")); results.append(box);
      }); if (!rows.length) emptyState(results,"no_reports","reports_empty_help");
    }
    await load();
  }
  function chart(body, values, title) { body.append(node("h3", title)); if (!values.length) return; const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"); svg.setAttribute("viewBox", "0 0 600 160"); svg.setAttribute("role", "img"); svg.setAttribute("aria-label", title); svg.classList.add("chart"); const min = Math.min(...values), max = Math.max(...values), span = max - min || 1; const line = document.createElementNS(svg.namespaceURI, "polyline"); line.setAttribute("points", values.map((v, i) => `${20 + i * 560 / Math.max(1, values.length - 1)},${140 - (v - min) * 120 / span}`).join(" ")); line.setAttribute("fill", "none"); line.setAttribute("stroke", "#067b85"); line.setAttribute("stroke-width", "3"); svg.append(line); body.append(svg, node("p", `${min} — ${max}`, "chart-label")); }
  function fluidComparison(body, data) {
    body.append(node("h3", t("fluid_comparison"))); const values = [data.previous_balance_ml, data.balance_ml], labels = [t("previous_period"), t("current_period")], svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"); svg.setAttribute("viewBox", "0 0 600 180"); svg.setAttribute("role", "img"); svg.setAttribute("aria-label", `${t("fluid_comparison")}: ${values.join(" / ")}`); svg.classList.add("chart"); const low = Math.min(0,...values), high = Math.max(0,...values), span = high-low || 1, y = value => 140-(value-low)*110/span, axis = document.createElementNS(svg.namespaceURI,"line"); axis.setAttribute("x1","30"); axis.setAttribute("x2","570"); axis.setAttribute("y1",y(0)); axis.setAttribute("y2",y(0)); axis.setAttribute("stroke","#bac8da"); svg.append(axis);
    values.forEach((value,index) => { const bar = document.createElementNS(svg.namespaceURI,"rect"), text = document.createElementNS(svg.namespaceURI,"text"), label = document.createElementNS(svg.namespaceURI,"text"), x = 120+index*270; bar.setAttribute("x",x); bar.setAttribute("y",Math.min(y(0),y(value))); bar.setAttribute("width","90"); bar.setAttribute("height",Math.abs(y(value)-y(0))); bar.setAttribute("fill",index ? "#2857a4" : "#98aecb"); text.setAttribute("x",x+45); text.setAttribute("y",value >= 0 ? y(value)-8 : y(value)+17); text.setAttribute("text-anchor","middle"); text.setAttribute("font-size","13"); text.textContent = value; label.setAttribute("x",x+45); label.setAttribute("y","172"); label.setAttribute("text-anchor","middle"); label.setAttribute("font-size","11"); label.textContent = labels[index]; svg.append(bar,text,label); }); body.append(svg);
  }
  async function monitoring(container, mode) {
    const clinicalWriter = !isFamily() && writer() && actor.role !== "therapist", body = section(mode === "fluids" ? "fluids" : isFamily() ? "vital_averages" : "vitals", `${mode}_description`, ...(clinicalWriter && mode === "fluids" ? [openTabButton("record_fluid",() => entryForm("fluid"),true)] : [])); container.append(body);
    let plan = null; if (!isFamily() && permissions.includes("profile")) { try { plan = (await api(`/patients/${patientId}`)).monitoring_plan; } catch {} }
    if (mode === "vitals" && !isFamily()) {
      if (plan?.interval_minutes) body.append(node("p", `${t("monitoring_interval")}: ${plan.interval_minutes} ${language === "ar" ? "دقيقة" : "min"}`, "monitor-badge"));
      if (clinicalWriter) {
        const inlineCard = node("section", undefined, "card inline-vitals-card"), inlineForm = node("form");
        const head = node("div", undefined, "inline-vitals-head");
        const obsLabel = node("label"), obsInput = node("input");
        obsInput.name = "observed_at"; obsInput.type = "datetime-local"; obsInput.required = true; obsInput.value = inputTime(new Date().toISOString());
        obsLabel.append(node("span", t("observed_at")), obsInput);
        head.append(node("h3", t("inline_vitals_title")), obsLabel);
        const grid = node("div", undefined, "inline-vitals-grid");
        const quickDefs = [
          ["respiratory_rate", "number"], ["spo2", "number"],
          ["systolic", "number"], ["diastolic", "number"],
          ["heart_rate", "number"], ["temperature", "number"],
          ["glucose", "number"], ["pain", "number"],
          ["consciousness", "text"]
        ];
        quickDefs.forEach(([name, type]) => {
          const lbl = node("label"), ctrl = node("input");
          ctrl.name = name; ctrl.type = type;
          if (type === "number") { ctrl.step = name === "pain" ? "1" : "any"; if (name !== "temperature") ctrl.min = "0"; if (name === "pain") ctrl.max = "10"; if (name === "spo2") ctrl.max = "100"; }
          if (name === "consciousness") lbl.className = "wide-field";
          lbl.append(node("span", t(name)), ctrl); grid.append(lbl);
        });
        const extra = node("details", undefined, "form-section"), extraGrid = node("div", undefined, "form-grid");
        extra.append(node("summary", t("additional_details")), extraGrid);
        ["skin", "wound_location", "wound_size", "wound_appearance", "pressure_ulcer", "edema", "skin_color", "observations"].forEach(name => {
          const lbl = node("label"), ctrl = node("textarea"); ctrl.name = name; ctrl.maxLength = ["wound_location", "wound_size"].includes(name) ? 500 : 5000;
          lbl.append(node("span", t(name)), ctrl); extraGrid.append(lbl);
        });
        const submitBtn = node("button", t("save_vitals"), "primary"); submitBtn.type = "submit";
        const formActions = node("div", undefined, "record-actions"); formActions.append(submitBtn);
        inlineForm.append(head, grid, extra, formActions);
        inlineForm.onsubmit = async ev => {
          ev.preventDefault(); submitBtn.disabled = true;
          try {
            const payload = {};
            quickDefs.forEach(([name, type]) => {
              const raw = inlineForm.elements.namedItem(name).value.trim();
              if (raw === "") payload[name] = null;
              else payload[name] = type === "number" ? Number(raw) : raw;
            });
            ["skin", "wound_location", "wound_size", "wound_appearance", "pressure_ulcer", "edema", "skin_color", "observations"].forEach(name => {
              const raw = inlineForm.elements.namedItem(name).value.trim();
              payload[name] = raw === "" ? null : raw;
            });
            await api(path("entries"), { method: "POST", body: { kind: "vital", observed_at: fromTime(obsInput.value), data: payload } });
            $("message").classList.remove("error"); $("message").textContent = t("saved");
            await refreshView();
          } catch (e) { error(e); } finally { submitBtn.disabled = false; }
        };
        inlineCard.append(inlineForm);
        container.append(inlineCard);
      }
      const latest = await api(path("entries?kind=vital")); body.append(node("p",t("latest_recorded_vitals"),"eyebrow")); vitalCards(body,[...latest].sort((a,b) => new Date(b.observed_at)-new Date(a.observed_at)), null, plan);
    }
    const toolbar = node("div",undefined,"toolbar"), label = node("label",t("period_from")), start = node("input"), result = node("div"); start.type = "datetime-local"; start.value = periodStarts.get(patientId) || ""; label.append(start); toolbar.append(label,action("show_period",load)); body.append(toolbar,result);
    if (!start.value && actor.role === "nurse" && permissions.includes("roster")) { const shifts = await api(path("shifts")), now = Date.now(), ongoing = shifts.find(row => !row.cancelled && row.nurse_id === actor.id && new Date(row.starts_at).getTime() <= now && new Date(row.ends_at).getTime() > now); if (ongoing) start.value = inputTime(ongoing.starts_at); }
    if (!start.value && !plan?.period_start) start.value = defaultCairoDayStart();
    async function load() {
      const data = await api(path("summary" + (start.value ? "?start=" + encodeURIComponent(fromTime(start.value)) : ""))); start.value = inputTime(data.start); periodStarts.set(patientId,start.value); result.replaceChildren(node("p",`${localTime(data.start)} — ${localTime(data.end)}`,"muted"));
      if (mode === "fluids") { const metrics = node("div",undefined,"metrics"); ["intake_ml","output_ml","balance_ml","previous_balance_ml"].forEach(name => metric(metrics,name,data[name])); result.append(metrics,node("p",t("recorded_only"),"notice")); fluidComparison(result,data); }
      else { result.append(node("h3",t("daily_average"))); vitalCards(result,null,data.averages,plan); const charts = node("div",undefined,"charts-grid"); Object.entries(data.series).forEach(([name,series]) => { if (series.length) { const box = node("div"); const ordered = [...series].sort((a,b) => new Date(a.time)-new Date(b.time)); chart(box,ordered.map(point => point.value),t(name)); box.append(node("p",`${localTime(ordered[0].time)} — ${localTime(ordered.at(-1).time)}`,"chart-label")); charts.append(box); } }); result.append(charts); }
      if (mode === "fluids" && data.hours.length) {
        const list = table(["hour","input_column","output_column","balance_ml",...(clinicalWriter ? ["save_hour"] : [])]); list.el.classList.add("fluid-table");
        data.hours.forEach(hour => {
          const controls = [];
          function amountCell(direction, recorded) { const cell = node("div"); cell.append(node("span",`${t("recorded")}: ${hour.entries ? recorded : "—"}`,"recorded" + (hour.entries && recorded > 0 ? " has-val" : ""))); if (clinicalWriter) { const amount = node("input"), type = node("select"); amount.type = "number"; amount.min = "0"; amount.max = "100000"; amount.step = "any"; amount.placeholder = "mL"; amount.setAttribute("aria-label",`${t(direction)} mL · ${shortTime(hour.start)}`); const placeholder = node("option",t("select_type")); placeholder.value = ""; type.append(placeholder); (direction === "intake" ? ["oral","iv","enteral","other_intake"] : ["urine","vomiting","drainage","diarrhea","other_output"]).forEach(name => { const option = node("option",t(name)); option.value = name; type.append(option); }); type.setAttribute("aria-label",`${t(direction)} ${t("type")} · ${shortTime(hour.start)}`); cell.append(amount,type); controls.push({direction,amount,type}); } return cell; }
          const net = hour.intake_ml - hour.output_ml;
          const netNode = hour.entries ? node("span", (net > 0 ? "+" : "") + net, net > 0 ? "fluid-pos" : net < 0 ? "fluid-neg" : "") : "—";
          const values = [localTime(hour.start),amountCell("intake",hour.intake_ml),amountCell("output",hour.output_ml),netNode];
          if (clinicalWriter) { const save = action("save_hour",async () => { const filled = controls.filter(item => item.amount.value !== ""); if (!filled.length) throw Error(t("enter_amount")); for (const item of filled) { if (!item.amount.reportValidity()) return; if (!item.type.value) { item.type.focus(); throw Error(t("select_type")); } } try { for (const item of filled) { await api(path("entries"),{method:"POST",body:{kind:"fluid",observed_at:hour.start,data:{direction:item.direction,type:item.type.value,quantity_ml:Number(item.amount.value),notes:""}}}); item.amount.value = ""; } await load(); $("message").classList.remove("error"); $("message").textContent = t("saved"); } catch (e) { await load(); throw e; } }); save.setAttribute("aria-label",`${t("save_hour")} · ${shortTime(hour.start)}`); values.push(save); } cells(list.body,values);
        });
        const foot = node("tfoot"), row = node("tr"); [t("total"),data.intake_ml,data.output_ml,(data.balance_ml > 0 ? "+" : "") + data.balance_ml,...(clinicalWriter ? [""] : [])].forEach(value => row.append(node("td",value))); foot.append(row); list.el.append(foot); result.append(list.wrap);
      }
      if (!isFamily()) {
        const kind = mode === "fluids" ? "fluid" : "vital", rows = await api(path(`entries?kind=${kind}&start=${encodeURIComponent(data.start)}&end=${encodeURIComponent(data.end)}`)), history = node("details",undefined,"card"); history.append(node("summary",t("measurement_history")));
        const headers = kind === "fluid" ? ["observed_at","direction","type","quantity_ml","author_name"] : ["observed_at","blood_pressure","heart_rate","respiratory_rate","spo2","temperature","glucose","author_name"], tableView = table([...headers,...(clinicalWriter ? ["correct"] : [])]);
        rows.forEach(row => { const data = row.data, values = kind === "fluid" ? [localTime(row.observed_at),t(data.direction),t(data.type),data.quantity_ml,row.author_name] : [localTime(row.observed_at),`${data.systolic ?? "—"}/${data.diastolic ?? "—"}`,data.heart_rate ?? "—",data.respiratory_rate ?? "—",data.spo2 ?? "—",data.temperature ?? "—",data.glucose ?? "—",row.author_name]; if (clinicalWriter) values.push(action("correct",() => entryForm(kind,row))); cells(tableView.body,values); }); if (rows.length) history.append(tableView.wrap); else history.append(node("p",t("no_measurements"),"empty")); result.append(history);
      }
    }
    await load();
  }
  async function roster(container) {
    const body = section("nursing_roster","roster_description"); container.append(body); let assigned = [];
    if (isAdmin()) { const [accounts,links] = await Promise.all([api("/accounts"),api(path("access"))]); accountRows = accounts; assigned = accounts.filter(account => account.role === "nurse" && account.is_active && links.some(link => link.account_id === account.id && link.is_active)); if (assigned.length) { const add = action("add_shift",() => openForm("roster",[field("nurse_id","select",true,assigned.map(account => ({value:account.id,label:account.full_name}))),field("starts_at","datetime-local",true)],{},data => api(path("shifts"),{method:"POST",body:{...data,nurse_id:Number(data.nurse_id)}}))); add.classList.add("primary"); body.append(add); } else emptyState(body,"assign_accounts","setup_access_help",action("assign_accounts",() => manageAccounts(true))); }
    const rows = await api(path("shifts")), list = table(["nurse_name","starts_at","ends_at","shift_status","arrived_at","departed_at",...(!isFamily() ? ["actions"] : [])]);
    rows.forEach(row => { const controls = node("div",undefined,"header-actions"); if (isAdmin()) controls.append(action("edit",() => openForm("roster",[field("nurse_id","select",true,accountRows.filter(account => assigned.some(item => item.id === account.id) || account.id === row.nurse_id).map(account => ({value:account.id,label:account.full_name}))),field("starts_at","datetime-local",true),field("cancelled","boolean"),field("reason","textarea",true)],row,data => api(path(`shifts/${row.id}`),{method:"PUT",body:{...data,nurse_id:Number(data.nurse_id)}}))));
      if (actor.role === "nurse" && row.nurse_id === actor.id && !row.cancelled && !row.departed_at) controls.append(action(row.arrived_at ? "departure" : "arrival",async () => { await api(path(`shifts/${row.id}/attendance`),{method:"POST",body:{event:row.arrived_at ? "departure" : "arrival"}}); await render(); }));
      const status = row.cancelled ? "cancelled" : new Date(row.ends_at) <= new Date() ? "completed" : new Date(row.starts_at) <= new Date() ? "ongoing_shift" : "next_shift"; cells(list.body,[row.nurse_name,localTime(row.starts_at),localTime(row.ends_at),badge(row.cancelled ? "cancelled" : status === "ongoing_shift" ? "done" : "pending",status),localTime(row.arrived_at),localTime(row.departed_at),...(!isFamily() ? [controls] : [])]);
    }); if (rows.length) body.append(list.wrap); else emptyState(body,"no_shifts","roster_empty_help");
  }
  const kinds = ["doctor", "physiotherapy", "iron_infusion", "random_glucose", "feeding_tube", "allergy", "vac", "radiology", "laboratory", "home_visit"];
  const appointmentKind = row => row.details?.home_service || row.kind;
  function appointmentForm(kind, prefill = null) {
    const common = [field("reason", "textarea", true), field("location", "text", true), field("contact", "text", true), field("preferred_at", "datetime-local", true)];
    if (kind === "doctor") common.push(field("patient_identification"), field("complaint", "textarea"), field("symptoms", "textarea"), field("symptom_duration"), field("current_condition", "textarea"), field("stability", "select", true, ["unknown", "stable", "deteriorating"]), field("medications", "textarea"), field("previous_reports", "textarea"), ...entryFields.vital.filter(f => f.type === "number"));
    if (["radiology", "laboratory"].includes(kind)) common.push(field("examination_name", "text", true), field("examination_details", "textarea"));
    if (kind === "vac") common.push(field("wound_location", "text", true), field("wound_type", "select", true, ["post_surgical", "pressure_ulcer", "other"]), field("surgery_date", "date"), field("wound_size_condition", "textarea"), field("existing_vac", "boolean"));
    if (kind === "feeding_tube") common.push(field("tube_type", "text", true), field("tube_existing", "boolean"), field("last_tube_replacement", "date"));
    if (kind === "allergy") common.push(field("allergy_test_type", "text", true), field("suspected_allergen", "text", true), field("previous_reactions", "textarea"), field("known_allergies", "textarea"));
    common.push(field("emergency_acknowledged", "boolean", true));
    const defaults = prefill ? {
      reason: `${prefill.pathway_title} (${prefill.outcome})`,
      complaint: prefill.pathway_title,
      symptoms: prefill.summary.slice(0, 4800),
      stability: prefill.stability || "unknown"
    } : {};
    openForm(kind, common, defaults, d => { const latest_vitals = {}; entryFields.vital.filter(f => f.type === "number").forEach(f => { if (d[f.name] !== undefined) { if (d[f.name] !== null) latest_vitals[f.name] = d[f.name]; delete d[f.name]; } }); if (Object.keys(latest_vitals).length) d.latest_vitals = latest_vitals; ["surgery_date", "last_tube_replacement", "symptom_duration", "patient_identification"].forEach(k => { if (d[k] === "") d[k] = null; }); if (prefill) d.triage = { pathway: prefill.pathway, pathway_title: prefill.pathway_title, outcome: prefill.outcome, answers: prefill.answers }; return api(path("appointments"), { method: "POST", body: { kind: ["iron_infusion", "random_glucose"].includes(kind) ? "home_visit" : kind, details: { ...d, ...(["iron_infusion", "random_glucose"].includes(kind) ? { home_service: kind } : {}) } } }); });
    $("editor-fields").prepend(node("p", t("emergency"), "warning wide-field"));
  }
  async function appointments(container) {
    const body = section("services_visits", "appointments_description"); container.append(body); body.append(node("p", t("emergency"), "warning"));
    if (isAdmin() || isFamily()) {
      const choices = node("div", undefined, "service-options");
      kinds.forEach(kind => {
        const button = action(kind, () => {
          if (kind === "doctor" && window.AmanTriage) {
            window.AmanTriage.open({ onComplete: (result) => appointmentForm("doctor", result) });
          } else {
            appointmentForm(kind);
          }
        });
        button.className = "service-option";
        button.replaceChildren(icon(kind === "physiotherapy" ? "vitals" : "appointments"), node("span", t(kind)));
        choices.append(button);
      });
      body.append(node("h3", t("request_service")), choices);
    }
    const rows = await api(path("appointments")); let assigned = [];
    if (isAdmin()) { const [accounts, links] = await Promise.all([api("/accounts"), api(path("access"))]); assigned = accounts.filter(account => account.is_active && links.some(link => link.account_id === account.id && link.is_active)); }
    body.append(node("h3", t("your_requests"))); const list = table(["kind", "status", "preferred_at", "scheduled_at", "facility", "actions"]);
    const transitions = {new:["under_review","confirmed","cancelled"],under_review:["under_review","confirmed","cancelled"],confirmed:["confirmed","completed","cancelled"],completed:["results_uploaded"]};
    rows.forEach(row => { const controls = node("div", undefined, "header-actions"), details = node("details"); details.append(node("summary", t("request_details")), record(row.details, Object.keys(row.details).filter(key => row.details[key] !== "" && row.details[key] !== null && key !== "home_service"))); controls.append(details);
      if (isAdmin() && transitions[row.status]) controls.append(action("coordinate_appointment", () => openForm("appointments", [field("status", "select", true, transitions[row.status]), field("provider_id", "select", false, [{value:"",label:"—"}, ...assigned.filter(account => row.kind === "doctor" ? account.role === "doctor" : row.kind === "physiotherapy" ? account.role === "therapist" : ["doctor","nurse","therapist"].includes(account.role)).map(account => ({value:account.id,label:account.full_name}))]), field("facility"), field("scheduled_at", "datetime-local"), field("reason", "textarea", true)], row, data => api(path(`appointments/${row.id}`), {method:"PUT",body:{...data,provider_id:data.provider_id ? Number(data.provider_id) : null,facility:data.facility || null}}))));
      cells(list.body, [t(appointmentKind(row)), badge(row.status), localTime(row.details.preferred_at), localTime(row.scheduled_at), row.facility || "—", controls]);
    }); if (rows.length) body.append(list.wrap); else emptyState(body, "no_visits", "visits_empty_help");
  }
  async function documents(container) {
    const body = section("documents", "documents_description"); container.append(body);
    const form = node("form"), input = node("input"), label = node("label", t("documents")); input.type = "file"; input.accept = ".pdf,.jpg,.jpeg,.png"; input.required = true; label.append(input); const consent = node("input"); consent.required = true; consent.maxLength = 500; const consentLabel = node("label", t("consent_reference")); consentLabel.append(consent); const appointment = node("input"); appointment.type = "number"; appointment.min = "1"; const appointmentLabel = node("label", t("appointment_id")); appointmentLabel.append(appointment); const submit = node("button", t("save")); submit.type = "submit"; form.className = "form-grid"; form.append(label, consentLabel, appointmentLabel, submit); form.onsubmit = async e => { e.preventDefault(); submit.disabled = true; try { const data = new FormData(); data.set("file", input.files[0]); data.set("consent_reference", consent.value); if (appointment.value) data.set("appointment_id", appointment.value); await api(path("documents"), { method: "POST", multipart: data }); await render(); } catch (e) { error(e); } finally { submit.disabled = false; } }; const upload = node("details", undefined, "form-section"); upload.append(node("summary", t("upload_document")), node("p", t("private_upload_help"), "muted"), form); body.append(upload);
    const rows = await api(path("documents")), list = table(["filename", "appointment_id", "created_at", "status", "actions"]); rows.forEach(row => { const controls = node("div", undefined, "header-actions"); controls.append(action("download", async () => { const blob = await api(path(`documents/${row.id}/download`), {blob:true}); const url = URL.createObjectURL(blob), link = node("a"); link.href = url; link.download = row.filename; link.click(); setTimeout(() => URL.revokeObjectURL(url),1000); })); if (isAdmin()) controls.append(sharing(row,"documents")); cells(list.body,[row.filename,row.appointment_id || "—",localTime(row.created_at),badge(row.family_visible ? "approved" : "pending",row.family_visible ? "family_visible" : "awaiting_review"),controls]); }); if (rows.length) body.append(list.wrap); else emptyState(body,"no_documents","documents_description");
  }
  async function audit(container) { const body = section("audit", "audit_description"), rows = await api(path("audit")), list = table(["created_at","actor_name","action","resource","reason","request_details"]); container.append(body); rows.forEach(row => { const details = node("details"); details.append(node("summary",t("request_details")),record(row,["before","after"])); cells(list.body,[localTime(row.created_at),row.actor_name,t(row.action),row.resource,row.reason || "—",details]); }); if (rows.length) body.append(list.wrap); else listEmpty(body,rows); }
  async function notifications() {
    if (!actor) return; const rows = await api("/notifications"), list = $("notification-list"); $("notification-count").textContent = rows.filter(r => !r.read_at).length; list.replaceChildren();
    rows.forEach(row => { const box = node("div", t(row.event), "notification"), patient = patients.find(p => p.id === row.patient_id); box.append(node("small", `${patient?.full_name || `#${row.patient_id}`} · ${localTime(row.created_at)}`));
      const tab = ["daily_report", "handover_report", "therapy_report", "report_submitted"].includes(row.event) ? "reports" : row.event === "results_uploaded" ? "documents" : row.event.startsWith("roster") ? "roster" : ["important_update", "monitoring_due"].includes(row.event) ? "vitals" : row.event === "treatment_changed" ? "treatments" : ["nurse_assigned", "profile_updated"].includes(row.event) ? "profile" : "appointments";
      box.append(action("view_record", async () => { await selectPatient(row.patient_id, tab); $("notifications").hidden = true; })); if (!row.read_at) box.append(action("mark_read", () => api(`/notifications/${row.id}/read`, { method: "POST" }).then(notifications))); if (isAdmin()) box.append(node("small", `SMS: ${t(row.sms_status === "unknown" ? "delivery_unknown" : row.sms_status)} · WhatsApp: ${t(row.whatsapp_status === "unknown" ? "delivery_unknown" : row.whatsapp_status)}`)); list.append(box);
    }); listEmpty(list, rows);
  }
  async function manageAccounts(assign = false) {
    view = "accounts"; const tw = $("top-patient-nav-wrap"); if (tw) tw.hidden = true; page("accounts", "account_created_notice", "accounts"); $("workspace-breadcrumb").textContent = t("care_workspace"); const [accounts, allPatients] = await Promise.all([api("/accounts"), api("/patients")]); accountRows = accounts;
    const card = node("section", undefined, "card"), toolbar = node("div", undefined, "toolbar"), label = node("label", t("select_patient")), selector = node("select"); const placeholder = node("option", t("patient_context")); placeholder.value = ""; selector.append(placeholder);
    allPatients.forEach(p => { const option = node("option", p.full_name); option.value = p.id; selector.append(option); }); selector.value = patientId || ""; label.append(selector); toolbar.append(label); selector.onchange = async () => { patientId = Number(selector.value) || null; try { await manageAccounts(); } catch (e) { error(e); } };
    card.append(node("h2", t("accounts")), node("p", t("account_created_notice"), "notice"), toolbar, action("add", () => openForm("accounts", [field("username", "text", true), field("email", "email", false), field("full_name", "text", true), field("role", "select", true, ["nurse", "family", "patient", "doctor", "therapist"]), field("password", "password", true), field("phone", "tel")], {}, d => api("/accounts", { method: "POST", body: { ...d, username: d.username || null, email: d.email || null, phone: d.phone || null } }))));
    const links = selector.value ? await api(`/patients/${selector.value}/access`) : [];
    const list = table(["full_name", "username", "email", "role", "phone", "status", "permissions", "actions"]);
    accountRows.forEach(row => { const old = links.find(l => l.account_id === row.id), box = node("details"); box.append(node("summary", t("actions")));
      buttons(box, action("account_details", () => openForm("account_details", [field("full_name", "text", true), field("username", "text", false), field("phone", "tel")], row, d => api(`/accounts/${row.id}`, { method: "PATCH", body: { ...d, username: d.username || null, phone: d.phone || null } }))), action(row.is_active ? "deactivate" : "activate", async () => { await api(`/accounts/${row.id}`, { method: "PATCH", body: { is_active: !row.is_active } }); await manageAccounts(); }), action("reset_password", () => openForm("reset_password", [field("password", "password", true), field("reason", "textarea", true)], {}, d => api(`/accounts/${row.id}/reset-password`, { method: "POST", body: d }))));
      const grantButton = action("grant", () => { if (!selector.value) { selector.focus(); throw Error(t("patient_context")); } const fields = [field("is_active", "boolean"), field("consent_reference"), field("consent_at", "datetime-local")], names = ["profile", "treatments", "monitoring", "reports", "roster", "appointments", "documents"], values = { ...old, is_active: old?.is_active ?? true }; names.forEach(k => fields.push(field(k, "boolean"))); (old?.permissions || []).forEach(k => { values[k] = true; });
        openForm("grant", fields, values, d => { const selected = names.filter(k => d[k]); if (!selected.length) throw Error(t("permission_required")); if (["family", "patient"].includes(row.role) && d.is_active && !(d.consent_reference.trim() && d.consent_at)) throw Error(t("consent_reference") + " · " + t("consent_at")); return api(`/patients/${selector.value}/access/${row.id}`, { method: "PUT", body: { permissions: selected, is_active: d.is_active, consent_reference: d.consent_reference || null, consent_at: d.consent_at || null } }); });
        $("editor-title").textContent += ` · ${row.full_name} · ${allPatients.find(p => p.id === Number(selector.value))?.full_name}`;
      }); grantButton.disabled = !row.is_active; buttons(box, grantButton); cells(list.body,[row.full_name,row.username || "—",row.email,t(row.role),row.phone || "—",badge(row.is_active ? "done" : "cancelled",row.is_active ? "activate" : "deactivate"),old?.is_active ? old.permissions.map(t).join(" · ") : "—",box]);
    }); if (accountRows.length) card.append(list.wrap); else listEmpty(card,accountRows); $("content").replaceChildren(card); if (assign && !selector.value) selector.focus();
  }
  async function messagingSettings() {
    view = "sms"; const tw = $("top-patient-nav-wrap"); if (tw) tw.hidden = true; page("sms_settings", "sms_setup_help", "sms-settings"); $("workspace-breadcrumb").textContent = t("care_workspace"); const data = await api("/notification-settings"), card = node("section", undefined, "card"); card.append(node("h2", t("sms_settings")), node("p", t("sms_setup_help"), "notice"), node("p", t(data.sms_configured ? "sms_ready" : "sms_missing"), data.sms_configured ? "notice" : "warning"));
    const metrics = node("div", undefined, "metrics"); [["provider", data.provider || t("not_configured")], ["credentials_configured", data.credentials_configured ? t("activate") : t("not_configured")], ["sender_configured", data.sender_configured ? t("activate") : t("not_configured")], ["admin_phone", data.admin_phone || t("missing_phone")]].forEach(([name, value]) => metric(metrics, name, value)); card.append(metrics);
    if (data.can_configure) {
      card.append(action("configure", () => openForm("sms_settings", [field("provider", "select", false, [{ value: "twilio", label: "Twilio" }, { value: "webhook", label: "Webhook" }, { value: "", label: t("sms_disabled") }]), field("account_sid", "password"), field("auth_token", "password"), field("from_number", "tel"), field("admin_phone", "tel"), field("visit_reminder_minutes", "number")], { provider: data.provider, admin_phone: data.admin_phone, visit_reminder_minutes: data.visit_reminder_minutes }, d => { ["account_sid", "auth_token", "from_number"].forEach(k => { if (!d[k]) delete d[k]; }); d.admin_phone ||= null; return api("/notification-settings", { method: "PUT", body: d }); })));
      const test = action("send_test", () => openForm("send_test", [field("phone", "tel", true), field("confirm_send", "boolean", true)], { phone: data.admin_phone }, async d => { const result = await api("/notification-settings/test", { method: "POST", body: d }); return t(result.status === "unknown" ? "delivery_unknown" : result.status) + " · " + t("sms_test_notice"); })); test.disabled = !data.sms_configured; card.append(test);
    } else card.append(node("p", t("owner_settings"), "warning"));
    card.append(node("p", t("sms_auto_notice"), "warning"), node("p", t("sms_test_notice"), "notice")); $("content").replaceChildren(card);
  }
  $("language").onclick = async () => { language = language === "ar" ? "en" : "ar"; sessionStorage.setItem("hayah_care_language", language); translate(); if (actor) { $("role").textContent = t(actor.role); $("workspace-title").textContent = t(roleTitle()); try { await loadPatients(); await refreshView(); } catch (e) { error(e); } } };
  $("logout").onclick = signOut;
  $("close-editor").onclick = $("cancel-editor").onclick = () => $("editor").close();
  $("search-form").onsubmit = async e => { e.preventDefault(); try { await loadPatients(); if (view === "dashboard") await renderDashboard(); } catch (e) { error(e); } };
  $("add-patient").onclick = () => openForm("add_patient", patientFields, {}, async d => { d.identification ||= null; const created = await api("/patients", { method: "POST", body: d }); $("search").value = ""; await selectPatient(created.id); });
  $("accounts").onclick = () => manageAccounts().catch(error);
  $("sms-settings").onclick = () => messagingSettings().catch(error);
  $("home").onclick = () => renderDashboard().catch(error);
  $("refresh").onclick = async () => { try { await loadPatients(); await refreshView(); } catch (e) { error(e); } };
  $("notification-toggle").onclick = async () => { $("notifications").hidden = !$("notifications").hidden; try { await notifications(); } catch (e) { error(e); } };
  $("close-notifications").onclick = () => { $("notifications").hidden = true; };
  $("password-change").onclick = () => openForm("change_password", [field("current_password", "password", true), field("new_password", "password", true)], {}, async d => { await api("/auth/change-password", { method: "POST", body: d }); signOut(); });
  $("login-form").onsubmit = async e => {
    e.preventDefault();
    const b = e.submitter || e.target.querySelector('[type="submit"]');
    b.disabled = true; $("login-message").textContent = "";
    try {
      const formData = Object.fromEntries(new FormData(e.target));
      const data = isStaffView
        ? await api("/auth/staff-login", { method: "POST", form: formData })
        : await api("/auth/login", { method: "POST", form: formData });
      token = data.access_token;
      sessionStorage.setItem(key, token);
      await start();
      if (isAdmin()) sessionStorage.setItem("hayah_admin_token", token);
      e.target.reset();
    } catch (e) { error(e); } finally { b.disabled = false; }
  };
  const toggleRegBtn = $("toggle-register"), cancelRegBtn = $("cancel-register"), regFormEl = $("register-form");
  if (toggleRegBtn && regFormEl) {
    toggleRegBtn.onclick = () => { $("login-form").hidden = true; toggleRegBtn.hidden = true; regFormEl.hidden = false; $("login-message").textContent = ""; };
  }
  if (cancelRegBtn && regFormEl && toggleRegBtn) {
    cancelRegBtn.onclick = () => { regFormEl.hidden = true; $("login-form").hidden = false; toggleRegBtn.hidden = false; $("login-message").textContent = ""; };
  }
  if (regFormEl) {
    regFormEl.onsubmit = async e => {
      e.preventDefault();
      const b = e.submitter || e.target.querySelector('[type="submit"]');
      b.disabled = true; $("login-message").textContent = "";
      try {
        const raw = Object.fromEntries(new FormData(e.target));
        const body = { full_name: raw.full_name, phone: raw.phone, username: raw.username || null, email: raw.email || null, password: raw.password };
        const data = await api("/auth/register", { method: "POST", body });
        token = data.access_token;
        sessionStorage.setItem(key, token);
        regFormEl.hidden = true; $("login-form").hidden = false;
        e.target.reset();
        await start();
      } catch (e) { error(e); } finally { b.disabled = false; }
    };
  }
  const adminToken = sessionStorage.getItem("hayah_admin_token"); $("admin-session").hidden = !adminToken;
  $("admin-session").onclick = async () => { token = sessionStorage.getItem("hayah_admin_token"); if (!token) return; sessionStorage.setItem(key, token); await start().catch(error); };
  if (new URLSearchParams(location.search).get("admin") === "1" && adminToken) { token = adminToken; sessionStorage.setItem(key, token); }
  Object.assign(words, { unknown: ["غير معلوم", "Unknown"], delivery_unknown: ["نتيجة الإرسال غير مؤكدة", "Submission outcome uncertain"], sms_auto_notice: ["حفظ مزود فعّال يتيح إرسال الإشعارات تلقائيًا للأرقام المسجلة، وقد يشمل إشعارات معلقة ورسوم المزود. بيانات الاعتماد لا تُعرض بعد حفظها.", "Saving an enabled provider activates automatic notifications to saved numbers, including pending notifications and provider charges. Credentials are never displayed after saving."], recorded_only: ["الإجمالي مبني على القيم المسجلة فقط؛ الشرطة — تعني ساعة غير مسجلة وليست كمية صفرًا.", "Totals include recorded amounts only; — means an unrecorded hour, not zero."], credentials_configured: ["بيانات الاعتماد", "Credentials"], sender_configured: ["رقم الإرسال", "SMS sender"], diagnosis_approved_by: words.approved_by, diagnosis_approved_at: words.approved_at });
  Object.assign(words, {
    request_service:["طلب خدمة أو زيارة","Request a service or visit"], your_requests:["طلبات الحالة","Patient requests"], request_details:["التفاصيل","Details"], coordinate_appointment:["مراجعة وتنسيق الموعد","Review & coordinate"], upload_document:["رفع ملف أو نتيجة","Upload document or result"], private_upload_help:["PDF أو صورة JPG / PNG. مرجع الموافقة مطلوب؛ لا يُنشر الملف للعامة.","PDF or JPG / PNG image. Consent reference is required; files are not public."], no_documents:["لا توجد ملفات متاحة في هذا العرض","No documents available in this view"], patient_identification:["معرّف المريض","Patient identification"], latest_vitals:["آخر علامات حيوية متاحة","Latest available vital signs"], diagnosis_approved_by:["اعتمد التشخيص","Diagnosis approved by"], diagnosis_approved_at:["وقت اعتماد التشخيص","Diagnosis approval time"], recorded_only:["الإجماليات من الكميات المسجلة فقط. عدم التسجيل لا يعني أن كمية السوائل صفر.","Totals include recorded quantities only. An unrecorded hour is not a measured zero."], delivery_unknown:["نتيجة الإرسال غير مؤكدة — لا تُعاد تلقائيًا","Submission uncertain — not automatically retried"], sms_auto_notice:["تُرسل التنبيهات تلقائيًا للأحداث بعد تهيئة المزود. لا تتضمن الرسائل الخارجية معلومات طبية حساسة.","Event notifications send automatically once a provider is configured. External messages exclude sensitive medical information."], credentials_configured:["بيانات المزود","Provider credentials"], sender_configured:["رقم المُرسِل","SMS sender"], action:["الإجراء","Action"], resource:["السجل","Record"], actor_name:["المستخدم","User"], created_at:["التوقيت","Time"], before:["قبل التعديل","Before"], after:["بعد التعديل","After"], other:["آخر","Other"], home_service:["الخدمة المنزلية","Home service"], fluid_comparison:["مقارنة صافي السوائل بين الفترتين mL","Fluid net balance comparison · mL"], current_period:["الفترة المحددة","Selected period"], previous_period:["الفترة السابقة","Previous period"],
    username:["اسم المستخدم (Username)","Username"], username_or_email:["اسم المستخدم أو البريد الإلكتروني","Username or email"], triage:["نتيجة الفرز المبدئي","Preliminary triage"], dose_times_display:["مواعيد الجرعات", "Dose times"], family_welcome:["أهلًا بك في متابعة رعاية","Welcome to care updates for"], family_subtitle:["متابعة مطمئنة وواضحة · كل المعلومات المعتمدة في مكان واحد","Calm, clear updates · all approved care info in one place"], family_tab_home:["الرئيسية", "Home"], family_tab_roster:["جدول التمريض", "Nursing schedule"], family_tab_meds:["الأدوية الحالية", "Current medications"], family_tab_summary:["المتابعة اليومية", "Daily summary"], family_tab_reports:["التقارير المعتمدة", "Approved reports"], family_tab_visits:["طلب خدمة / زيارة", "Request a visit"], family_tab_docs:["التحاليل والملفات", "Results & files"], family_roster_title:["التمريض القادم واليوم", "Today & upcoming nurses"], family_roster_help:["مواعيد الورديات المنسّقة (12 ساعة لكل وردية)","Scheduled 12-hour nursing shifts"], family_fluid_title:["ملخص السوائل اليوم", "Today's fluid summary"], family_vitals_title:["متوسط العلامات الحيوية اليوم", "Today's average vital signs"],
    medical_file:["الملف الطبي","Medical file"], back_to_patients:["→ قائمة المرضى","← Patient list"], inline_vitals_title:["إضافة علامات حيوية جديدة","Add new vital signs"], save_vitals:["حفظ العلامات الحيوية","Save vital signs"], out_of_range:["خارج النطاق المحدد","Out of range"], out_of_range_banner:["تنبيه: توجد قراءات خارج الحدود المعتمدة","Alert: readings outside authorized thresholds"], monitoring_interval:["جدول القياس المعتمد","Authorized monitoring interval"],
    secure_workspace:["رعاية واضحة. متابعة متصلة.","Clear care. Connected follow-up."], public_site:["الموقع الرئيسي","Public website"], login_heading:["كل تفاصيل الرعاية، في مكان واحد.","Every care detail. One connected workspace."], login_intro:["ملف المريض، العلاجات، شيت التمريض والمتابعة اليومية — لكل شخص واجهته وصلاحياته.","Patient records, medications, nursing sheets and daily monitoring. A focused workspace for each role."], admin_login_help:["ملفات المرضى، التمريض، العلاجات والتقارير.","Manage patients, nurses, prescriptions and reports."], nurse_login_help:["وردية واضحة. جرعات مسجلة. تسليم موثّق.","A clear shift, recorded doses and documented handovers."], family_login_help:["متابعة الرعاية والتمريض والتقارير المعتمدة.","Follow care, nursing schedules and approved reports."], private_access:["دخول خاص وآمن","PRIVATE & SECURE ACCESS"], patient_family:["المريض / الأسرة","Patient / family"], privacy_note:["المعلومات الطبية خاصة. يظهر لك فقط ما تسمح به صلاحيات حسابك.","Medical information is private. Your permissions determine what you can see."], private_records:["سجلات خاصة · وصول حسب الصلاحية","Private records · Permission-based access"], care_workspace:["رعاية المرضى","PATIENT CARE"], cancel:["إلغاء","Cancel"], active_accounts:["حسابات نشطة","Active accounts"], admin_home_description:["إدارة الحالات، متابعة التمريض ومراجعة التقارير من مكان واحد.","Manage patients, follow nursing care and review submitted reports."], clinical_home_description:["حالاتك المسندة، ورديات التمريض وآخر التقارير.","Your assigned patients, nursing shifts and recent reports."], care_activity:["متابعة الرعاية","Care activity"], home_table_description:["افتح ملف المريض للوصول إلى العلاجات والمتابعة وشيت التمريض.","Open a patient record for medications, monitoring and nursing sheets."], patient_record:["ملف المريض","Patient record"], not_recorded:["غير مسجل","Not recorded"], report_type:["نوع التقرير","Report type"], awaiting_review:["بانتظار مراجعة الإدارة","Awaiting administration review"], no_reports:["لا توجد تقارير في هذا العرض","No reports in this view"], reports_empty_help:["تظهر التقارير بعد إرسال التمريض. عرض الأسرة يقتصر على التقارير المعتمدة.","Reports appear after nursing submission. Family views contain approved reports only."], no_shifts:["لا توجد ورديات مسجلة","No nursing shifts recorded"], roster_empty_help:["تضيف الإدارة التمريض المسند ومواعيد الورديات. مدة الوردية 12 ساعة.","Administration schedules assigned nurses. Each shift lasts 12 hours."], no_visits:["لا توجد طلبات زيارة","No visit requests"], visits_empty_help:["اطلب الخدمة من ملف المريض لتراجعها الإدارة وتنسق الموعد.","Request a service from the patient record for administration review and coordination."], additional_details:["تفاصيل تمريضية إضافية — اختياري","Additional nursing details — optional"], select_type:["اختر النوع","Choose a type"], submit_report:["إرسال التقرير للإدارة","Submit report to administration"], report_submitted_notice:["أُرسل التقرير للإدارة. يظهر للأسرة بعد الاعتماد حسب الصلاحيات.","Report submitted to administration. Family access follows approval and permissions."], patient_overview:["نظرة عامة على المريض","Patient overview"], medication_screen:["العلاجات وسجل الإعطاء","Medications & administration"], vital_averages:["ملخص العلامات الحيوية","Vital-sign summary"], overview_description:["ملخص الرعاية وآخر ما تم تسجيله في ملف المريض.","A care overview and the latest recorded information."], treatments_description:["الأوامر الطبية الموصوفة وجدول الجرعات وسجل الإعطاء.","Prescribed orders, scheduled doses and administration history."], vitals_description:["سجّل القياسات الفعلية وراجع آخر القراءات والمتوسطات.","Record actual measurements and review the latest readings and averages."], fluids_description:["سجّل الداخل والخارج كل ساعة، وراجع إجمالي فترة 24 ساعة والفرق بينهما.","Record hourly intake and output, then review 24-hour totals and the net balance."], reports_description:["الشيت اليومي وتسليم الوردية، مع المسجل والوقت وحالة الاعتماد.","Daily nursing sheets and shift handovers, with author, time and approval status."], roster_description:["مواعيد التمريض المسند والحضور والمغادرة. كل وردية 12 ساعة.","Assigned nursing shifts, attendance and departure. Each shift lasts 12 hours."], appointments_description:["طلبات خدمات منزلية وزيارات، تراجعها الإدارة قبل التأكيد.","Home services and visits, reviewed by administration before confirmation."], documents_description:["تقارير ونتائج خاصة، تُشارك مع الأسرة بعد اعتماد الإدارة.","Private reports and results, shared with family after administration approval."], profile_description:["البيانات والتاريخ المرضي والحالة الحالية التي تدخلها الإدارة.","Patient details, medical history and current condition entered by administration."], audit_description:["سجل الوصول والتعديلات والتصحيحات مع المسجل والتوقيت.","Access, changes and corrections with actor and timestamp."], blood_pressure:["ضغط الدم","Blood pressure"], daily_average:["متوسط الفترة المحددة","Selected-period average"], latest_recorded_vitals:["آخر القراءات المسجلة — الوقت ظاهر لكل قياس","LATEST RECORDED READINGS — timestamp shown per measurement"], medication_overview_help:["العلاجات الحالية كما أدخلتها الإدارة بوصفة معتمدة.","Current treatments entered from authorized prescriptions."], prescribed_orders:["علاجات موصوفة","Prescribed orders"], no_treatments:["لا توجد علاجات موصوفة في هذا العرض","No prescribed treatments in this view"], open_medication:["فتح سجل العلاجات","Open medications"], nursing_sheet:["شيت التمريض","Nursing sheets"], approved_reports_only:["تقارير معتمدة فقط، بحسب صلاحياتك.","Approved reports only, according to your permissions."], reports_overview_help:["آخر الشيتات اليومية وتسليم الوردية.","Latest daily sheets and shift handovers."], open_reports:["عرض الشيتات","View nursing sheets"], new_daily:["شيت يومي جديد","New daily sheet"], new_handover:["تسليم وردية جديد","New shift handover"], new_session:["تسجيل جلسة","Record session"], nursing_roster:["جدول التمريض","Nursing roster"], roster_overview_help:["من يتولى الرعاية ومتى تبدأ الوردية.","Who provides care and when the shift begins."], ongoing_shift:["وردية جارية","Ongoing shift"], next_shift:["وردية قادمة","Upcoming shift"], open_roster:["عرض جدول التمريض","View nursing roster"], daily_monitoring:["ملخص السوائل والمتابعة","Fluid & monitoring summary"], summary_period_help:["حدّد فترة 24 ساعة لعرض السوائل والمتوسطات.","Select a 24-hour reporting period for fluids and averages."], services_visits:["الخدمات والزيارات","Services & visits"], services_overview_help:["طلب خدمة أو زيارة ومتابعة تنسيقها.","Request a service or visit and follow its coordination."], service_list_summary:["زيارة طبيب، علاج طبيعي، سوائل حديد، قياس سكر، أنبوب تغذية، اختبار حساسية أو جهاز فاكيوم الجروح.","Doctor visits, physiotherapy, iron infusion, glucose measurement, feeding tubes, allergy testing or Wound VAC."], add_prescription:["إضافة علاج موصوف","Add prescription"], filter_doses:["تصفية الجرعات","Filter doses"], all_doses:["كل الجرعات","All doses"], show_schedule:["عرض جدول 24 ساعة","Show 24-hour schedule"], dose_action:["الإجراء","Action"], dose_options:["لم يُعطَ / تأخير","Not given / delayed"], no_matching_doses:["لا توجد جرعات تطابق العرض","No matching doses"], medication_empty_help:["راجع بداية الفترة والتصفية. لا تُسجل جرعات خارج الوصفة المعتمدة.","Check the reporting start and filter. Only prescribed doses are recorded."], authorized_orders_only:["العلاجات تُدخلها الإدارة بناءً على أوامر طبية معتمدة.","Administration enters treatments from authorized medical orders."], administration_history:["سجل إعطاء الجرعات المسجلة","Recorded dose administration history"], from_date:["من وقت","From"], to_date:["إلى وقت","Until"], invalid_range:["نهاية الفترة يجب أن تكون بعد بدايتها.","The reporting end must follow the start."], new_vital:["تسجيل علامات حيوية","Record vital signs"], show_period:["عرض الفترة","Show period"], select_reporting_period:["اختر فترة التقرير","Select the reporting period"], input_column:["Input · الداخل mL","Input · mL"], output_column:["Output · الخارج mL","Output · mL"], save_hour:["حفظ الساعة","Save hour"], recorded:["المسجل","Recorded"], enter_amount:["أدخل كمية واحدة على الأقل؛ الحقل الفارغ لا يعني صفرًا.","Enter at least one amount. A blank field is not zero."], measurement_history:["تفاصيل القياسات والتصحيح","Measurement details & corrections"], no_measurements:["لا توجد قياسات في الفترة المحددة","No measurements in this period"], add_shift:["إضافة وردية 12 ساعة","Add 12-hour shift"], shift_status:["حالة الوردية","Shift status"], actions:["الإجراءات","Actions"], iron_infusion:["محلول الحديد","Iron infusion"], random_glucose:["قياس سكر عشوائي","Random blood glucose"], medication:["اسم الدواء","Medication"], current_condition:["المرض / الحالة الحالية","Current illness / condition"], scheduled_times:["مواعيد الجرعات (مفصولة بفواصل)","Dose times (comma-separated)"]
  });
  translate(); if (token) start().catch(error); setInterval(() => { if (actor) notifications().catch(error); }, 30000);
})();
