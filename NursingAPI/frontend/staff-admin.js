"use strict";

window.HayahStaffAdmin = function (ctx) {
  const { api, element, button, option, busy, notify, handleError } = ctx;
  const $ = (id) => document.getElementById(id);
  const kinds = { nurse: "تمريض", doctor: "طبيب", technician: "فني" };
  const list = $("staffList"), editor = $("staffEditor"), state = $("staffListState");

  function inputField(labelText, name, value, type, attrs) {
    const label = element("label", "", labelText);
    const input = element(type === "textarea" ? "textarea" : "input");
    if (type !== "textarea") input.type = type || "text";
    input.name = name; input.value = value == null ? "" : String(value);
    Object.entries(attrs || {}).forEach(([key, val]) => input.setAttribute(key, val));
    const error = element("span", "field-error");
    error.dataset.fieldError = name;
    label.append(input, error);
    return { label, input };
  }

  function checkbox(text, checked, value) {
    const label = element("label", "staff-check");
    const input = element("input");
    input.type = "checkbox"; input.checked = Boolean(checked);
    if (value != null) input.value = String(value);
    label.append(input, element("span", "", text));
    return { label, input };
  }

  function selectField(text, values, selected) {
    const label = element("label", "", text), select = element("select");
    values.forEach(([value, title]) => option(select, String(value), title));
    select.value = selected == null ? "" : String(selected);
    label.append(select);
    return { label, select };
  }

  async function load() {
    const params = new URLSearchParams();
    const form = new FormData($("staffFilterForm"));
    for (const [key, value] of form.entries()) if (value) params.set(key, value);
    state.textContent = "جاري تحميل الطاقم…";
    list.replaceChildren();
    try {
      const rows = await api("/admin/staff/?" + params.toString());
      state.textContent = rows.length ? "عدد الملفات: " + rows.length : "لا توجد ملفات مطابقة.";
      rows.forEach((person) => {
        const card = element("article", "entity-card");
        card.append(element("h3", "", person.display_name),
          element("p", "request-meta", [kinds[person.kind], person.specialty,
            person.is_active ? "نشط" : "موقوف", person.is_public ? "منشور" : "غير منشور"].filter(Boolean).join(" · ")),
          button("تعديل الملف", "quiet", () => open(person.id)));
        list.append(card);
      });
    } catch (error) { state.textContent = "تعذر تحميل الطاقم."; handleError(error); }
  }

  async function open(id) {
    editor.hidden = false;
    editor.replaceChildren(element("p", "screen-state", "جاري تحميل الملف…"));
    try {
      const person = id ? await api("/admin/staff/" + id) : {
        kind: "nurse", full_name: "", display_name: "", is_active: true,
        is_verified: false, is_public: false, consent_confirmed: false,
        credentials: [], service_ids: [], area_ids: [], availability: [], time_off: []
      };
      const refs = id ? await Promise.all([api("/admin/services/"), api("/admin/areas/")]) : [[], []];
      renderEditor(person, refs[0], refs[1]);
      editor.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (error) { editor.replaceChildren(element("p", "screen-state", "تعذر تحميل الملف.")); handleError(error); }
  }

  function renderEditor(person, services, areas) {
    editor.replaceChildren();
    const heading = element("div", "screen-heading");
    heading.append(element("h2", "", person.id ? "تعديل ملف الطاقم" : "إضافة ملف طاقم"),
      button("إغلاق", "quiet", () => { editor.hidden = true; editor.replaceChildren(); }));
    editor.append(heading);
    const form = element("form", "editor-panel");
    const grid = element("div", "editor-grid");
    const kind = selectField("نوع الخدمة", Object.entries(kinds), person.kind);
    kind.select.name = "kind"; grid.append(kind.label);
    const fields = [
      ["الاسم الكامل (للإدارة)", "full_name", "text", { required: "", minlength: "2", maxlength: "150" }],
      ["الاسم المعروض", "display_name", "text", { required: "", minlength: "2", maxlength: "150" }],
      ["التخصص", "specialty", "text", { maxlength: "150" }],
      ["سنوات الخبرة", "years_experience", "number", { min: "0", max: "60" }],
      ["رابط الصورة أو مسارها", "photo_url", "text", { maxlength: "500" }],
      ["هاتف داخلي للإدارة", "private_phone", "tel", {}],
      ["نبذة عامة", "bio_ar", "textarea", { maxlength: "1500" }]
    ];
    fields.forEach(([label, name, type, attrs]) => grid.append(inputField(label, name, person[name], type, attrs).label));
    const flags = {};
    [["is_active", "نشط"], ["is_verified", "تمت مراجعة المؤهلات"],
      ["consent_confirmed", "تم أخذ موافقة الشخص على نشر بياناته"],
      ["is_public", "إظهار الملف للزوار"]].forEach(([key, label]) => {
      const control = checkbox(label, person[key]); flags[key] = control.input; grid.append(control.label);
    });
    const save = button("حفظ الملف", "primary", null, "submit");
    form.append(grid, save);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!form.reportValidity()) return;
      const data = new FormData(form), body = { kind: data.get("kind") };
      fields.forEach(([, name]) => {
        const value = String(data.get(name) || "").trim();
        body[name] = name === "years_experience" ? (value === "" ? null : Number(value)) : (value || null);
      });
      Object.entries(flags).forEach(([key, input]) => { body[key] = input.checked; });
      busy(save, true);
      try {
        const result = await api(person.id ? "/admin/staff/" + person.id : "/admin/staff/", {
          method: person.id ? "PATCH" : "POST", body
        });
        notify("تم حفظ الملف.", "success"); await load(); await open(result.id);
      } catch (error) { handleError(error, form); }
      finally { busy(save, false); }
    });
    editor.append(form);
    if (!person.id) return;
    const preview = button("معاينة السيرة الذاتية العامة", "quiet", async () => {
      const dialog = $("staffPreviewDialog"), content = $("staffPreviewContent");
      content.replaceChildren(element("p", "", "جاري تحميل المعاينة…"));
      if (!dialog.open) dialog.showModal();
      try {
        const p = await api("/staff/" + person.id);
        content.replaceChildren(element("h2", "", p.display_name), element("p", "", p.specialty || ""),
          element("p", "", p.bio_ar || ""), ...p.credentials.map((c) =>
            element("p", "", [c.title, c.institution, c.year].filter(Boolean).join(" · "))));
      } catch (error) { content.replaceChildren(element("p", "", "الملف غير متاح للعرض العام حاليًا.")); }
    });
    editor.append(preview);
    credentialsEditor(person);
    linksEditor(person, "services", "الخدمات", services, person.service_ids, "title_ar");
    linksEditor(person, "areas", "المناطق", areas, person.area_ids, "name_ar");
    availabilityEditor(person);
    timeOffEditor(person);
  }

  function panel(title) {
    const root = element("section", "editor-panel");
    root.append(element("h3", "", title)); editor.append(root); return root;
  }

  function credentialsEditor(person) {
    const root = panel("المؤهلات"), rows = element("div", "staff-editor-rows");
    function add(item) {
      const row = element("div", "staff-edit-row");
      const title = inputField("المؤهل", "title", item.title, "text", { required: "" });
      const institution = inputField("الجهة", "institution", item.institution, "text");
      const year = inputField("السنة", "year", item.year, "number", { min: "1950", max: "2100" });
      row.append(title.label, institution.label, year.label, button("إزالة", "quiet", () => row.remove()));
      rows.append(row);
    }
    person.credentials.forEach(add);
    const save = button("حفظ المؤهلات", "primary", async () => {
      const items = Array.from(rows.children).map((row, index) => {
        const values = Object.fromEntries(Array.from(row.querySelectorAll("input")).map((i) => [i.name, i.value.trim()]));
        return { title: values.title, institution: values.institution || null,
          year: values.year ? Number(values.year) : null, sort_order: index };
      });
      busy(save, true);
      try { await api("/admin/staff/" + person.id + "/credentials", { method: "PUT", body: items }); notify("تم حفظ المؤهلات.", "success"); }
      catch (error) { handleError(error, root); } finally { busy(save, false); }
    });
    root.append(rows, button("إضافة مؤهل", "quiet", () => add({})), save);
  }

  function linksEditor(person, kind, title, rows, selected, titleKey) {
    const root = panel(title), grid = element("div", "staff-check-grid");
    const controls = rows.map((row) => {
      const c = checkbox(row[titleKey], selected.includes(row.id), row.id);
      grid.append(c.label); return c.input;
    });
    const save = button("حفظ " + title, "primary", async () => {
      const ids = controls.filter((i) => i.checked).map((i) => Number(i.value));
      busy(save, true);
      try { await api("/admin/staff/" + person.id + "/" + kind, { method: "PUT", body: ids }); notify("تم الحفظ.", "success"); }
      catch (error) { handleError(error, root); } finally { busy(save, false); }
    });
    if (!rows.length) grid.append(element("p", "admin-muted", "لا توجد عناصر بعد."));
    root.append(grid, save);
  }

  function availabilityEditor(person) {
    const root = panel("التوفر الأسبوعي بتوقيت القاهرة"), rows = element("div", "staff-editor-rows");
    const days = [[6, "السبت"], [7, "الأحد"], [1, "الاثنين"], [2, "الثلاثاء"], [3, "الأربعاء"], [4, "الخميس"], [5, "الجمعة"]];
    function add(item) {
      const row = element("div", "staff-edit-row");
      const day = selectField("اليوم", days, item.weekday || 6);
      const start = inputField("من", "start_time", item.start_time, "time");
      const end = inputField("إلى", "end_time", item.end_time, "time");
      row.append(day.label, start.label, end.label, button("إزالة", "quiet", () => row.remove()));
      row.readSlot = () => ({ weekday: Number(day.select.value), start_time: start.input.value, end_time: end.input.value });
      rows.append(row);
    }
    person.availability.forEach(add);
    const save = button("حفظ التوفر", "primary", async () => {
      const slots = Array.from(rows.children).map((row) => row.readSlot());
      busy(save, true);
      try { await api("/admin/staff/" + person.id + "/availability", { method: "PUT", body: slots }); notify("تم حفظ التوفر.", "success"); }
      catch (error) { handleError(error, root); } finally { busy(save, false); }
    });
    root.append(rows, button("إضافة فترة", "quiet", () => add({})), save);
  }

  function timeOffEditor(person) {
    const root = panel("فترات الغياب"), rows = element("div", "staff-editor-rows");
    person.time_off.forEach((item) => {
      const row = element("div", "staff-edit-row");
      row.append(element("p", "", [HayahTime.input(item.starts_at), HayahTime.input(item.ends_at), item.reason].filter(Boolean).join(" · ")),
        button("حذف", "quiet", async () => {
          if (!window.confirm("هل تريد حذف فترة الغياب؟")) return;
          try { await api("/admin/staff/" + person.id + "/time-off/" + item.id, { method: "DELETE" }); await open(person.id); }
          catch (error) { handleError(error, root); }
        }));
      rows.append(row);
    });
    const form = element("form", "staff-edit-row");
    const start = inputField("من", "starts_at", "", "datetime-local", { required: "" });
    const end = inputField("إلى", "ends_at", "", "datetime-local", { required: "" });
    const reason = inputField("السبب (اختياري)", "reason", "", "text", { maxlength: "500" });
    const save = button("إضافة غياب", "primary", null, "submit");
    form.append(start.label, end.label, reason.label, save);
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const starts = HayahTime.fromInput(start.input.value), ends = HayahTime.fromInput(end.input.value);
      if (!starts || !ends) { notify("راجع الوقت بتوقيت القاهرة.", "error"); return; }
      busy(save, true);
      try {
        await api("/admin/staff/" + person.id + "/time-off", { method: "POST", body: {
          starts_at: starts, ends_at: ends, reason: reason.input.value.trim() || null
        } });
        await open(person.id);
      } catch (error) { handleError(error, form); } finally { busy(save, false); }
    });
    root.append(rows, form);
  }

  $("staffFilterForm").addEventListener("submit", (event) => { event.preventDefault(); load(); });
  $("addStaff").addEventListener("click", () => open(null));
  $("closeStaffPreview").addEventListener("click", () => $("staffPreviewDialog").close());
  return { load };
};
