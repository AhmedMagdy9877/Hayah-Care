"use strict";

window.HayahScheduleAdmin = function (ctx) {
  const { api, element, button, option, busy, notify, handleError, isManager, openRequest, labels } = ctx;
  const $ = (id) => document.getElementById(id);
  const today = () => HayahTime.input(new Date()).slice(0, 10);
  let selected = today(), staff = [], revision = 0;

  function shift(day, count) {
    const date = new Date(day + "T12:00:00Z");
    date.setUTCDate(date.getUTCDate() + count);
    return date.toISOString().slice(0, 10);
  }

  function weekStart(day) {
    const weekday = new Date(day + "T12:00:00Z").getUTCDay();
    return shift(day, -((weekday + 1) % 7));
  }

  function stamp(value) { return value ? HayahTime.input(value).replace("T", " ") : "غير محدد"; }

  function renderWeek() {
    const root = $("scheduleWeek"), first = weekStart(selected);
    root.replaceChildren();
    const days = ["السبت", "الأحد", "الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة"];
    days.forEach((label, i) => {
      const day = shift(first, i);
      const item = button(label + " " + day.slice(5), day === selected ? "primary" : "quiet", () => {
        selected = day; refresh();
      });
      if (day === selected) item.setAttribute("aria-current", "date");
      root.append(item);
    });
    $("scheduleDate").value = selected;
  }

  function visitRow(visit) {
    const row = element("article", "schedule-row");
    const fields = [
      ["الوقت", visit.starts_at ? stamp(visit.starts_at).slice(11) : "غير محدد"],
      ["الطاقم", visit.staff ? visit.staff.display_name : "غير مسند"],
      ["العميل", visit.customer_name], ["الخدمة", visit.service_title],
      ["المنطقة والعنوان", [visit.area_text, visit.address_details].filter(Boolean).join(" · ")],
      ["الحالة", labels[visit.status] || visit.status]
    ];
    fields.forEach(([label, value]) => {
      const cell = element("div", "schedule-cell");
      cell.append(element("small", "", label), element("span", "", value));
      row.append(cell);
    });
    row.append(button("فتح الطلب", "quiet", () => openRequest(visit.request_id)));
    return row;
  }

  async function refresh(preserve = false) {
    const current = ++revision, scroll = window.scrollY;
    const first = weekStart(selected);
    const params = new URLSearchParams({ date_from: first, date_to: shift(first, 6) });
    if ($("scheduleStaff").value) params.set("staff_id", $("scheduleStaff").value);
    if ($("scheduleStatus").value) params.set("status", $("scheduleStatus").value);
    if (!preserve) $("scheduleState").textContent = "جاري تحميل الجدول…";
    renderWeek();
    try {
      const data = await api("/admin/schedule/?" + params.toString());
      if (current !== revision) return;
      const visits = (data.days.find((d) => d.date === selected) || { visits: [] }).visits;
      $("scheduleVisits").replaceChildren(...visits.map(visitRow));
      $("scheduleUnassigned").replaceChildren(...data.unassigned.map(visitRow));
      $("scheduleState").textContent = visits.length ? "زيارات اليوم: " + visits.length : "لا توجد زيارات في هذا اليوم.";
      $("unassignedState").textContent = data.unassigned.length ? "" : "لا توجد طلبات غير مسندة.";
      if (preserve) window.scrollTo(0, scroll);
    } catch (error) {
      if (current !== revision) return;
      $("scheduleState").textContent = "تعذر تحميل الجدول. حاول التحديث.";
      if (!preserve) handleError(error);
    }
  }

  async function load() {
    try {
      staff = await api("/admin/staff/?active=true");
      const select = $("scheduleStaff"), keep = select.value;
      select.replaceChildren(); option(select, "", "كل الطاقم");
      staff.forEach((p) => option(select, String(p.id), p.display_name));
      select.value = keep;
    } catch (error) { handleError(error); }
    await refresh();
  }

  function assignment(request, root) {
    const section = element("section", "detail-section");
    section.append(element("h3", "", "إسناد وموعد"));
    if (request.preferred_staff) {
      section.append(element("p", "admin-note", "طلب العميل: " + request.preferred_staff.display_name));
    }
    const form = element("form", "detail-form");
    const staffLabel = element("label", "", "مقدم الخدمة"), select = element("select");
    option(select, "", "غير مسند"); staffLabel.append(select);
    const timeLabel = element("label", "", "الموعد بتوقيت القاهرة"), when = element("input");
    when.type = "datetime-local"; when.value = HayahTime.input(request.scheduled_at); timeLabel.append(when);
    const durationLabel = element("label", "", "المدة بالدقائق (اختياري)"), duration = element("input");
    duration.type = "number"; duration.min = "5"; duration.max = "1440";
    duration.value = request.duration_minutes == null ? "" : request.duration_minutes; durationLabel.append(duration);
    const conflict = element("div", "wide-field assignment-message");
    const overrideLabel = element("label", "wide-field staff-check", "السماح بالتجاوز");
    const override = element("input"); override.type = "checkbox"; overrideLabel.prepend(override);
    const reasonLabel = element("label", "wide-field", "سبب التجاوز"), reason = element("input");
    reason.maxLength = 500; reasonLabel.append(reason);
    overrideLabel.hidden = true; reasonLabel.hidden = true;
    const slots = element("div", "wide-field staff-choices");
    const free = button("عرض الأوقات المتاحة", "quiet", async () => {
      if (!select.value) { notify("اختر مقدم الخدمة أولًا.", "error"); return; }
      const day = when.value ? when.value.slice(0, 10) : today();
      slots.replaceChildren(element("p", "admin-muted", "جاري تحميل الأوقات…"));
      try {
        const times = await api("/admin/staff/" + select.value + "/free-slots/?date=" + day + "&service_id=" + request.service_id);
        slots.replaceChildren();
        if (!times.length) slots.append(element("p", "admin-muted", "لا توجد أوقات متاحة."));
        times.forEach((value) => slots.append(button(HayahTime.input(value).slice(11), "quiet", () => {
          when.value = HayahTime.input(value); slots.replaceChildren();
        })));
      } catch (error) { slots.replaceChildren(); handleError(error); }
    });
    const save = button("حفظ الإسناد والموعد", "primary", null, "submit");
    form.append(staffLabel, timeLabel, durationLabel, free, slots, conflict, overrideLabel, reasonLabel, save);
    section.append(form); root.append(section);
    api("/admin/staff/?active=true").then((people) => {
      people.forEach((p) => option(select, String(p.id), p.display_name));
      select.value = request.staff_id == null ? "" : String(request.staff_id);
    }).catch((error) => handleError(error, form));
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!form.reportValidity()) return;
      const scheduled = when.value ? HayahTime.fromInput(when.value) : null;
      if ((when.value && !scheduled) || (select.value && !scheduled)) {
        conflict.textContent = "حدد موعدًا صحيحًا بتوقيت القاهرة."; return;
      }
      if (override.checked && !reason.value.trim()) { conflict.textContent = "اكتب سبب التجاوز."; return; }
      const body = { staff_id: select.value ? Number(select.value) : null, scheduled_at: scheduled,
        duration_minutes: duration.value ? Number(duration.value) : null, override: override.checked,
        override_reason: override.checked ? reason.value.trim() : null };
      busy(save, true);
      try {
        await api("/admin/requests/" + request.id + "/assignment" + (override.checked ? "/override" : ""), {
          method: "PATCH", body
        });
        notify("تم حفظ الإسناد والموعد.", "success");
        await openRequest(request.id);
        await refresh(true);
      } catch (error) {
        if (error.status === 409) {
          const details = (error.body.conflicts || []).map((c) =>
            "طلب #" + c.request_id + " · " + stamp(c.starts_at) + " – " + stamp(c.ends_at));
          conflict.replaceChildren(element("p", "", error.message), ...details.map((s) => element("p", "", s)));
          if (isManager() && ["STAFF_CONFLICT", "STAFF_UNAVAILABLE"].includes(error.body.error)) {
            overrideLabel.hidden = false; reasonLabel.hidden = false;
          }
        } else handleError(error, form);
      } finally { busy(save, false); }
    });
  }

  $("schedulePrevious").addEventListener("click", () => { selected = shift(selected, -1); refresh(); });
  $("scheduleNext").addEventListener("click", () => { selected = shift(selected, 1); refresh(); });
  $("scheduleToday").addEventListener("click", () => { selected = today(); refresh(); });
  $("scheduleDate").addEventListener("change", (event) => { if (event.target.value) { selected = event.target.value; refresh(); } });
  $("scheduleStaff").addEventListener("change", () => refresh());
  $("scheduleStatus").addEventListener("change", () => refresh());
  $("scheduleRefresh").addEventListener("click", load);
  return { load, refresh, assignment };
};
