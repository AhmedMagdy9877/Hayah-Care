/* ==========================================================================
   Hayah Care — landing page logic (vanilla JS, no dependencies)

   - The page ships with the ORIGINAL content already in the HTML, so it never
     renders blank (and still works if the API is down).
   - When the API answers, content (brand, services, prices, steps, ...) is
     replaced with the live data from the database.
   - Nothing from the API is ever inserted with innerHTML (XSS-safe): every
     value goes through textContent / DOM APIs.
   ========================================================================== */
   "use strict";

   (function () {
     const CFG = Object.assign(
      { API_BASE_URL: "http://127.0.0.1:8000", DRAFT_MODE: true, PRICE_ON_REQUEST_TEXT: "السعر عند الطلب" },
       window.APP_CONFIG || {}
     );
     const API = String(CFG.API_BASE_URL).replace(/\/+$/, "") + "/api/v1";
   
     // The pricing grid of the original design uses a different order than the
     // services grid, so we reproduce it by slug (unknown/new services go last).
     const PRICING_ORDER = [
       "injections-iv", "wound-dressing", "vital-signs", "lab-sampling",
       "catheter-care", "post-op-care", "elderly-care", "home-nursing-24h"
     ];
   
     // API field name -> id of the form control that shows its error
     const FIELD_TO_INPUT = {
       name: "name", phone: "phone", service_id: "service", area_text: "area",
       preferred_staff_id: "staffPicker", address_details: "address", location_url: "locationUrl", preferred_date: "date", preferred_time: "time", details: "details", consent: "consent"
     };
   
     const state = { site: null, services: [], areas: [], categories: [], preferredStaff: null };
     let submitting = false;
   
     const $ = (id) => document.getElementById(id);
   
     /* ------------------------------------------------------------------ */
     /* Small DOM helper                                                    */
     /* ------------------------------------------------------------------ */
     function el(tag, props, ...children) {
       const node = document.createElement(tag);
       for (const [key, value] of Object.entries(props || {})) {
         if (key === "class") node.className = value;
         else if (key === "text") node.textContent = value;
         else node.setAttribute(key, value);
       }
       for (const child of children) {
         if (child == null) continue;
         node.append(child);   // strings become text nodes, never HTML
       }
       return node;
     }
   
     /* ------------------------------------------------------------------ */
     /* API                                                                 */
     /* ------------------------------------------------------------------ */
     class ApiError extends Error {
       constructor(status, body) {
         super((body && body.message) || "Request failed");
         this.status = status;      // 0 = network error / server unreachable
         this.body = body || {};
       }
     }
   
     async function api(path, options) {
       const opts = options || {};
       let response;
   
       try {
         response = await fetch(API + path, {
           method: opts.method || "GET",
           headers: Object.assign(
             { Accept: "application/json" },
             opts.body ? { "Content-Type": "application/json" } : {}
           ),
           body: opts.body ? JSON.stringify(opts.body) : undefined
         });
       } catch (err) {
         throw new ApiError(0, { error: "NETWORK_ERROR" });
       }
   
       let data = null;
       try { data = await response.json(); } catch (err) { /* empty / non-JSON body */ }
   
       if (!response.ok) throw new ApiError(response.status, data);
       return data;
     }
   
     /* ------------------------------------------------------------------ */
     /* Rendering: site-wide content                                        */
     /* ------------------------------------------------------------------ */
     const HEX = /^#[0-9A-Fa-f]{6}$/;
     const safeUrl = (u) => (typeof u === "string" && u && !/^\s*(javascript|data|vbscript):/i.test(u)) ? u : null;
   
     function renderBrandName(node, name) {
       // keep the <img>, rebuild the text: the last word gets the accent colour
       // (same two-tone look as the original "Nursing <span>Zone</span>")
       Array.from(node.childNodes).forEach((n) => { if (n.nodeName !== "IMG") n.remove(); });
   
       const words = String(name).trim().split(/\s+/);
       const text = el("span", { class: "logo-text" });
   
       if (words.length > 1) {
         const last = words.pop();
         text.append(document.createTextNode(words.join(" ") + " "), el("span", { text: last }));
       } else {
         text.append(document.createTextNode(words[0] || ""));
       }
       node.append(text);
     }

     function hasWhatsappNumber() {
       return Boolean(state.site && /^[0-9]{10,15}$/.test(state.site.whatsapp_number || ""));
     }

     function whatsappFallbackText() {
       return hasWhatsappNumber()
         ? "تقدر تنسخ الملخص وتبعته على واتساب، أو تحاول مرة تانية بعد قليل."
         : "حاول مرة تانية بعد قليل.";
     }
   
     function renderSite(site) {
       state.site = site;
   
       // theme (the 3 CSS variables of the original :root)
       const root = document.documentElement.style;
       if (HEX.test(site.primary_color)) root.setProperty("--site-primary", site.primary_color);
       if (HEX.test(site.secondary_color)) root.setProperty("--site-secondary", site.secondary_color);
       if (HEX.test(site.background_color)) root.setProperty("--site-background", site.background_color);
   
       // brand
       const nameAr = site.brand_name_ar;
       document.title = site.brand_name_en + " | خدمات التمريض المنزلي بالفيوم";
       document.querySelectorAll("[data-brand]").forEach((n) => renderBrandName(n, nameAr));
       const brandLink = document.querySelector("header [data-brand]");
       if (brandLink) brandLink.setAttribute("aria-label", nameAr + " الرئيسية");
       $("footerCopy").lastChild.textContent = " " + nameAr;   // text node after the year
   
       const heroLogo = $("heroLogo");
       const logo = safeUrl(site.logo_url);
       if (logo) {
         heroLogo.onerror = () => { heroLogo.onerror = null; heroLogo.src = "logo.webp"; };
         heroLogo.src = logo;
       }
       heroLogo.alt = nameAr + " — " + site.brand_name_en + (site.tagline_ar ? ": " + site.tagline_ar : "");
   
       // hero
       if (site.hero_eyebrow) $("heroEyebrow").textContent = site.hero_eyebrow;
       if (site.hero_title) {
         const h1 = $("heroTitle");
         const cut = site.hero_title.indexOf("،");          // the original breaks the line after the comma
         h1.textContent = "";
         if (cut > -1) {
           h1.append(site.hero_title.slice(0, cut + 1), el("br"), site.hero_title.slice(cut + 1).trim());
         } else {
           h1.append(site.hero_title);
         }
       }
       if (site.hero_subtitle) $("heroText").textContent = "في " + nameAr + " " + site.hero_subtitle;
   
       // trust cards
       if (site.trust_items && site.trust_items.length) {
         $("trustRow").replaceChildren(...site.trust_items.map((t) =>
           el("div", { class: "trust-item" },
             el("strong", { text: (t.icon ? t.icon + " " : "") + t.title }),
             el("span", { text: t.subtitle || "" }))
         ));
       }
   
       // "3 steps"
       if (site.steps && site.steps.length) {
         $("stepsRow").replaceChildren(...site.steps.map((s) =>
           el("article", { class: "step" },
             el("div", { class: "num", text: String(s.step_number) }),
             el("h3", { text: s.title }),
             el("p", { text: s.description || "" }))
         ));
       }
   
       // emergency notice + footer
       if (site.emergency_notice) {
         const notice = $("emergencyNotice");
         notice.replaceChildren(el("strong", { text: "حالات الطوارئ:" }), " " + site.emergency_notice);
       }
       if (site.footer_text) $("footerText").textContent = site.footer_text;
   
       renderContact(site);
     }
   
     function renderContact(site) {
       const hasWhatsapp = /^[0-9]{10,15}$/.test(site.whatsapp_number || "");
       $("waButton").textContent = "💬 واتساب";
   
   
     $("waButton").hidden = !hasWhatsapp;
     if (hasWhatsapp) {
       $("waButton").textContent = "💬 واتساب";
       $("waButton").style.removeProperty("display");
     } else {
       $("waButton").style.setProperty("display", "none", "important");
     }

       // ---- launch mode: no internal notes in front of customers ----
       $("contactNote").textContent = "اسأل عن أي خدمة وهنرد عليك في أقرب وقت.";
   
       const foot = $("contactFootNote");
       const bits = [];
       if (site.working_hours) bits.push("مواعيد العمل: " + site.working_hours);
       if (site.phone) bits.push("للاتصال: " + site.phone);
       foot.textContent = bits.join(" — ");
       foot.hidden = bits.length === 0;
     }
   
     /* ------------------------------------------------------------------ */
     /* Rendering: services, prices, form options                           */
     /* ------------------------------------------------------------------ */
     const CURRENCY = { EGP: "جنيه" };
   
     function formatAmount(amount) {
       return Number(amount).toLocaleString("en-US", { maximumFractionDigits: 2 });
     }
   
     function priceLine(price) {
       const unit = price ? price.unit : "visit";
   
       if (!price || price.amount == null) {
         return el("p", {}, el("strong", { text: CFG.PRICE_ON_REQUEST_TEXT }));
       }

       const cur = " " + (CURRENCY[price.currency] || price.currency);
       const suffix = { visit: cur, shift: cur + " لكل وردية", day: cur + " لليوم" }[unit];
       return el("p", {}, "السعر: ", el("strong", { text: formatAmount(price.amount) }), suffix);
     }
   
     function inclusionNote(price) {
       if (!price) return "";
       const t = price.includes_transport, s = price.includes_supplies;
       if (t == null && s == null) return "";
   
       const yes = [], no = [];
       if (t === true) yes.push("الانتقال"); else if (t === false) no.push("الانتقال");
       if (s === true) yes.push("المستلزمات"); else if (s === false) no.push("المستلزمات");
   
       const parts = [];
       if (yes.length) parts.push("شامل " + yes.join(" و"));
       if (no.length) parts.push((yes.length ? "ولا" : "لا") + " يشمل " + no.join(" و"));
       return "السعر " + parts.join("، ") + ".";
     }
   
     function groupedCards(items, makeCard) {
       const categories = state.categories.filter((c) => items.some((s) => s.category_slug === c.slug));
       if (!categories.length) return items.map(makeCard);
       const nodes = [];
       for (const category of categories) {
         nodes.push(el("h3", { class: "category-title", text: category.title_ar }));
         nodes.push(...items.filter((s) => s.category_slug === category.slug).map(makeCard));
       }
       const known = new Set(categories.map((c) => c.slug));
       nodes.push(...items.filter((s) => !known.has(s.category_slug)).map(makeCard));
       return nodes;
     }

     function renderServices(services) {
       state.services = services;
       if (!services.length) return;
       const card = (s) => el("article", { class: "service" },
         el("div", { class: "service-icon", text: s.icon || "" }),
         el("h3", { text: s.title_ar }), el("p", { text: s.description_ar || "" }));
       $("servicesGrid").replaceChildren(...groupedCards(services, card));
       const rank = (s) => { const i = PRICING_ORDER.indexOf(s.slug); return i < 0 ? 999 : i; };
       const priced = services.slice().sort((a, b) => rank(a) - rank(b));
       const priceCard = (s) => {
         const node = el("article", { class: "service" },
           el("div", { class: "service-icon", text: s.icon || "" }),
           el("h3", { text: s.title_ar }), priceLine(s.price));
         const note = inclusionNote(s.price);
         if (note) node.append(el("p", { class: "form-note", text: note }));
         return node;
       };
       $("pricingGrid").replaceChildren(...groupedCards(priced, priceCard));
       const select = $("service");
       const keep = select.value;
       select.replaceChildren(el("option", { value: "", text: "اختار الخدمة" }));
       const used = new Set();
       for (const category of state.categories) {
         const members = services.filter((s) => s.category_slug === category.slug);
         if (!members.length) continue;
         const group = el("optgroup", { label: category.title_ar });
         members.forEach((s) => {
           used.add(s.id);
           group.append(el("option", { value: String(s.id), text: s.title_ar }));
         });
         select.append(group);
       }
       services.filter((s) => !used.has(s.id)).forEach((s) =>
         select.append(el("option", { value: String(s.id), text: s.title_ar })));
       if (keep) select.value = keep;
       refreshQuote();
     }

     let quoteTimer;
     let quoteRevision = 0;
     function refreshQuote() {
       refreshStaff();
       window.clearTimeout(quoteTimer);
       const revision = ++quoteRevision;
       const box = $("quoteBox");
       box.hidden = true;
       const serviceId = Number($("service").value);
       const area = state.areas.find((a) => a.name_ar === $("area").value.trim());
       if (!serviceId || !area) return;
       quoteTimer = window.setTimeout(async () => {
         try {
           const result = await api("/quote/?service_id=" + serviceId + "&area_id=" + area.id);
           if (revision !== quoteRevision) return;
           const lines = [result.price_status === "fixed"
             ? "السعر لهذه المنطقة: " + formatAmount(result.total) + " جنيه"
             : CFG.PRICE_ON_REQUEST_TEXT];
           if (result.transport_included !== true && result.transport_fee != null) {
             lines.push("رسوم الانتقال: " + formatAmount(result.transport_fee) + " جنيه");
           }
           if (result.note_ar) lines.push(result.note_ar);
           box.textContent = lines.join(" · ");
           box.hidden = false;
         } catch (error) { if (revision === quoteRevision) box.hidden = true; }
       }, 300);
     }

     let staffTimer;
     let staffRevision = 0;

     function staffPhoto(value) {
       if (!value) return null;
       try {
         const parsed = new URL(value, document.baseURI);
         if (parsed.protocol !== "https:" && (value.startsWith("//") || /^[a-z]+:/i.test(value))) return null;
         if (parsed.protocol !== "https:" && parsed.origin !== location.origin) return null;
         return el("img", { src: value, alt: "", class: "staff-photo" });
       } catch (error) { return null; }
     }

     function showStaffSelection() {
       const root = $("staffSelection");
       root.replaceChildren();
       root.hidden = !state.preferredStaff;
       if (!state.preferredStaff) return;
       const remove = el("button", { type: "button", class: "staff-small-button", text: "إزالة" });
       remove.addEventListener("click", () => { state.preferredStaff = null; showStaffSelection(); });
       root.append("اخترت: " + state.preferredStaff.display_name + " ", remove);
     }

     async function openStaffProfile(id) {
       const dialog = $("staffDialog"), root = $("staffDialogContent");
       root.replaceChildren(el("p", { text: "جاري تحميل الملف…" }));
       if (!dialog.open) dialog.showModal();
       try {
         const person = await api("/staff/" + id);
         const photo = staffPhoto(person.photo_url);
         const choose = el("button", { type: "button", class: "btn", text: "اختيار هذا الشخص" });
         choose.addEventListener("click", () => {
           state.preferredStaff = { id: person.id, display_name: person.display_name };
           showStaffSelection(); dialog.close();
         });
         root.replaceChildren(...(photo ? [photo] : []),
           el("h2", { text: person.display_name }),
           el("p", { text: person.specialty || "" }),
           el("p", { text: person.years_experience == null ? "" : "سنوات الخبرة: " + person.years_experience }),
           el("p", { text: person.bio_ar || "" }),
           el("ul", {}, ...person.credentials.map((c) =>
             el("li", { text: [c.title, c.institution, c.year].filter(Boolean).join(" · ") }))),
           el("p", { class: "form-note", text: "الإدارة تؤكد الترشيح حسب التوفر." }), choose);
       } catch (error) { root.replaceChildren(el("p", { text: "تعذر تحميل الملف حاليًا." })); }
     }

     function refreshStaff() {
       window.clearTimeout(staffTimer);
       const revision = ++staffRevision;
       const picker = $("staffPicker"), choices = $("staffChoices");
       picker.hidden = true; choices.replaceChildren();
       state.preferredStaff = null; showStaffSelection();
       const serviceId = Number($("service").value);
       const area = state.areas.find((a) => a.name_ar === $("area").value.trim());
       if (!serviceId || !area) return;
       staffTimer = window.setTimeout(async () => {
         try {
           const people = await api("/staff/?service_id=" + serviceId + "&area_id=" + area.id + "&available=now");
           if (revision !== staffRevision || !people.length) return;
           people.slice(0, 6).forEach((person) => {
             const chip = el("button", { type: "button", class: "staff-chip" });
             const photo = staffPhoto(person.photo_url);
             chip.append(photo || el("span", { class: "staff-initial", text: person.display_name.charAt(0) }),
               el("span", { text: person.display_name + (person.specialty ? " · " + person.specialty : "") }),
               el("small", { text: "متاح الآن" }));
             chip.addEventListener("click", () => openStaffProfile(person.id));
             choices.append(chip);
           });
           picker.hidden = false;
         } catch (error) { /* Staff choices are optional. */ }
       }, 300);
     }

     function renderAreas(areas) {
       state.areas = areas;
       refreshQuote();
       $("areaList").replaceChildren(...areas.map((a) => el("option", { value: a.name_ar })));
     }
   
     /* ------------------------------------------------------------------ */
     /* Form                                                                */
     /* ------------------------------------------------------------------ */
     function clearFieldErrors() {
       document.querySelectorAll(".field-error").forEach((n) => n.remove());
       document.querySelectorAll("[aria-invalid]").forEach((n) => {
         n.removeAttribute("aria-invalid");
         n.removeAttribute("aria-describedby");
       });
     }
   
     function showFieldErrors(fields) {
       let first = null;
   
       for (const [apiField, message] of Object.entries(fields || {})) {
         const input = $(FIELD_TO_INPUT[apiField]);
         if (!input) continue;
   
         const errId = "err-" + input.id;
         input.setAttribute("aria-invalid", "true");
         input.setAttribute("aria-describedby", errId);
         input.closest(".field").append(el("p", { class: "field-error", id: errId, role: "alert", text: message }));
         if (!first) first = input;
       }
   
       if (first) first.focus();
       return Boolean(first);
     }
   
     function buildPayload(form) {
       const f = new FormData(form);
       const serviceId = Number($("service").value);   // "" / Arabic text => 0 / NaN => no id
       const areaText = String(f.get("area") || "").trim();
       const matchedArea = state.areas.find((a) => a.name_ar === areaText);
   
       const payload = {
         name: String(f.get("name") || "").trim(),
         phone: String(f.get("phone") || "").trim(),
         service_id: Number.isInteger(serviceId) && serviceId > 0 ? serviceId : null,
         area_text: areaText,
         consent: $("consent").checked
       };
   
       if (matchedArea) payload.area_id = matchedArea.id;
       if (state.preferredStaff) payload.preferred_staff_id = state.preferredStaff.id;
       payload.address_details = String(f.get("address") || "").trim();
       if (f.get("location_url")) payload.location_url = String(f.get("location_url")).trim();
       if (f.get("date")) payload.preferred_date = f.get("date");
       if (f.get("time")) payload.preferred_time = f.get("time");
       const paymentMethod = String(f.get("payment_method") || "cash");
       payload.payment_method = paymentMethod === "online" ? "online" : "cash";
       const paymentRef = String(f.get("payment_reference") || "").trim();
       if (payload.payment_method === "online" && paymentRef) payload.payment_reference = paymentRef;
       const details = String(f.get("details") || "").trim();
       if (details) payload.details = details;
   
       return payload;
     }
   
     // Same summary as the original prototype (used for copy / WhatsApp)
     function buildSummary(form) {
       const f = new FormData(form);
       const optionText = (id) => { const s = $(id); return s.value ? s.options[s.selectedIndex].text : ""; };
       const brand = (state.site && state.site.brand_name_ar) || "حياة كير";
   
       return [
         "طلب خدمة — " + brand,
         "الاسم: " + f.get("name"),
         "رقم التواصل: " + f.get("phone"),
         "الخدمة: " + optionText("service"),
         "المنطقة: " + f.get("area"),
         "العنوان: " + (f.get("address") || "لم يحدد"),
         "اليوم المفضل: " + (f.get("date") || "لم يحدد"),
         "الوقت: " + (optionText("time") || "لم يحدد"),
         "طريقة الدفع: " + (f.get("payment_method") === "online" ? "دفع إلكتروني (أونلاين)" : "كاش عند الزيارة"),
         "ملاحظات: " + (f.get("details") || "لا توجد"),
         "",
         "ملاحظة: هذا ملخص طلب أولي وليس حجزًا مؤكدًا."
       ].join("\n");
     }
   
     function openWhatsApp(text) {
       const number = state.site && state.site.whatsapp_number;
   
       if (!/^[0-9]{10,15}$/.test(number || "")) {
         alert("واتساب غير متاح حاليًا. استخدم نموذج طلب الخدمة وسنتواصل معك.");
         return;
       }
   
       const url = "https://wa.me/" + number + (text ? "?text=" + encodeURIComponent(text) : "");
       window.open(url, "_blank", "noopener,noreferrer");
     }
   
     function summaryBlock(summaryText) {
       const box = el("textarea", { id: "summary", readonly: "", rows: "9", style: "margin:8px 0" });
       box.value = summaryText;
   
       const copyBtn = el("button", { class: "btn dark", id: "copySummary", type: "button", text: "نسخ الملخص" });
     const hasWhatsapp = hasWhatsappNumber();
     const waBtn = el("button", { class: "btn", id: "sendWhatsApp", type: "button", text: "فتح واتساب" });

     if (hasWhatsapp) waBtn.addEventListener("click", () => openWhatsApp(box.value));
       copyBtn.addEventListener("click", async () => {
         try {
           await navigator.clipboard.writeText(box.value);
           copyBtn.textContent = "تم النسخ";
         } catch (err) {
           box.select();
           document.execCommand("copy");
           copyBtn.textContent = "حاول نسخ النص المحدد";
         }
       });
   
     return [box, el("div", { class: "contact-row" }, copyBtn, ...(hasWhatsapp ? [waBtn] : []))];
     }
   
     function showResult(kind, title, message, summaryText) {
       const result = $("result");
       result.className = "toast" + (kind === "error" ? " error" : "");
       result.style.display = "block";
       result.replaceChildren(
         el("strong", { text: title }),
         el("p", { text: message }),
         ...(summaryText ? summaryBlock(summaryText) : [])
       );
       result.scrollIntoView({ behavior: "smooth", block: "nearest" });
     }
   
     function setSubmitting(on) {
       submitting = on;
       const btn = $("submitBtn");
       btn.disabled = on;
       btn.textContent = on ? "جاري الإرسال..." : "إرسال الطلب";
     }
   
     async function onSubmit(event) {
       event.preventDefault();
       if (submitting) return;                 // double-click protection
   
       const form = event.currentTarget;
       clearFieldErrors();
       $("result").style.display = "none";
   
       const payload = buildPayload(form);
       const summary = buildSummary(form);
   
       // services never loaded (API was unreachable when the page opened)
       if (payload.service_id === null && !state.services.length) {
         showResult("error", "تعذّر إرسال الطلب.",
           "لا نستطيع الاتصال بالخادم حاليًا، وطلبك لم يُسجَّل. " + whatsappFallbackText(),
           summary);
         return;
       }
   
       const wantsAccount = Boolean($("createAccountOpt") && $("createAccountOpt").checked);
       const signupUser = wantsAccount && $("signupUsername") ? $("signupUsername").value.trim() : "";
       const signupPass = wantsAccount && $("signupPassword") ? $("signupPassword").value : "";
       if (wantsAccount && (!signupUser || signupPass.length < 8)) {
         showResult("error", "بيانات الحساب الاختياري ناقصة.", "اكتب اسم مستخدم وكلمة مرور (8 أحرف على الأقل) أو أزل علامة إنشاء الحساب لإرسال الطلب فورًا بدون حساب.");
         return;
       }

       setSubmitting(true);

       try {
         await api("/requests/", { method: "POST", body: payload });
         let accountNote = "";
         if (wantsAccount) {
           try {
             await api("/care/auth/register", {
               method: "POST",
               body: { full_name: payload.name, phone: payload.phone, username: signupUser, password: signupPass }
             });
             accountNote = " كما تم إنشاء حساب متابعة المريض بنجاح باسم المستخدم (" + signupUser + ") — يمكنك الدخول الآن من بوابة متابعة المريض.";
           } catch (regErr) {
             accountNote = " (تم استلام طلب الخدمة بنجاح، لكن تعذر إنشاء الحساب الاختياري: " + (regErr.body?.message || "اسم المستخدم مستخدم بالفعل") + ".)";
           }
         }

         form.reset();
         const optBox = $("optionalSignupBox"); if (optBox) optBox.hidden = true;
         showResult("ok", "تم استلام طلبك.",
           "هنتواصل معاك لتأكيد التفاصيل والموعد. هذا ليس حجزًا مؤكدًا." + accountNote +
             (hasWhatsappNumber() ? " تقدر كمان تنسخ الملخص أو تبعته على واتساب." : ""),
           summary);
       } catch (err) {
         handleSubmitError(err, summary);
       } finally {
         setSubmitting(false);
       }
     }
   
     function handleSubmitError(err, summary) {
       const body = err.body || {};
   
       if (err.status === 422) {
         if (!showFieldErrors(body.fields)) {
           showResult("error", "في بيانات محتاجة مراجعة.", body.message || "راجع الحقول وحاول مرة تانية.");
         }
         return;
       }
   
       if (err.status === 429) {
         const minutes = Math.max(1, Math.ceil((body.retry_after_seconds || 60) / 60));
         showResult("error", "طلبات كتير في وقت قصير.",
           "حاول مرة تانية بعد " + minutes + (minutes === 1 ? " دقيقة." : " دقائق."));
         return;
       }
   
       if (err.status === 404 || err.status === 409) {       // service removed / switched off meanwhile
         showResult("error", "الخدمة دي غير متاحة حاليًا.", "اختار خدمة تانية من القايمة وحاول مرة تانية.");
         api("/services/").then(renderServices).catch(() => {});
         return;
       }
   
       // network down or server error: the request was NOT saved
       showResult("error", "تعذّر إرسال الطلب.",
         "حصلت مشكلة مؤقتة وطلبك لم يُسجَّل. " + whatsappFallbackText(),
         summary);
     }
   
     /* ------------------------------------------------------------------ */
     /* Init                                                                */
     /* ------------------------------------------------------------------ */
     function todayLocalISO() {
       const d = new Date();
       return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
     }
   
     async function loadContent() {
       const [site, services, areas, categories] = await Promise.allSettled([api("/site/"), api("/services/"), api("/areas/"), api("/service-categories/")]);
       state.categories = categories.status === "fulfilled" ? categories.value : [];
   
       if (site.status === "fulfilled") renderSite(site.value); else console.warn("site:", site.reason);
       if (services.status === "fulfilled") renderServices(services.value); else console.warn("services:", services.reason);
       if (areas.status === "fulfilled") renderAreas(areas.value); else console.warn("areas:", areas.reason);
   
       if (site.status !== "fulfilled") renderContact({ whatsapp_number: null });   // still apply launch-mode wording
     }
   
     function init() {
       $("year").textContent = new Date().getFullYear();
       $("date").min = todayLocalISO();                                  // backend rejects past dates

       const form = $("requestForm");
       $("service").addEventListener("change", refreshQuote);
       $("area").addEventListener("input", refreshQuote);
       const syncPaymentBox = () => {
         const online = form.elements.payment_method && form.elements.payment_method.value === "online";
         const box = $("onlinePaymentBox");
         if (box) box.hidden = !online;
       };
       form.addEventListener("change", (e) => {
         if (e.target && e.target.name === "payment_method") syncPaymentBox();
       });
       syncPaymentBox();
       form.addEventListener("reset", () => window.setTimeout(() => { refreshQuote(); syncPaymentBox(); }, 0));
       form.addEventListener("submit", onSubmit);
       form.addEventListener("input", (e) => {                           // clear a field's error as soon as it is edited
         const input = e.target;
         input.removeAttribute("aria-invalid");
         const err = document.getElementById("err-" + input.id);
         if (err) err.remove();
       });
   
       $("closeStaffDialog").addEventListener("click", () => $("staffDialog").close());
       $("waButton").addEventListener("click", () => openWhatsApp(""));

       const launchPublicTriage = () => {
         if (!window.AmanTriage) return;
         window.AmanTriage.open({
           submitLabel: "استخدم الملخص في نموذج طلب الزيارة",
           onComplete: (res) => {
             const sel = $("service");
             if (sel) {
               const opt = [...sel.options].find(o => /طبيب/.test(o.textContent || ""));
               if (opt) sel.value = opt.value;
             }
             const detailsEl = $("details");
             if (detailsEl) detailsEl.value = res.summary.slice(0, 500);
             const reqSec = document.getElementById("request");
             if (reqSec) reqSec.scrollIntoView({ behavior: "smooth" });
             if (res.stability === "deteriorating") {
               showResult("error", "تنبيه طوارئ!", "بناءً على إجاباتك قد تكون الحالة طارئة — اتصل بالإسعاف 123 في مصر فورًا ولا تنتظر مراجعة الطلب.", res.summary);
             }
           }
         });
       };
       const docTriageBtn = $("openDoctorTriage");
       if (docTriageBtn) docTriageBtn.addEventListener("click", launchPublicTriage);
       const heroTriageBtn = $("heroTriageBtn");
       if (heroTriageBtn) heroTriageBtn.addEventListener("click", launchPublicTriage);

       const optCheck = $("createAccountOpt"), optBox = $("optionalSignupBox");
       if (optCheck && optBox) {
         optCheck.addEventListener("change", () => { optBox.hidden = !optCheck.checked; });
       }
       document.querySelectorAll("[data-request-service]").forEach((btn) => {
         btn.addEventListener("click", () => {
           const label = btn.getAttribute("data-request-service") || "";
           const sel = $("service");
           let matched = false;
           if (sel && label) {
             const opt = [...sel.options].find(o => (o.textContent || "").includes(label));
             if (opt) { sel.value = opt.value; matched = true; refreshQuote(); }
           }
           if (!matched) {
             const dEl = $("details");
             if (dEl && !dEl.value.includes(label)) dEl.value = ("طلب خدمة: " + label + (dEl.value ? "\n" + dEl.value : "")).slice(0, 500);
           }
           const reqSec = document.getElementById("request");
           if (reqSec) reqSec.scrollIntoView({ behavior: "smooth" });
         });
       });

       loadContent();
     }
   
     if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
     else init();
   })();
