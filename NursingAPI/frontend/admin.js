/* Arabic, no-dependency admin dashboard. API values are rendered with DOM
   nodes and textContent only. The bearer token lives in sessionStorage. */
"use strict";

(function () {
  const CFG = Object.assign(
    { API_BASE_URL: "http://127.0.0.1:8000" },
    window.APP_CONFIG || {}
  );
  const API = String(CFG.API_BASE_URL).replace(/\/+$/, "") + "/api/v1";
  const TOKEN_KEY = "hayah_admin_token";
  const transitions = {
    new: ["contacted", "confirmed", "cancelled", "rejected"],
    contacted: ["confirmed", "cancelled", "rejected"],
    confirmed: ["in_progress", "completed", "cancelled"],
    in_progress: ["completed", "cancelled"],
    completed: [], cancelled: [], rejected: []
  };
  const labels = {
    new: "جديد", contacted: "تم التواصل", confirmed: "مؤكد",
    in_progress: "جاري التنفيذ", completed: "مكتمل",
    cancelled: "ملغي", rejected: "مرفوض",
    owner: "مالك", admin: "مدير", staff: "موظف",
    morning: "صباحًا", noon: "ظهرًا", evening: "مساءً", flexible: "حسب التوفر",
    visit: "للزيارة", shift: "لكل وردية", day: "لليوم",
    cash: "💵 كاش", online: "💳 أونلاين",
    unpaid: "غير مدفوع", pending_verification: "بانتظار التأكيد", paid: "مدفوع", refunded: "مرتجع"
  };
  const state = {
    token: sessionStorage.getItem(TOKEN_KEY), user: null, screen: "requests",
    page: 1, pageSize: 20,
    filters: { status: "", service_id: "", search: "", date_from: "", date_to: "", sort_by: "created_at", order: "desc" },
    requestStats: null, requestPage: null, services: [], areas: [], site: null,
    team: [], categories: [], catalogAreas: [], openRequestId: null, refreshing: false, scrollY: 0,
    trustItems: [], steps: []
  };
  const $ = (id) => document.getElementById(id);

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function button(text, className, handler, type) {
    const node = element("button", "admin-button " + (className || "quiet"), text);
    node.type = type || "button";
    node.addEventListener("click", handler);
    return node;
  }

  function option(select, value, text) {
    const item = element("option", "", text);
    item.value = value;
    select.append(item);
    return item;
  }

  class HttpError extends Error {
    constructor(status, body) {
      super((body && body.message) || "تعذر إتمام الطلب");
      this.status = status;
      this.body = body || {};
    }
  }

  function expireSession() {
    state.token = null;
    state.user = null;
    sessionStorage.removeItem(TOKEN_KEY);
    $("dashboard").hidden = true;
    $("loginPanel").hidden = false;
    $("logoutButton").hidden = true;
    $("adminNav").hidden = true;
    $("loginMessage").textContent = "انتهت الجلسة. سجّل الدخول مرة أخرى.";
    if ($("requestDialog").open) $("requestDialog").close();
  }

  async function api(path, options) {
    const opts = options || {};
    const headers = new Headers({ Accept: "application/json" });
    if (state.token && opts.auth !== false) headers.set("Authorization", "Bearer " + state.token);
    let body;
    if (opts.form) {
      headers.set("Content-Type", "application/x-www-form-urlencoded;charset=UTF-8");
      body = new URLSearchParams(opts.form);
    } else if (opts.body !== undefined) {
      headers.set("Content-Type", "application/json");
      body = JSON.stringify(opts.body);
    }

    let response;
    try {
      response = await fetch(API + path, { method: opts.method || "GET", headers, body });
    } catch (error) {
      throw new HttpError(0, { message: "تعذر الاتصال بالخادم. تحقق من تشغيل الـ API." });
    }

    let data = null;
    if (response.status !== 204) {
      try { data = await response.json(); } catch (error) { data = null; }
    }
    if (!response.ok) {
      if (response.status === 401 && state.token) expireSession();
      throw new HttpError(response.status, data);
    }
    return data;
  }

  function clearFieldErrors(container) {
    if (!container) return;
    container.querySelectorAll("[data-field-error]").forEach((node) => { node.textContent = ""; });
  }

  function showFieldErrors(container, fields) {
    let shown = false;
    for (const [name, message] of Object.entries(fields || {})) {
      const target = Array.from(container.querySelectorAll("[data-field-error]"))
        .find((node) => node.dataset.fieldError === name);
      if (target) {
        target.textContent = message;
        shown = true;
      }
    }
    return shown;
  }

  let messageTimer = null;
  function notify(text, kind) {
    const node = $("globalMessage");
    node.textContent = text || "";
    node.dataset.kind = kind || "info";
    if (messageTimer) window.clearTimeout(messageTimer);
    if (text) messageTimer = window.setTimeout(() => { node.textContent = ""; }, 6000);
  }

  function handleError(error, form) {
    clearFieldErrors(form);
    const body = error && error.body ? error.body : {};
    if (error && error.status === 401) {
      if (body.error === "INVALID_CREDENTIALS") {
        $("loginMessage").textContent = "البريد الإلكتروني أو كلمة المرور غير صحيحة.";
      } else if (!state.token && !$("loginPanel").hidden && !$("loginMessage").textContent) {
        $("loginMessage").textContent = "انتهت الجلسة. سجّل الدخول مرة أخرى.";
      }
      return;
    }
    if (error && error.status === 403) {
      notify("ليس لديك صلاحية لتنفيذ هذا الإجراء.", "error");
      return;
    }
    if (error && error.status === 422) {
      const shown = form && showFieldErrors(form, body.fields);
      notify(shown ? "راجع الحقول المحددة." : (body.message || "راجع البيانات المدخلة."), "error");
      return;
    }
    if (error && error.status === 429) {
      const seconds = Number(body.retry_after_seconds || 0);
      const wait = seconds ? ` حاول بعد ${seconds} ثانية.` : " حاول لاحقًا.";
      const text = "طلبات كثيرة." + wait;
      if (form === $("loginForm")) $("loginMessage").textContent = text;
      else notify(text, "error");
      return;
    }
    notify((body && body.message) || (error && error.message) || "حدث خطأ غير متوقع.", "error");
  }

  function busy(buttonNode, busy, busyText) {
    if (!buttonNode) return;
    if (busy) {
      buttonNode.dataset.originalText = buttonNode.textContent;
      buttonNode.textContent = busyText || "جارٍ الحفظ…";
      buttonNode.disabled = true;
    } else {
      buttonNode.textContent = buttonNode.dataset.originalText || buttonNode.textContent;
      buttonNode.disabled = false;
      delete buttonNode.dataset.originalText;
    }
  }

  function isManager() {
    return state.user && ["owner", "admin"].includes(state.user.role);
  }

  function showScreen(name) {
    if (["services", "areas", "site", "staffDirectory"].includes(name) && !isManager()) {
      notify("هذا القسم متاح للمالك والمدير فقط.", "error");
      return;
    }
    state.screen = name;
    document.querySelectorAll(".admin-screen").forEach((screen) => {
      screen.hidden = screen.id !== "screen-" + name;
    });
    document.querySelectorAll(".nav-button").forEach((nav) => {
      nav.classList.toggle("active", nav.dataset.screen === name);
    });
    if (name === "requests") refreshDashboard();
    if (name === "users") loadUsers();
    if (name === "services") loadServices();
    if (name === "staffDirectory") staffAdmin.load();
    if (name === "schedule") scheduleAdmin.load();
    if (name === "areas") loadAreas();
    if (name === "site") loadSite();
  }

  function displayDashboard(user) {
    state.user = user;
    $("loginPanel").hidden = true;
    $("dashboard").hidden = false;
    $("adminNav").hidden = false;
    $("logoutButton").hidden = false;
    $("accountLabel").textContent = `${user.full_name} · ${labels[user.role] || user.role} · ${user.email}`;
    document.querySelectorAll(".manager-only").forEach((node) => { node.hidden = !isManager(); });
    state.screen = "requests";
    document.querySelectorAll(".admin-screen").forEach((screen) => {
      screen.hidden = screen.id !== "screen-requests";
    });
    document.querySelectorAll(".nav-button").forEach((nav) => {
      nav.classList.toggle("active", nav.dataset.screen === "requests");
    });
    loadReferenceData();
  }

  async function loadReferenceData() {
    try {
      const [services, users] = await Promise.all([
        api("/services/"),
        api("/admin/users/")
      ]);
      state.services = services;
      state.team = users;
      const statusSelect = document.querySelector("#requestFilters [name='status']");
      const selectedStatus = statusSelect.value;
      statusSelect.replaceChildren();
      option(statusSelect, "", "كل الحالات");
      ["new", "contacted", "confirmed", "in_progress", "completed", "cancelled", "rejected"]
        .forEach((status) => option(statusSelect, status, labels[status]));
      statusSelect.value = selectedStatus;
      const serviceSelect = document.querySelector("#requestFilters [name='service_id']");
      const selected = serviceSelect.value;
      serviceSelect.replaceChildren();
      option(serviceSelect, "", "كل الخدمات");
      services.forEach((service) => option(serviceSelect, String(service.id), service.title_ar));
      serviceSelect.value = selected;
      if (isManager()) loadServices();
      refreshDashboard();
    } catch (error) {
      handleError(error);
    }
  }

  $("loginForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    clearFieldErrors(form);
    $("loginMessage").textContent = "";
    if (!form.reportValidity()) return;
    const submit = form.querySelector("button[type='submit']");
    busy(submit, true, "جارٍ التحقق…");
    let loginCompleted = false;
    try {
      const data = new FormData(form);
      const tokenData = await api("/auth/login", {
        method: "POST", auth: false,
        form: { username: data.get("username"), password: data.get("password") }
      });
      loginCompleted = true;
      state.token = tokenData.access_token;
      sessionStorage.setItem(TOKEN_KEY, state.token);
      const user = await api("/auth/me");
      form.reset();
      displayDashboard(user);
    } catch (error) {
      if (error.status === 401 && !loginCompleted && error.body.error === "INVALID_CREDENTIALS") {
        $("loginMessage").textContent = "البريد الإلكتروني أو كلمة المرور غير صحيحة.";
      } else {
        handleError(error, form);
      }
    } finally {
      busy(submit, false);
    }
  });

  $("logoutButton").addEventListener("click", () => {
    if (!window.confirm("هل تريد تسجيل الخروج من لوحة الإدارة؟")) return;
    expireSession();
    $("loginMessage").textContent = "تم تسجيل الخروج.";
  });

  $("adminNav").addEventListener("click", (event) => {
    const nav = event.target.closest("[data-screen]");
    if (nav) showScreen(nav.dataset.screen);
  });

  function fillRequestFilters() {
    const form = $("requestFilters");
    for (const [key, value] of Object.entries(state.filters)) {
      if (form.elements[key]) form.elements[key].value = value;
    }
  }

  $("requestFilters").addEventListener("submit", (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    for (const key of Object.keys(state.filters)) state.filters[key] = form.elements[key].value;
    state.page = 1;
    refreshDashboard();
  });

  $("clearFilters").addEventListener("click", () => {
    state.filters = { status: "", service_id: "", search: "", date_from: "", date_to: "", sort_by: "created_at", order: "desc" };
    state.page = 1;
    fillRequestFilters();
    refreshDashboard();
  });

  $("refreshButton").addEventListener("click", () => refreshDashboard());
  $("previousPage").addEventListener("click", () => {
    if (state.page > 1) { state.page -= 1; loadRequests(); }
  });
  $("nextPage").addEventListener("click", () => {
    const pages = state.requestPage ? state.requestPage.total_pages : 1;
    if (state.page < pages) { state.page += 1; loadRequests(); }
  });

  function applyQuickStatus(statusValue) {
    state.filters.status = statusValue;
    state.page = 1;
    fillRequestFilters();
    syncQuickStatusUI();
    refreshDashboard();
  }

  function syncQuickStatusUI() {
    const current = state.filters.status || "";
    document.querySelectorAll("#quickStatusBar [data-quick-status]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.quickStatus === current);
    });
    document.querySelectorAll("#statsCards [data-filter-status]").forEach((card) => {
      card.classList.toggle("active", card.dataset.filterStatus === current);
    });
  }

  const quickBar = $("quickStatusBar");
  if (quickBar) {
    quickBar.addEventListener("click", (event) => {
      const btn = event.target.closest("[data-quick-status]");
      if (btn) applyQuickStatus(btn.dataset.quickStatus);
    });
  }
  const statsWrap = $("statsCards");
  if (statsWrap) {
    statsWrap.addEventListener("click", (event) => {
      const card = event.target.closest("[data-filter-status]");
      if (card) applyQuickStatus(card.dataset.filterStatus);
    });
  }

  const exportBtn = $("exportCsvButton");
  if (exportBtn) {
    exportBtn.addEventListener("click", async () => {
      busy(exportBtn, true, "جاري التصدير…");
      try {
        const params = new URLSearchParams({ page: "1", page_size: "100" });
        for (const [key, value] of Object.entries(state.filters)) if (value) params.set(key, value);
        const data = await api("/admin/requests/?" + params.toString());
        const headers = ["رقم الطلب", "الاسم", "الهاتف", "الخدمة", "المنطقة", "اليوم المفضل", "طريقة الدفع", "حالة الدفع", "الحالة", "تاريخ الطلب"];
        const esc = (v) => `"${String(v == null ? "" : v).replace(/"/g, '""')}"`;
        const rows = (data.items || []).map((r) => [
          r.id,
          r.requester_name || (r.customer && r.customer.full_name) || "",
          (r.customer && r.customer.phone) || "",
          r.service_title_snapshot || "",
          r.area_text || "",
          r.preferred_date || "",
          r.payment_method === "online" ? "أونلاين" : "كاش",
          labels[r.payment_status] || r.payment_status || "غير مدفوع",
          labels[r.status] || r.status,
          formatDate(r.created_at, false)
        ].map(esc).join(","));
        const csv = "\uFEFF" + [headers.map(esc).join(","), ...rows].join("\r\n");
        const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `hayah-care-requests-${new Date().toISOString().slice(0, 10)}.csv`;
        document.body.append(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
        notify(`تم تصدير ${rows.length} طلب.`, "success");
      } catch (error) {
        handleError(error);
      } finally {
        busy(exportBtn, false);
      }
    });
  }

  let lastNewCount = null;
  function playNewRequestChime() {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = 660;
      gain.gain.value = 0.06;
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.18);
    } catch {}
  }

  async function refreshDashboard() {
    if (!state.token || !state.user || state.refreshing) return;
    state.refreshing = true;
    const oldScroll = window.scrollY;
    try {
      await Promise.all([loadStats(), loadRequests(true)]);
    } finally {
      state.refreshing = false;
      window.requestAnimationFrame(() => window.scrollTo(0, oldScroll));
    }
  }

  async function loadStats() {
    try {
      const stats = await api("/admin/requests/stats");
      state.requestStats = stats;
      const newCount = stats.by_status.new || 0;
      const cancelledTotal = (stats.by_status.cancelled || 0) + (stats.by_status.rejected || 0);
      $("statTotal").textContent = stats.total;
      $("statNew").textContent = newCount;
      $("statContacted").textContent = stats.by_status.contacted || 0;
      $("statConfirmed").textContent = stats.by_status.confirmed || 0;
      if ($("statCompleted")) $("statCompleted").textContent = stats.by_status.completed || 0;
      if ($("statCancelled")) $("statCancelled").textContent = cancelledTotal;
      const badge = $("navNewBadge");
      if (badge) {
        badge.textContent = String(newCount);
        badge.hidden = newCount <= 0;
      }
      if (lastNewCount !== null && newCount > lastNewCount) {
        notify(`وصل ${newCount - lastNewCount} طلب جديد!`, "success");
        playNewRequestChime();
      }
      lastNewCount = newCount;
      syncQuickStatusUI();
      document.title = newCount
        ? `(${newCount}) طلبات جديدة — لوحة التحكم`
        : "لوحة إدارة حياة كير";
    } catch (error) { handleError(error); }
  }

  async function loadRequests(quiet) {
    const list = $("requestList");
    const status = $("requestState");
    if (!quiet) {
      status.textContent = "جاري تحميل الطلبات…";
      list.replaceChildren();
    }
    const params = new URLSearchParams({ page: String(state.page), page_size: String(state.pageSize) });
    for (const [key, value] of Object.entries(state.filters)) if (value) params.set(key, value);
    try {
      const data = await api("/admin/requests/?" + params.toString());
      state.requestPage = data;
      renderRequests(data);
    } catch (error) {
      if (!quiet) status.textContent = "تعذر تحميل الطلبات.";
      handleError(error);
    }
  }

  function renderRequests(data) {
    const list = $("requestList");
    const status = $("requestState");
    list.replaceChildren();
    status.textContent = data.total ? `عدد الطلبات: ${data.total}` : "لا توجد طلبات تطابق البحث.";
    $("pageLabel").textContent = `صفحة ${data.page} من ${Math.max(data.total_pages, 1)}`;
    $("previousPage").disabled = data.page <= 1;
    $("nextPage").disabled = data.page >= data.total_pages;
    if (!data.items.length) return;
    data.items.forEach((request) => list.append(renderRequestCard(request)));
  }

  function statusPill(status) {
    return element("span", `status-pill status-${status}`, labels[status] || status);
  }

  function formatDate(value, dateOnly) {
    if (!value) return "غير محدد";
    const date = new Date(dateOnly ? value + "T12:00:00" : value);
    if (Number.isNaN(date.getTime())) return value;
    return new Intl.DateTimeFormat("ar-EG", dateOnly
      ? { year: "numeric", month: "short", day: "numeric" }
      : { year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }
    ).format(date);
  }

  function renderRequestCard(request) {
    const card = element("article", `request-card is-${request.status}`);
    const content = element("div", "");
    const title = element("h3", "");
    title.append(
      element("span", "card-id", `#${request.id}`),
      document.createTextNode(request.service_title_snapshot || "طلب خدمة")
    );
    const meta = element("div", "request-meta");
    meta.append(
      element("span", "", request.requester_name || request.customer.full_name),
      element("span", "", request.customer.phone),
      element("span", "", request.area_text),
      element("span", `pay-chip pay-${request.payment_method || "cash"}`, `${labels[request.payment_method || "cash"]} · ${labels[request.payment_status || "unpaid"]}`),
      element("span", "", formatDate(request.created_at, false))
    );
    content.append(title, meta);
    const { local, waNumber } = normalizePhones(request.customer.phone);
    const actions = element("div", "request-actions");
    actions.append(statusPill(request.status));
    const telBtn = element("a", "admin-button quiet mini-btn", "اتصال");
    telBtn.href = "tel:" + local;
    const waBtn = element("a", "admin-button mini-btn wa", "واتساب");
    waBtn.href = "https://wa.me/" + waNumber + "?text=" + encodeURIComponent(buildCustomerMessage(request));
    waBtn.target = "_blank";
    waBtn.rel = "noopener noreferrer";
    const open = button("التفاصيل", "primary mini-btn", () => openRequest(request.id));
    actions.append(telBtn, waBtn, open);
    card.append(content, actions);
    return card;
  }

  async function openRequest(id) {
    state.openRequestId = id;
    try {
      const request = await api(`/admin/requests/${id}`);
      renderRequestDetail(request);
      if (!$("requestDialog").open) $("requestDialog").showModal();
    } catch (error) { handleError(error); }
  }

  function detailRow(label, value) {
    const row = element("div", "detail-row");
    row.append(element("strong", "", label), element("span", "", value || "—"));
    return row;
  }

  function normalizePhones(phone) {
    const digits = String(phone || "").replace(/\D/g, "");
    const local = digits.startsWith("20") ? "0" + digits.slice(2) : digits;
    const waNumber = digits.startsWith("20") ? digits : (digits.startsWith("0") ? "20" + digits.slice(1) : "20" + digits);
    return { local, waNumber, e164: "+" + waNumber };
  }

  function phoneLinks(phone) {
    const { local, waNumber } = normalizePhones(phone);
    const container = element("div", "detail-row");
    container.append(element("strong", "", "الهاتف"));
    const links = element("span", "detail-links");
    const tel = element("a", "", local || "اتصال");
    tel.href = "tel:" + local;
    const whatsapp = element("a", "", " واتساب");
    whatsapp.href = "https://wa.me/" + waNumber;
    whatsapp.target = "_blank";
    whatsapp.rel = "noopener noreferrer";
    links.append(tel, whatsapp);
    container.append(links);
    return container;
  }

  function buildCustomerMessage(request) {
    const statusLabel = labels[request.status] || request.status;
    const lines = ["مرحبًا " + (request.requester_name || "عميلنا العزيز") + "،"];
    if (request.status === "confirmed") {
      lines.push(`تم تأكيد طلبك رقم #${request.id} من حياة كير ✅`);
    } else if (request.status === "cancelled") {
      lines.push(`نعتذر، تم إلغاء طلبك رقم #${request.id} من حياة كير.`);
    } else if (request.status === "completed") {
      lines.push(`شكرًا لاختيارك حياة كير! تم إتمام طلبك رقم #${request.id}. نتمنى لكم دوام الصحة.`);
    } else {
      lines.push(`تحديث بخصوص طلبك رقم #${request.id} من حياة كير (الحالة: ${statusLabel}).`);
    }
    lines.push(`الخدمة: ${request.service_title_snapshot}`);
    if (request.staff_member && request.staff_member.display_name) {
      lines.push(`مقدم الخدمة: ${request.staff_member.display_name}`);
    }
    if (request.scheduled_at) {
      lines.push(`الموعد (بتوقيت القاهرة): ${formatDate(request.scheduled_at, false)}`);
    } else if (request.preferred_date) {
      lines.push(`اليوم المفضل: ${formatDate(request.preferred_date, true)}`);
    }
    const addr = [request.area_text, request.address_details].filter(Boolean).join(" — ");
    if (addr) lines.push(`العنوان: ${addr}`);
    if (request.final_price != null) {
      lines.push(`السعر النهائي: ${request.final_price} جنيه`);
    } else if (request.price_amount_snapshot != null) {
      lines.push(`السعر: ${request.price_amount_snapshot} ${labels[request.price_unit_snapshot] || ""}`.trim());
    }
    const pm = request.payment_method === "online" ? "دفع إلكتروني (أونلاين)" : "كاش عند الزيارة";
    const ps = labels[request.payment_status] || "غير مدفوع";
    lines.push(`طريقة الدفع: ${pm} (${ps})`);
    lines.push("لأي تعديل أو استفسار يسعدنا تواصلك معنا.");
    return lines.join("\n");
  }

  function renderCustomerNotifySection(request) {
    const { waNumber } = normalizePhones(request.customer.phone);
    const message = buildCustomerMessage(request);
    const section = element("section", "detail-section");
    section.append(element("h3", "", "إرسال إشعار للعميل (واتساب / SMS تلقائي)"));
    const hint = element("p", "admin-muted", "زر SMS يرسل الرسالة مباشرة من الخادم عبر بوابة SMS (بدون فتح نافذة تطبيقات ويندوز). إذا لم تُضبط بوابة SMS بعد، استخدم زر واتساب الجاهز.");
    const preview = element("textarea", "");
    preview.rows = 4;
    preview.value = message;
    preview.style.width = "100%";
    preview.style.margin = "8px 0 10px";
    const statusMsg = element("p", "admin-muted", "");
    statusMsg.style.margin = "6px 0 0";
    const actions = element("div", "detail-links");
    actions.style.display = "flex";
    actions.style.flexWrap = "wrap";
    actions.style.gap = "8px";
    const waLink = element("a", "admin-button primary", "إرسال واتساب للعميل");
    waLink.href = "https://wa.me/" + waNumber + "?text=" + encodeURIComponent(message);
    waLink.target = "_blank";
    waLink.rel = "noopener noreferrer";
    waLink.style.textDecoration = "none";
    preview.addEventListener("input", () => {
      waLink.href = "https://wa.me/" + waNumber + "?text=" + encodeURIComponent(preview.value);
    });
    const smsBtn = button("إرسال SMS تلقائي", "quiet", async () => {
      const bodyText = preview.value.trim();
      if (bodyText.length < 5) {
        statusMsg.textContent = "اكتب رسالة من 5 أحرف على الأقل.";
        return;
      }
      busy(smsBtn, true, "جارٍ الإرسال…");
      statusMsg.textContent = "";
      try {
        const res = await api(`/admin/requests/${request.id}/send-sms`, {
          method: "POST",
          body: { message: bodyText }
        });
        statusMsg.textContent = `تم إرسال رسالة SMS تلقائيًا عبر (${res.provider}).`;
        notify("تم إرسال رسالة SMS للعميل.", "success");
      } catch (error) {
        statusMsg.textContent = error.message || "تعذر إرسال SMS. تأكد من تفعيل بوابة SMS في .env.";
        notify(statusMsg.textContent, "error");
      } finally {
        busy(smsBtn, false);
      }
    });
    const copyBtn = button("نسخ الرسالة", "quiet", async () => {
      try {
        await navigator.clipboard.writeText(preview.value);
        notify("تم نسخ الرسالة.", "success");
      } catch {
        preview.select();
        notify("حدد الرسالة وانسخها يدويًا.", "error");
      }
    });
    actions.append(waLink, smsBtn, copyBtn);
    section.append(hint, preview, actions, statusMsg);
    return section;
  }

  function setOptions(select, items, selected, placeholder) {
    select.replaceChildren();
    if (placeholder) option(select, "", placeholder);
    items.forEach((item) => option(select, String(item.value), item.text));
    select.value = selected == null ? "" : String(selected);
  }

  function toLocalInput(value) { return HayahTime.input(value); }

  function renderRequestDetail(request) {
    const root = $("requestDetail");
    root.replaceChildren();
    $("detailTitle").textContent = `طلب #${request.id} · ${labels[request.status] || request.status}`;

    const summary = element("section", "detail-section");
    summary.append(element("h3", "", "بيانات الطلب"));
    const grid = element("div", "detail-grid");
    grid.append(
      detailRow("مقدم الطلب", request.requester_name),
      phoneLinks(request.customer.phone),
      detailRow("الخدمة", request.service_title_snapshot),
      detailRow("المنطقة", request.area_text),
      detailRow("العنوان", request.address_details || "غير محدد"),
      detailRow("رابط الموقع", request.location_url || "غير محدد"),
      detailRow("اليوم المفضل", formatDate(request.preferred_date, true)),
      detailRow("الوقت المفضل", labels[request.preferred_time] || request.preferred_time || "غير محدد"),
      detailRow("السعر وقت الطلب", request.price_amount_snapshot == null ? "غير محدد" : `${request.price_amount_snapshot} ${labels[request.price_unit_snapshot] || ""}`),
      detailRow("طريقة الدفع", labels[request.payment_method || "cash"] || "كاش"),
      detailRow("حالة الدفع", labels[request.payment_status || "unpaid"] || "غير مدفوع"),
      detailRow("مرجع التحويل", request.payment_reference || "—"),
      detailRow("وقت الإرسال", formatDate(request.created_at, false)),
      detailRow("ملاحظات العميل", request.details || "لا توجد")
    );
    summary.append(grid);
    root.append(summary);

    const statusSection = element("section", "detail-section");
    statusSection.append(element("h3", "", "تحديث الحالة"));
    const statusForm = element("form", "detail-form");
    const statusLabel = element("label", "", "الحالة التالية");
    const statusSelect = element("select");
    statusSelect.name = "status";
    statusSelect.required = true;
    option(statusSelect, "", "اختر الحالة التالية");
    (transitions[request.status] || []).forEach((next) => option(statusSelect, next, labels[next]));
    const statusErr = element("span", "field-error");
    statusErr.dataset.fieldError = "status";
    statusLabel.append(statusSelect, statusErr);
    const noteLabel = element("label", "", "ملاحظة داخل سجل الحالة (اختياري)");
    const noteInput = element("input");
    noteInput.name = "note";
    noteInput.maxLength = 500;
    const noteErr = element("span", "field-error");
    noteErr.dataset.fieldError = "note";
    noteLabel.append(noteInput, noteErr);
    const statusButton = button("حفظ الحالة", "primary", null, "submit");
    statusForm.append(statusLabel, noteLabel, statusButton);
    if (!(transitions[request.status] || []).length) {
      statusSelect.disabled = true;
      statusButton.disabled = true;
      statusSection.append(element("p", "admin-muted", "هذه حالة نهائية ولا يمكن تغييرها."));
    }
    statusForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!statusSelect.value) { statusErr.textContent = "اختر الحالة التالية."; return; }
      busy(statusButton, true);
      try {
        await api(`/admin/requests/${request.id}/status`, {
          method: "PATCH", body: { status: statusSelect.value, note: noteInput.value.trim() || null }
        });
        notify("تم تحديث الحالة وسجل التغيير.", "success");
        await Promise.all([loadStats(), loadRequests(true)]);
        await openRequest(request.id);
      } catch (error) { handleError(error, statusForm); }
      finally { busy(statusButton, false); }
    });
    statusSection.append(statusForm);
    root.append(statusSection);
    root.append(renderCustomerNotifySection(request));

    const editSection = element("section", "detail-section");
    editSection.append(element("h3", "", "التكليف والموعد والمتابعة"));
    const editForm = element("form", "detail-form");
    const assigneeLabel = element("label", "", "المسؤول");
    const assignee = element("select");
    assignee.name = "assigned_to";
    option(assignee, "", "غير معيّن");
    state.team.filter((person) => person.is_active).forEach((person) => {
      option(assignee, String(person.id), `${person.full_name} · ${labels[person.role] || person.role}`);
    });
    assignee.value = request.assigned_to == null ? "" : String(request.assigned_to);
    assigneeLabel.append(assignee);
    const scheduledLabel = element("label", "", "الموعد المتفق عليه");
    const scheduled = element("input");
    scheduled.name = "scheduled_at";
    scheduled.type = "datetime-local";
    scheduled.value = toLocalInput(request.scheduled_at);
    const scheduledErr = element("span", "field-error");
    scheduledErr.dataset.fieldError = "scheduled_at";
    scheduledLabel.append(scheduled, scheduledErr);
    const priceLabel = element("label", "", "السعر النهائي (جنيه)");
    const finalPrice = element("input");
    finalPrice.name = "final_price";
    finalPrice.type = "number";
    finalPrice.min = "0";
    finalPrice.step = "0.01";
    finalPrice.value = request.final_price == null ? "" : String(request.final_price);
    const priceErr = element("span", "field-error");
    priceErr.dataset.fieldError = "final_price";
    priceLabel.append(finalPrice, priceErr);
    const payMethodLabel = element("label", "", "طريقة الدفع");
    const payMethod = element("select");
    payMethod.name = "payment_method";
    option(payMethod, "cash", "💵 كاش عند الزيارة");
    option(payMethod, "online", "💳 دفع إلكتروني (أونلاين)");
    payMethod.value = request.payment_method || "cash";
    payMethodLabel.append(payMethod);
    const payStatusLabel = element("label", "", "حالة الدفع");
    const payStatus = element("select");
    payStatus.name = "payment_status";
    [["unpaid", "غير مدفوع"], ["pending_verification", "بانتظار تأكيد الدفع"], ["paid", "مدفوع"], ["refunded", "مرتجع"]]
      .forEach(([v, t]) => option(payStatus, v, t));
    payStatus.value = request.payment_status || "unpaid";
    payStatusLabel.append(payStatus);
    const payRefLabel = element("label", "wide-field", "رقم مرجع التحويل (إنستاباي / فودافون كاش / أونلاين)");
    const payRef = element("input");
    payRef.name = "payment_reference";
    payRef.maxLength = 120;
    payRef.value = request.payment_reference || "";
    payRefLabel.append(payRef);
    const notesLabel = element("label", "wide-field", "ملاحظات داخلية");
    const internalNotes = element("textarea");
    internalNotes.name = "internal_notes";
    internalNotes.rows = 3;
    internalNotes.value = request.internal_notes || "";
    const notesErr = element("span", "field-error");
    notesErr.dataset.fieldError = "internal_notes";
    notesLabel.append(internalNotes, notesErr);
    const saveChanges = button("حفظ التعديلات", "primary", null, "submit");
    editForm.append(assigneeLabel, priceLabel, payMethodLabel, payStatusLabel, payRefLabel, notesLabel, saveChanges);
    const original = {
      assigned_to: request.assigned_to,
      scheduled_at: toLocalInput(request.scheduled_at),
      final_price: request.final_price,
      payment_method: request.payment_method || "cash",
      payment_status: request.payment_status || "unpaid",
      payment_reference: request.payment_reference || "",
      internal_notes: request.internal_notes || ""
    };
    editForm.addEventListener("submit", async (event) => {
      event.preventDefault();
      const patch = {};
      const assignedValue = assignee.value ? Number(assignee.value) : null;
      if (assignedValue !== original.assigned_to) patch.assigned_to = assignedValue;
      if (scheduled.value !== original.scheduled_at) {
        if (!scheduled.value) patch.scheduled_at = null;
        else {
          const date = new Date(HayahTime.fromInput(scheduled.value) || NaN);
          if (Number.isNaN(date.getTime())) { scheduledErr.textContent = "أدخل موعدًا صحيحًا."; return; }
          patch.scheduled_at = date.toISOString();
        }
      }
      const priceNow = finalPrice.value.trim();
      const priceOld = original.final_price == null ? "" : Number(original.final_price).toFixed(2);
      const priceNext = priceNow === "" ? "" : Number(priceNow).toFixed(2);
      if (priceNext !== priceOld) patch.final_price = priceNow === "" ? null : priceNow;
      if (payMethod.value !== original.payment_method) patch.payment_method = payMethod.value;
      if (payStatus.value !== original.payment_status) patch.payment_status = payStatus.value;
      if (payRef.value.trim() !== original.payment_reference) patch.payment_reference = payRef.value.trim() || null;
      const notesNow = internalNotes.value;
      if (notesNow !== original.internal_notes) patch.internal_notes = notesNow || null;
      if (!Object.keys(patch).length) { notify("لا توجد تغييرات لحفظها."); return; }
      busy(saveChanges, true);
      try {
        await api(`/admin/requests/${request.id}`, { method: "PATCH", body: patch });
        notify("تم حفظ التعديلات.", "success");
        await Promise.all([loadStats(), loadRequests(true)]);
        await openRequest(request.id);
      } catch (error) { handleError(error, editForm); }
      finally { busy(saveChanges, false); }
    });
    editSection.append(editForm);
    root.append(editSection);
    scheduleAdmin.assignment(request, root);

    const historySection = element("section", "detail-section");
    historySection.append(element("h3", "", "سجل الحالة"));
    const history = element("ol", "history-list");
    request.history.forEach((item) => {
      const row = element("li", "");
      const text = `${labels[item.to_status] || item.to_status}${item.note ? " — " + item.note : ""}`;
      row.append(element("span", "", text), element("small", "", formatDate(item.changed_at, false)));
      history.append(row);
    });
    historySection.append(history);
    root.append(historySection);
  }

  $("closeDialog").addEventListener("click", () => $("requestDialog").close());
  $("requestDialog").addEventListener("close", () => { state.openRequestId = null; });

  async function loadUsers() {
    const status = $("usersState");
    const list = $("usersList");
    status.textContent = "جاري تحميل الفريق…";
    list.replaceChildren();
    try {
      const users = await api("/admin/users/");
      state.team = users;
      status.textContent = users.length ? `عدد الحسابات: ${users.length}` : "لا توجد حسابات.";
      users.forEach((person) => {
        const card = element("article", "entity-card");
        card.append(element("h3", "", person.full_name));
        card.append(element("p", "request-meta", `${labels[person.role] || person.role} · ${person.is_active ? "نشط" : "موقوف"}`));
        list.append(card);
      });
    } catch (error) { status.textContent = "تعذر تحميل الفريق."; handleError(error); }
  }

  function inclusionSelect(value) {
    const select = element("select");
    option(select, "null", "غير محدد");
    option(select, "true", "شامل");
    option(select, "false", "غير شامل");
    select.value = value == null ? "null" : String(value);
    return select;
  }

  function selectNullableValue(value) {
    if (value === "null") return null;
    return value === "true";
  }

  function renderServices(services) {
    state.services = services;
    const list = $("servicesList");
    list.replaceChildren();
    $("servicesState").textContent = services.length ? `عدد الخدمات: ${services.length}` : "لا توجد خدمات.";
    services.forEach((service) => list.append(renderServiceCard(service)));
  }

  function renderServiceCard(service) {
    const card = element("article", "entity-card");
    card.append(element("h3", "", `${service.title_ar} · ${service.is_active ? "نشطة" : "موقوفة"}`));
    const detailGrid = element("div", "service-card-grid");
    const slug = fieldControl("المعرّف بالإنجليزية", "input", "slug", service.slug, card);
    slug.maxLength = 80;
    const title = fieldControl("اسم الخدمة بالعربية", "input", "title_ar", service.title_ar, card);
    title.maxLength = 150;
    const description = fieldControl("الوصف", "textarea", "description_ar", service.description_ar || "", card);
    description.rows = 2;
    const icon = fieldControl("الرمز", "input", "icon", service.icon || "", card);
    icon.maxLength = 50;
    const order = fieldControl("ترتيب العرض", "input", "sort_order", service.sort_order, card);
    order.type = "number"; order.min = "0"; order.max = "32000"; order.step = "1";
    const category = fieldControl("التصنيف", "select", "category_id", "", card);
    option(category, "", "بدون تصنيف");
    state.categories.forEach((item) => option(category, String(item.id), item.title_ar));
    category.value = service.category_id == null ? "" : String(service.category_id);
    const duration = fieldControl("المدة الافتراضية بالدقائق", "input", "default_duration_minutes",
      service.default_duration_minutes, card);
    duration.type = "number"; duration.min = "5"; duration.max = "720"; duration.step = "1";
    detailGrid.append(slug.parentElement, title.parentElement, description.parentElement, icon.parentElement,
      order.parentElement, category.parentElement, duration.parentElement);
    card.append(detailGrid);

    const price = service.price || { amount: null, unit: "visit", includes_transport: null, includes_supplies: null };
    const priceGrid = element("div", "service-price-grid");
    const amount = fieldControl("السعر (فارغ = حسب الحالة)", "input", "price.amount", price.amount == null ? "" : price.amount, card);
    amount.type = "number"; amount.min = "0"; amount.step = "0.01"; amount.inputMode = "decimal";
    const unit = fieldControl("وحدة السعر", "select", "price.unit", price.unit, card);
    setOptions(unit, [
      { value: "visit", text: labels.visit }, { value: "shift", text: labels.shift }, { value: "day", text: labels.day }
    ], price.unit);
    const transport = inclusionControl("الانتقال", "price.includes_transport", price.includes_transport);
    const supplies = inclusionControl("المستلزمات", "price.includes_supplies", price.includes_supplies);
    priceGrid.append(amount.parentElement, unit.parentElement, transport, supplies);
    card.append(priceGrid);

    const actions = element("div", "card-actions");
    actions.append(
      button("حفظ بيانات الخدمة", "primary", () => saveServiceDetails(service, card)),
      button("حفظ السعر", "quiet", () => saveServicePrice(service, card)),
      button(service.is_active ? "إيقاف الخدمة" : "تفعيل الخدمة", "quiet", () => toggleService(service))
    );
    card.append(actions);
    const areaEditor = element("details", "area-price-editor");
    areaEditor.append(element("summary", "", "أسعار المناطق"));
    const areaBody = element("div", "area-price-body");
    areaEditor.append(areaBody);
    areaEditor.addEventListener("toggle", () => {
      if (areaEditor.open) loadAreaPrices(service.id, areaBody);
    });
    card.append(areaEditor);
    return card;
  }

  async function loadAreaPrices(serviceId, root) {
    root.replaceChildren(element("p", "screen-state", "جاري تحميل الأسعار…"));
    try {
      const prices = await api("/admin/services/" + serviceId + "/area-prices");
      const amounts = new Map(prices.map((p) => [p.area_id, p.amount]));
      const grid = element("div", "editor-grid");
      state.catalogAreas.forEach((area) => {
        const field = fieldControl(area.name_ar, "input", String(area.id), amounts.get(area.id), root);
        field.type = "number"; field.min = "0"; field.step = "0.01";
        grid.append(field.parentElement);
      });
      const save = button("حفظ أسعار المناطق", "primary", async () => {
        if (!window.confirm("سيتم استبدال أسعار المناطق لهذه الخدمة بالقيم المعروضة. هل تريد المتابعة؟")) return;
        const items = state.catalogAreas.map((area) => {
          const value = controlValue(root, String(area.id)).trim();
          return { area_id: area.id, amount: value || null };
        });
        busy(save, true);
        try {
          await api("/admin/services/" + serviceId + "/area-prices", { method: "PUT", body: { items } });
          notify("تم حفظ أسعار المناطق.", "success");
        } catch (error) { handleError(error, root); }
        finally { busy(save, false); }
      });
      root.replaceChildren(state.catalogAreas.length ? grid : element("p", "screen-state", "لا توجد مناطق."), save);
    } catch (error) { root.replaceChildren(element("p", "screen-state", "تعذر تحميل الأسعار.")); handleError(error); }
  }

  function renderCategories() {
    const root = $("categoryList");
    root.replaceChildren();
    state.categories.forEach((category) => {
      const card = element("article", "entity-card");
      const grid = element("div", "service-card-grid");
      const title = fieldControl("اسم التصنيف", "input", "title_ar", category.title_ar, card);
      const order = fieldControl("الترتيب", "input", "sort_order", category.sort_order, card);
      order.type = "number"; order.min = "0"; order.max = "32000";
      const active = fieldControl("الحالة", "select", "is_active", "", card);
      option(active, "true", "نشط"); option(active, "false", "موقوف");
      active.value = String(category.is_active);
      grid.append(title.parentElement, order.parentElement, active.parentElement);
      const save = button("حفظ التصنيف", "primary", async () => {
        busy(save, true);
        try {
          await api("/admin/categories/" + category.id, { method: "PATCH", body: {
            title_ar: title.value.trim(), sort_order: Number(order.value), is_active: active.value === "true"
          } });
          notify("تم حفظ التصنيف.", "success");
          await loadServices();
        } catch (error) { handleError(error, card); }
        finally { busy(save, false); }
      });
      card.append(grid, save);
      root.append(card);
    });
  }

  $("newCategoryForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    if (!form.reportValidity()) return;
    const data = new FormData(form);
    const save = form.querySelector("button[type='submit']");
    busy(save, true);
    try {
      await api("/admin/categories/", { method: "POST", body: {
        slug: String(data.get("slug")).trim(), title_ar: String(data.get("title_ar")).trim(),
        sort_order: Number(data.get("sort_order"))
      } });
      form.reset(); notify("تمت إضافة التصنيف.", "success"); await loadServices();
    } catch (error) { handleError(error, form); }
    finally { busy(save, false); }
  });

  function fieldControl(labelText, tag, name, value, errorRoot) {
    const label = element("label", "", labelText);
    const input = element(tag);
    input.dataset.field = name;
    input.value = value == null ? "" : String(value);
    const error = element("span", "field-error");
    error.dataset.fieldError = name.startsWith("price.") ? name.slice(6) : name;
    label.append(input, error);
    return input;
  }

  function inclusionControl(labelText, name, value) {
    const label = element("label", "", labelText);
    const select = inclusionSelect(value);
    select.dataset.field = name;
    const error = element("span", "field-error");
    error.dataset.fieldError = name.startsWith("price.") ? name.slice(6) : name;
    label.append(select, error);
    return label;
  }

  function controlValue(card, name) {
    const input = card.querySelector(`[data-field="${name}"]`);
    return input ? input.value : "";
  }

  async function loadServices() {
    if (!isManager()) return;
    $("servicesState").textContent = "جاري تحميل الخدمات…";
    $("servicesList").replaceChildren();
    try {
      const [services, categories, areas] = await Promise.all([
        api("/admin/services/"), api("/admin/categories/"), api("/admin/areas/")
      ]);
      state.categories = categories; state.catalogAreas = areas;
      renderCategories(); renderServices(services);
    }
    catch (error) { $("servicesState").textContent = "تعذر تحميل الخدمات."; handleError(error); }
  }

  $("reloadServices").addEventListener("click", loadServices);
  $("newServiceForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    clearFieldErrors(form);
    const data = new FormData(form);
    const slug = String(data.get("slug") || "").trim();
    if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(slug)) {
      showFieldErrors(form, { slug: "استخدم أحرفًا إنجليزية صغيرة وأرقامًا وشرطة بين الكلمات." });
      return;
    }
    if (!form.reportValidity()) return;
    const submit = form.querySelector("button[type='submit']");
    busy(submit, true);
    try {
      await api("/admin/services/", {
        method: "POST",
        body: {
          slug,
          title_ar: String(data.get("title_ar") || "").trim(),
          description_ar: String(data.get("description_ar") || "").trim() || null,
          icon: String(data.get("icon") || "").trim() || null,
          price: { amount: null, unit: data.get("unit"), includes_transport: null, includes_supplies: null }
        }
      });
      form.reset();
      notify("تمت إضافة الخدمة.", "success");
      await loadServices();
    } catch (error) { handleError(error, form); }
    finally { busy(submit, false); }
  });

  async function saveServiceDetails(service, card) {
    const slug = controlValue(card, "slug").trim();
    if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(slug)) {
      showFieldErrors(card, { slug: "استخدم أحرفًا إنجليزية صغيرة وأرقامًا وشرطة بين الكلمات." });
      return;
    }
    const changes = {};
    const next = {
      slug,
      title_ar: controlValue(card, "title_ar").trim(),
      description_ar: controlValue(card, "description_ar").trim() || null,
      icon: controlValue(card, "icon").trim() || null,
      sort_order: Number(controlValue(card, "sort_order")),
      category_id: controlValue(card, "category_id") ? Number(controlValue(card, "category_id")) : null,
      default_duration_minutes: controlValue(card, "default_duration_minutes") ? Number(controlValue(card, "default_duration_minutes")) : null
    };
    for (const key of Object.keys(next)) {
      const oldValue = service[key] == null ? null : service[key];
      if (next[key] !== oldValue) changes[key] = next[key];
    }
    if (!Object.keys(changes).length) { notify("لا توجد تغييرات في بيانات الخدمة."); return; }
    const saveButton = card.querySelector(".card-actions .admin-button");
    busy(saveButton, true);
    try {
      await api(`/admin/services/${service.id}`, { method: "PATCH", body: changes });
      notify("تم حفظ بيانات الخدمة.", "success");
      await loadServices();
    } catch (error) { handleError(error, card); }
    finally { busy(saveButton, false); }
  }

  async function saveServicePrice(service, card) {
    const old = service.price || { amount: null, unit: "visit", includes_transport: null, includes_supplies: null };
    const amount = controlValue(card, "price.amount").trim();
    const unit = controlValue(card, "price.unit");
    const transport = selectNullableValue(controlValue(card, "price.includes_transport"));
    const supplies = selectNullableValue(controlValue(card, "price.includes_supplies"));
    const changes = {};
    if (amount === "" ? old.amount != null : Number(amount) !== Number(old.amount)) changes.amount = amount === "" ? null : amount;
    if (unit !== old.unit) changes.unit = unit;
    if (transport !== old.includes_transport) changes.includes_transport = transport;
    if (supplies !== old.includes_supplies) changes.includes_supplies = supplies;
    if (!Object.keys(changes).length) { notify("لا توجد تغييرات في السعر."); return; }
    const saveButton = card.querySelectorAll(".card-actions .admin-button")[1];
    busy(saveButton, true);
    try {
      await api(`/admin/services/${service.id}/price`, { method: "PATCH", body: changes });
      notify("تم حفظ السعر.", "success");
      await loadServices();
    } catch (error) { handleError(error, card); }
    finally { busy(saveButton, false); }
  }

  async function toggleService(service) {
    const next = !service.is_active;
    const prompt = next
      ? "سيظهر هذا الخدمة على الموقع العام. هل تريد تفعيلها؟"
      : "ستختفي هذه الخدمة من الموقع العام. هل تريد إيقافها؟";
    if (!window.confirm(prompt)) return;
    try {
      await api(`/admin/services/${service.id}`, { method: "PATCH", body: { is_active: next } });
      notify("تم تحديث حالة الخدمة.", "success");
      await loadServices();
    } catch (error) { handleError(error); }
  }

  function renderAreas(areas) {
    state.areas = areas;
    const list = $("areasList");
    list.replaceChildren();
    $("areasState").textContent = areas.length ? `عدد المناطق: ${areas.length}` : "لا توجد مناطق.";
    areas.forEach((area) => list.append(renderAreaCard(area)));
  }

  function renderAreaCard(area) {
    const card = element("article", "entity-card");
    card.append(element("h3", "", `${area.name_ar} · ${area.is_active ? "نشطة" : "موقوفة"}`));
    const grid = element("div", "service-card-grid");
    const name = fieldControl("اسم المنطقة", "input", "name_ar", area.name_ar, card);
    name.maxLength = 100;
    const governorate = fieldControl("المحافظة", "input", "governorate", area.governorate, card);
    governorate.maxLength = 100;
    const fee = fieldControl("رسوم الانتقال (فارغ = غير محددة)", "input", "transport_fee", area.transport_fee, card);
    fee.type = "number"; fee.min = "0"; fee.step = "0.01";
    grid.append(name.parentElement, governorate.parentElement, fee.parentElement);
    card.append(grid);
    const actions = element("div", "card-actions");
    actions.append(
      button("حفظ التغييرات", "primary", () => saveArea(area, card)),
      button(area.is_active ? "إيقاف المنطقة" : "تفعيل المنطقة", "quiet", () => toggleArea(area))
    );
    card.append(actions);
    return card;
  }

  async function loadAreas() {
    if (!isManager()) return;
    $("areasState").textContent = "جاري تحميل المناطق…";
    $("areasList").replaceChildren();
    try { renderAreas(await api("/admin/areas/")); }
    catch (error) { $("areasState").textContent = "تعذر تحميل المناطق."; handleError(error); }
  }

  $("reloadAreas").addEventListener("click", loadAreas);
  $("newAreaForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    clearFieldErrors(form);
    if (!form.reportValidity()) return;
    const data = new FormData(form);
    const fee = String(data.get("transport_fee") || "").trim();
    const submit = form.querySelector("button[type='submit']");
    busy(submit, true);
    try {
      await api("/admin/areas/", {
        method: "POST",
        body: {
          name_ar: String(data.get("name_ar") || "").trim(),
          governorate: String(data.get("governorate") || "الفيوم").trim(),
          transport_fee: fee ? fee : null
        }
      });
      form.reset();
      form.elements.governorate.value = "الفيوم";
      notify("تمت إضافة المنطقة.", "success");
      await loadAreas();
    } catch (error) { handleError(error, form); }
    finally { busy(submit, false); }
  });

  async function saveArea(area, card) {
    const fee = controlValue(card, "transport_fee").trim();
    const next = {
      name_ar: controlValue(card, "name_ar").trim(),
      governorate: controlValue(card, "governorate").trim() || "الفيوم",
      transport_fee: fee ? fee : null
    };
    const changes = {};
    for (const key of Object.keys(next)) {
      const old = area[key] == null ? null : String(area[key]);
      const value = next[key] == null ? null : String(next[key]);
      if (old !== value) changes[key] = next[key];
    }
    if (!Object.keys(changes).length) { notify("لا توجد تغييرات لحفظها."); return; }
    const saveButton = card.querySelector(".card-actions .admin-button");
    busy(saveButton, true);
    try {
      await api(`/admin/areas/${area.id}`, { method: "PATCH", body: changes });
      notify("تم حفظ المنطقة.", "success");
      await loadAreas();
    } catch (error) { handleError(error, card); }
    finally { busy(saveButton, false); }
  }

  async function toggleArea(area) {
    const next = !area.is_active;
    if (!window.confirm(next ? "هل تريد إتاحة هذه المنطقة للطلبات؟" : "ستختفي هذه المنطقة من قائمة الطلبات. هل تريد إيقافها؟")) return;
    try {
      await api(`/admin/areas/${area.id}`, { method: "PATCH", body: { is_active: next } });
      notify("تم تحديث حالة المنطقة.", "success");
      await loadAreas();
    } catch (error) { handleError(error); }
  }

  const siteFieldDefinitions = [
    ["brand_name_ar", "اسم العلامة بالعربية", "text", false],
    ["brand_name_en", "اسم العلامة بالإنجليزية", "text", false],
    ["tagline_ar", "الشعار النصي", "text", true],
    ["logo_url", "رابط الشعار", "text", true],
    ["primary_color", "اللون الرئيسي", "color", false],
    ["secondary_color", "اللون الثانوي", "color", false],
    ["background_color", "لون الخلفية", "color", false],
    ["whatsapp_number", "رقم واتساب (01xxxxxxxxx أو دولي)", "tel", true],
    ["phone", "رقم الهاتف", "tel", true],
    ["working_hours", "مواعيد العمل", "text", true],
    ["hero_eyebrow", "عنوان المقدمة الصغير", "text", true],
    ["hero_title", "العنوان الرئيسي", "textarea", true],
    ["hero_subtitle", "وصف المقدمة", "textarea", true],
    ["service_city", "نطاق المدينة", "text", false],
    ["emergency_notice", "تنبيه الطوارئ", "textarea", true],
    ["footer_text", "نص التذييل", "textarea", true]
  ];

  function setSite(site) {
    state.site = site;
    state.trustItems = (site.trust_items || []).map((item) => ({ icon: item.icon || "", title: item.title, subtitle: item.subtitle || "" }));
    state.steps = (site.steps || []).map((step) => ({ title: step.title, description: step.description || "" }));
    renderSiteForm(site);
    renderDynamicItems("trustItems", state.trustItems, "trust");
    renderDynamicItems("siteSteps", state.steps, "step");
  }

  function mergeSiteResponse(site, updatedSection) {
    state.site = site;
    if (updatedSection === "scalar") {
      renderSiteForm(site);
      renderDynamicItems("trustItems", state.trustItems, "trust");
      renderDynamicItems("siteSteps", state.steps, "step");
    } else if (updatedSection === "trust") {
      state.trustItems = (site.trust_items || []).map((item) => ({ icon: item.icon || "", title: item.title, subtitle: item.subtitle || "" }));
      renderDynamicItems("trustItems", state.trustItems, "trust");
    } else {
      state.steps = (site.steps || []).map((step) => ({ title: step.title, description: step.description || "" }));
      renderDynamicItems("siteSteps", state.steps, "step");
    }
  }

  function renderSiteForm(site) {
    const root = $("siteFields");
    root.replaceChildren();
    siteFieldDefinitions.forEach(([name, labelText, type, optional]) => {
      const label = element("label", "", labelText);
      let input;
      if (type === "textarea") {
        input = element("textarea");
        input.rows = 2;
      } else {
        input = element("input");
        input.type = type;
      }
      input.name = name;
      input.dataset.field = name;
      input.value = site[name] == null ? "" : site[name];
      if (!optional) input.required = true;
      const error = element("span", "field-error");
      error.dataset.fieldError = name;
      label.append(input, error);
      if (["hero_title", "hero_subtitle", "emergency_notice", "footer_text"].includes(name)) label.classList.add("wide-field");
      root.append(label);
    });
  }

  async function loadSite() {
    if (!isManager()) return;
    try { setSite(await api("/admin/site/")); }
    catch (error) { handleError(error); }
  }

  $("reloadSite").addEventListener("click", loadSite);
  $("siteForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    clearFieldErrors(form);
    if (!form.reportValidity()) return;
    const changes = {};
    for (const [name, , type, optional] of siteFieldDefinitions) {
      const input = form.elements[name];
      const raw = input.value.trim();
      const next = optional && raw === "" ? null : raw;
      const old = state.site[name] == null ? null : state.site[name];
      if (next !== old) changes[name] = next;
    }
    if (!Object.keys(changes).length) { notify("لا توجد تغييرات لحفظها."); return; }
    const submit = form.querySelector("button[type='submit']");
    busy(submit, true);
    try {
      mergeSiteResponse(await api("/admin/site/", { method: "PATCH", body: changes }), "scalar");
      notify("تم حفظ إعدادات الموقع.", "success");
    } catch (error) { handleError(error, form); }
    finally { busy(submit, false); }
  });

  function renderDynamicItems(containerId, items, kind) {
    const root = $(containerId);
    root.replaceChildren();
    const isTrust = kind === "trust";
    items.forEach((item, index) => {
      const row = element("article", "dynamic-item");
      const fields = element("div", "dynamic-item-fields");
      if (isTrust) {
        fields.append(dynamicInput("الرمز", item, "icon", index, kind, "icon"));
      }
      fields.append(dynamicInput(isTrust ? "العنوان" : "عنوان الخطوة", item, "title", index, kind, "title"));
      fields.append(dynamicInput("الوصف", item, "description" + (isTrust ? "" : ""), index, kind, "description", true));
      row.append(fields);
      const controls = element("div", "dynamic-controls");
      controls.append(
        button("↑", "quiet", () => moveDynamic(kind, index, -1)),
        button("↓", "quiet", () => moveDynamic(kind, index, 1)),
        button("حذف", "quiet", () => removeDynamic(kind, index))
      );
      controls.children[0].setAttribute("aria-label", "تحريك لأعلى");
      controls.children[1].setAttribute("aria-label", "تحريك لأسفل");
      controls.children[0].disabled = index === 0;
      controls.children[1].disabled = index === items.length - 1;
      row.append(controls);
      root.append(row);
    });
    if (!items.length) root.append(element("p", "screen-state", "لا توجد عناصر بعد."));
  }

  function dynamicInput(labelText, item, property, index, kind, apiProperty, multiline) {
    const label = element("label", "", labelText);
    const input = element(multiline ? "textarea" : "input");
    if (multiline) input.rows = 2;
    input.value = item[property] || "";
    input.addEventListener("input", () => {
      const target = kind === "trust" ? state.trustItems : state.steps;
      target[index][property] = input.value;
    });
    const error = element("span", "field-error");
    error.dataset.fieldError = `items.${index}.${apiProperty}`;
    label.append(input, error);
    return label;
  }

  function moveDynamic(kind, index, delta) {
    const items = kind === "trust" ? state.trustItems : state.steps;
    const target = index + delta;
    if (target < 0 || target >= items.length) return;
    [items[index], items[target]] = [items[target], items[index]];
    renderDynamicItems(kind === "trust" ? "trustItems" : "siteSteps", items, kind);
  }

  function removeDynamic(kind, index) {
    const items = kind === "trust" ? state.trustItems : state.steps;
    if (!window.confirm("سيتم حذف هذا العنصر من القائمة عند الحفظ. هل تريد المتابعة؟")) return;
    items.splice(index, 1);
    renderDynamicItems(kind === "trust" ? "trustItems" : "siteSteps", items, kind);
  }

  $("addTrustItem").addEventListener("click", () => {
    if (state.trustItems.length >= 12) { notify("الحد الأقصى 12 ميزة.", "error"); return; }
    state.trustItems.push({ icon: "", title: "", subtitle: "" });
    renderDynamicItems("trustItems", state.trustItems, "trust");
  });
  $("addStep").addEventListener("click", () => {
    if (state.steps.length >= 10) { notify("الحد الأقصى 10 خطوات.", "error"); return; }
    state.steps.push({ title: "", description: "" });
    renderDynamicItems("siteSteps", state.steps, "step");
  });

  async function saveDynamicItems(kind, buttonId) {
    const isTrust = kind === "trust";
    const items = isTrust ? state.trustItems : state.steps;
    const buttonNode = $(buttonId);
    const payload = isTrust
      ? { items: items.map((item) => ({ icon: item.icon.trim() || null, title: item.title.trim(), subtitle: item.subtitle.trim() || null })) }
      : { steps: items.map((item) => ({ title: item.title.trim(), description: item.description.trim() || null })) };
    if (items.some((item) => !item.title.trim())) {
      notify("اكتب عنوانًا لكل عنصر قبل الحفظ.", "error");
      return;
    }
    busy(buttonNode, true);
    try {
      const path = isTrust ? "/admin/site/trust-items" : "/admin/site/steps";
      mergeSiteResponse(await api(path, { method: "PUT", body: payload }), isTrust ? "trust" : "steps");
      notify(isTrust ? "تم حفظ المميزات." : "تم حفظ الخطوات.", "success");
    } catch (error) {
      const container = $(isTrust ? "trustItems" : "siteSteps");
      handleError(error, container);
    } finally { busy(buttonNode, false); }
  }

  $("saveTrustItems").addEventListener("click", () => saveDynamicItems("trust", "saveTrustItems"));
  $("saveSteps").addEventListener("click", () => saveDynamicItems("step", "saveSteps"));

  $("passwordForm").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    clearFieldErrors(form);
    if (!form.reportValidity()) return;
    const data = new FormData(form);
    const body = {
      current_password: String(data.get("current_password") || ""),
      new_password: String(data.get("new_password") || "")
    };
    if (body.new_password.length < 8 || body.new_password.length > 128) {
      showFieldErrors(form, { new_password: "كلمة المرور الجديدة يجب أن تكون من 8 إلى 128 حرفًا." });
      return;
    }
    const submit = form.querySelector("button[type='submit']");
    busy(submit, true);
    try {
      await api("/auth/change-password", { method: "POST", body });
      form.reset();
      notify("تم تغيير كلمة المرور. رمز الجلسة الحالي يبقى صالحًا حتى انتهاء مدته.", "success");
    } catch (error) { handleError(error, form); }
    finally { busy(submit, false); }
  });

  const staffAdmin = window.HayahStaffAdmin({ api, element, button, option, busy, notify, handleError });
  const scheduleAdmin = window.HayahScheduleAdmin({ api, element, button, option, busy, notify, handleError, isManager, openRequest, labels });
  let refreshTimer = null;
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && state.user && state.screen === "requests") refreshDashboard();
  });
  window.addEventListener("focus", () => {
    if (state.user && state.screen === "requests") refreshDashboard();
  });
  refreshTimer = window.setInterval(() => {
    if (!document.hidden && state.user && state.screen === "requests") refreshDashboard();
    if (!document.hidden && state.user && state.screen === "schedule") scheduleAdmin.refresh(true);
  }, 60000);

  if (state.token) {
    $("loginPanel").hidden = true;
    api("/auth/me").then(displayDashboard).catch((error) => {
      if (error.status !== 401) handleError(error);
    });
  } else {
    $("loginPanel").hidden = false;
    $("dashboard").hidden = true;
  }
})();
