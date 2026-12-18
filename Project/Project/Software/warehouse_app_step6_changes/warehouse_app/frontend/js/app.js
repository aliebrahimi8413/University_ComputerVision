// رابط وب گام ۴: ورود و تاریخچه. بدون فریم‌ورک و بدون مرحله‌ی build.
// نکته‌ی امنیتی: همه‌ی داده‌های سرور فقط با textContent/createTextNode وارد صفحه می‌شوند (هرگز innerHTML)،
// تا حتی اگر در پایگاه داده متنی مخرب باشد، اجرا نشود (جلوگیری از XSS).
(function () {
  "use strict";

  const API = (window.WH_CONFIG && window.WH_CONFIG.apiBase) || "http://127.0.0.1:8000";
  const SESSION_KEY = "wh_session";
  const ROLE_FA = { admin: "مدیر", operator: "اپراتور", viewer: "بیننده" };
  const CSV_MAX_ROWS = 5000;
  const $ = (id) => document.getElementById(id);

  // ---------- ابزارهای کوچک ----------
  function h(tag, props, ...kids) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(props || {})) {
      if (v == null || v === false) continue;
      if (k === "class") el.className = v;
      else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? "" : v);
    }
    for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid);
    return el;
  }
  const two = (n) => String(n).padStart(2, "0");
  function fmtTime(iso) {
    const d = new Date(iso);
    if (isNaN(d)) return "—";
    return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())} ${two(d.getHours())}:${two(d.getMinutes())}:${two(d.getSeconds())}`;
  }
  const fmtNum = (v, digits) => (v == null ? "—" : Number(v).toFixed(digits));
  const ltr = (text) => h("span", { class: "num" }, String(text));
  function show(el, text) { el.textContent = text; el.hidden = !text; }

  // ---------- نشست ----------
  // توکن در sessionStorage می‌ماند (با بستن تب پاک می‌شود). هزینه‌اش: اگر XSS رخ دهد توکن قابل خواندن است؛
  // به همین دلیل CSP سخت‌گیرانه و نبود innerHTML. جایگزین: کوکی HttpOnly (نیازمند تغییر بک‌اند).
  function jwtExp(token) {
    try {
      const payload = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
      return JSON.parse(atob(payload)).exp || null;   // فقط برای تجربه‌ی کاربری؛ اعتبار را سرور بررسی می‌کند
    } catch (e) { return null; }
  }
  function getSession() {
    try {
      const s = JSON.parse(sessionStorage.getItem(SESSION_KEY));
      if (!s || !s.token) return null;
      if (s.exp && s.exp * 1000 <= Date.now()) { sessionStorage.removeItem(SESSION_KEY); return null; }
      return s;
    } catch (e) { return null; }
  }
  const setSession = (s) => sessionStorage.setItem(SESSION_KEY, JSON.stringify(s));
  let expiryTimer = null;

  function endSession(message) {
    sessionStorage.removeItem(SESSION_KEY);
    clearTimeout(expiryTimer);
    if (currentView && views[currentView].stop) views[currentView].stop();
    currentView = null;
    for (const v of Object.values(views)) if (v.reset) v.reset();     // داده‌ی کاربر قبلی در صفحه نماند
    closeDetail();
    showLogin(message);
  }
  function armExpiryTimer(s) {
    clearTimeout(expiryTimer);
    if (!s.exp) return;
    const ms = Math.min(s.exp * 1000 - Date.now(), 2147000000);
    expiryTimer = setTimeout(() => endSession("مدت نشست (۱۵ دقیقه) تمام شد؛ دوباره وارد شوید."), Math.max(ms, 0));
  }

  // ---------- ارتباط با API ----------
  class ApiError extends Error {
    constructor(status, message) { super(message); this.status = status; }
  }
  async function api(path, opts) {
    const { method = "GET", body, headers = {}, raw = false } = opts || {};
    const s = getSession();
    const hdrs = Object.assign({}, headers);
    if (s) hdrs.Authorization = "Bearer " + s.token;
    let res;
    try {
      res = await fetch(API + path, { method, headers: hdrs, body });
    } catch (e) {
      throw new ApiError(0, "ارتباط با سرور برقرار نشد. آیا سرور (uvicorn) روشن است؟");
    }
    if (res.status === 401 && s) {                  // توکن منقضی یا باطل شده
      endSession("نشست شما تمام شد؛ دوباره وارد شوید.");
      throw new ApiError(401, "نشست تمام شد");
    }
    if (!res.ok) {
      let msg = "خطای سرور (کد " + res.status + ")";
      try {
        const j = await res.json();
        if (typeof j.detail === "string") msg = j.detail;
        else if (Array.isArray(j.detail)) msg = "ورودی نامعتبر است";
      } catch (e) { /* پاسخ JSON نبود */ }
      throw new ApiError(res.status, msg);
    }
    if (raw) return res;
    return res.status === 204 ? null : res.json();
  }

  // ---------- ورود / خروج ----------
  function showLogin(message) {
    $("view-app").hidden = true;
    $("view-login").hidden = false;
    $("password").value = "";
    show($("login-msg"), message || "");
    $("username").focus();
  }
  function showApp(s) {
    $("view-login").hidden = true;
    $("view-app").hidden = false;
    $("who-name").textContent = s.username;
    $("who-role").textContent = ROLE_FA[s.role] || s.role;
    armExpiryTimer(s);
  }

  $("login-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const username = $("username").value.trim();
    const password = $("password").value;
    if (!username || !password) { show($("login-msg"), "نام کاربری و رمز عبور را وارد کنید."); return; }
    const btn = $("login-btn");
    btn.disabled = true;
    show($("login-msg"), "");
    try {
      const data = await api("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({ username, password }).toString(),
      });
      const s = { token: data.access_token, role: data.role, username, exp: jwtExp(data.access_token) };
      setSession(s);
      await enterApp(s);
    } catch (e) {
      show($("login-msg"), e.message);
    } finally {
      btn.disabled = false;
      $("password").value = "";
    }
  });
  $("logout-btn").addEventListener("click", () => endSession(""));

  // ---------- تاریخچه ----------
  const state = { page: 1, pageSize: 20, total: 0, filters: {} };
  let loadSeq = 0;

  function readFilters() {
    return {
      from: $("f-from").value, to: $("f-to").value, device: $("f-device").value,
      method: $("f-method").value.trim(), found: $("f-found").value,
    };
  }
  function buildQuery(f, limit, offset) {
    const q = new URLSearchParams();
    if (f.from) q.set("date_from", new Date(f.from).toISOString());   // ساعت محلی کاربر → UTC
    if (f.to) q.set("date_to", new Date(f.to).toISOString());
    if (f.device) q.set("device_id", f.device);
    if (f.method) q.set("method", f.method);
    if (f.found) q.set("found", f.found);
    q.set("limit", String(limit));
    q.set("offset", String(offset));
    return q.toString();
  }
  const fetchPage = (f, limit, offset) => api("/api/detections?" + buildQuery(f, limit, offset));

  async function loadHistory() {
    const seq = ++loadSeq;
    show($("error"), "");
    $("summary").textContent = "در حال بارگذاری…";
    try {
      const data = await fetchPage(state.filters, state.pageSize, (state.page - 1) * state.pageSize);
      if (seq !== loadSeq) return;                      // درخواست جدیدتری شروع شده است
      state.total = data.total;
      const pages = Math.max(1, Math.ceil(state.total / state.pageSize));
      if (state.page > pages) { state.page = pages; return loadHistory(); }
      renderRows(data.items);
      $("summary").textContent = state.total + " مورد";
      $("page-info").textContent = "صفحه " + state.page + " از " + pages;
      $("prev").disabled = state.page <= 1;
      $("next").disabled = state.page >= pages;
    } catch (e) {
      if (seq !== loadSeq || e.status === 401) return;
      $("summary").textContent = "";
      show($("error"), e.message);
    }
  }

  function renderRows(items) {
    const tbody = $("rows");
    tbody.replaceChildren();
    $("empty").hidden = items.length > 0;
    for (const d of items) {
      const tr = h("tr", { tabindex: "0", "aria-label": "جزئیات تشخیص " + d.id });
      const open = () => openDetail(d);
      tr.addEventListener("click", open);
      tr.addEventListener("keydown", (e) => { if (e.key === "Enter") open(); });
      tr.append(
        h("td", null, ltr(fmtTime(d.time))),
        h("td", null, d.device_name),
        h("td", null, ltr(d.method)),
        h("td", null, ltr(d.filter_name)),
        h("td", null, ltr(d.quant_level == null ? "—" : d.quant_level)),
        h("td", null, h("span", { class: "pill " + (d.found ? "ok" : "bad") }, d.found ? "پیدا شد" : "پیدا نشد")),
        h("td", null, ltr(fmtNum(d.score, 3))),
        h("td", null, ltr(fmtNum(d.scale, 2))),
        h("td", null, ltr(fmtNum(d.angle, 1))),
        h("td", null, ltr(fmtNum(d.ms, 1))),
        h("td", null, d.has_image ? "🖼" : "—"),
      );
      tbody.append(tr);
    }
  }

  $("filters").addEventListener("submit", (ev) => {
    ev.preventDefault();
    state.filters = readFilters();
    state.page = 1;
    loadHistory();
  });
  $("f-reset").addEventListener("click", () => {
    $("filters").reset();
    state.filters = {};
    state.page = 1;
    loadHistory();
  });
  $("page-size").addEventListener("change", () => {
    state.pageSize = Number($("page-size").value);
    state.page = 1;
    loadHistory();
  });
  $("prev").addEventListener("click", () => { state.page -= 1; loadHistory(); });
  $("next").addEventListener("click", () => { state.page += 1; loadHistory(); });

  async function loadDevices() {
    try {
      const devices = await api("/api/devices");
      const sel = $("f-device");
      while (sel.options.length > 1) sel.remove(1);       // بعد از ورود دوباره، گزینه‌ها تکرار نشوند
      for (const d of devices) sel.append(h("option", { value: d.id }, d.name));
    } catch (e) { /* فیلتر لیفتراک اختیاری است */ }
  }

  // ---------- خروجی CSV (در مرورگر، با همان فیلترهای اعمال‌شده) ----------
  function csvCell(v) {
    if (v == null) return "";
    if (typeof v === "string") {
      if (/^[=+\-@\t\r]/.test(v)) v = "'" + v;           // جلوگیری از CSV injection در Excel
      return '"' + v.replace(/"/g, '""') + '"';
    }
    return String(v);
  }
  $("export-btn").addEventListener("click", async () => {
    const btn = $("export-btn");
    btn.disabled = true;
    show($("error"), "");
    try {
      const rows = [];
      for (let offset = 0; rows.length < CSV_MAX_ROWS; offset += 200) {
        const page = await fetchPage(state.filters, 200, offset);
        rows.push(...page.items);
        if (offset + 200 >= page.total || page.items.length === 0) break;
      }
      const head = ["id", "time", "device", "method", "filter", "L", "found", "cx", "cy", "angle", "scale", "score", "ms"];
      const lines = [head.join(",")];
      for (const d of rows) {
        lines.push([d.id, d.time, d.device_name, d.method, d.filter_name, d.quant_level, d.found,
                    d.cx, d.cy, d.angle, d.scale, d.score, d.ms].map(csvCell).join(","));
      }
      const blob = new Blob(["\ufeff" + lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = h("a", { href: url, download: "detections.csv" });
      document.body.append(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      $("summary").textContent = rows.length + " ردیف در فایل CSV ذخیره شد" +
        (rows.length >= CSV_MAX_ROWS ? " (سقف " + CSV_MAX_ROWS + " ردیف)" : "");
    } catch (e) {
      if (e.status !== 401) show($("error"), e.message);
    } finally {
      btn.disabled = false;
    }
  });

  // ---------- جزئیات و حذف ----------
  const dlg = $("detail");
  let imageUrl = null;
  let detailSeq = 0;
  let deleteTimer = null;

  function resetDeleteButton() {
    clearTimeout(deleteTimer);
    const b = $("detail-delete");
    b.textContent = "حذف این تشخیص";
    b.dataset.armed = "";
  }
  function closeDetail() {
    detailSeq++;
    resetDeleteButton();
    if (imageUrl) { URL.revokeObjectURL(imageUrl); imageUrl = null; }
    if (dlg.open) dlg.close();
  }
  $("detail-close").addEventListener("click", closeDetail);
  dlg.addEventListener("close", () => {
    if (imageUrl) { URL.revokeObjectURL(imageUrl); imageUrl = null; }
    resetDeleteButton();
  });

  async function openDetail(d) {
    const seq = ++detailSeq;
    resetDeleteButton();
    show($("detail-msg"), "");
    $("detail-title").textContent = "تشخیص شماره‌ی " + d.id;
    const dl = $("detail-fields");
    dl.replaceChildren();
    const rows = [
      ["زمان", fmtTime(d.time)], ["دریافت در سرور", fmtTime(d.received_at)], ["لیفتراک", d.device_name],
      ["روش", d.method], ["فیلتر", d.filter_name], ["سطح کمی‌سازی (L)", d.quant_level == null ? "—" : d.quant_level],
      ["نتیجه", d.found ? "پیدا شد" : "پیدا نشد"], ["مرکز (cx, cy)", d.cx == null ? "—" : fmtNum(d.cx, 1) + " ، " + fmtNum(d.cy, 1)],
      ["زاویه", fmtNum(d.angle, 2)], ["مقیاس", fmtNum(d.scale, 3)], ["امتیاز", fmtNum(d.score, 3)], ["زمان پردازش (ms)", fmtNum(d.ms, 1)],
    ];
    for (const [k, v] of rows) dl.append(h("dt", null, k), h("dd", null, ltr(v)));
    $("detail-delete").hidden = (getSession() || {}).role !== "admin";
    $("detail-delete").dataset.id = d.id;

    const box = $("detail-image");
    box.replaceChildren(d.has_image ? "در حال بارگذاری عکس…" : "عکسی ثبت نشده است");
    if (!dlg.open) dlg.showModal();
    if (!d.has_image) return;
    try {
      // عکس هدر Authorization می‌خواهد؛ پس با fetch می‌گیریم و به blob تبدیل می‌کنیم (تگ img ساده نمی‌تواند توکن بفرستد)
      const res = await api("/api/detections/" + d.id + "/image", { raw: true });
      const blob = await res.blob();
      if (seq !== detailSeq) return;
      if (imageUrl) URL.revokeObjectURL(imageUrl);
      imageUrl = URL.createObjectURL(blob);
      box.replaceChildren(h("img", { src: imageUrl, alt: "عکس تشخیص " + d.id }));
    } catch (e) {
      if (seq === detailSeq && e.status !== 401) box.replaceChildren("عکس بارگذاری نشد: " + e.message);
    }
  }

  // حذف: دو مرحله‌ای و داخل خود صفحه (بدون confirm مرورگر)؛ سرور هم نقش مدیر را دوباره بررسی می‌کند
  $("detail-delete").addEventListener("click", async (ev) => {
    const b = ev.currentTarget;
    if (!b.dataset.armed) {
      b.dataset.armed = "1";
      b.textContent = "مطمئنید؟ دوباره بزنید (برگشت‌ناپذیر)";
      deleteTimer = setTimeout(resetDeleteButton, 4000);
      return;
    }
    b.disabled = true;
    try {
      await api("/api/detections/" + b.dataset.id, { method: "DELETE" });
      closeDetail();
      loadHistory();
    } catch (e) {
      if (e.status !== 401) show($("detail-msg"), e.message);
      resetDeleteButton();
    } finally {
      b.disabled = false;
    }
  });

  // ---------- صفحه‌ها (مسیریابی با #hash) ----------
  const views = {};            // نام → { el, nav, load(), stop() }  (dashboard.js خودش را ثبت می‌کند)
  views.history = { el: "page-history", nav: "nav-history", load: () => { loadHistory(); }, stop() {} };
  let currentView = null;

  function route() {
    if (!getSession()) return;
    const name = (location.hash || "").replace("#", "");
    const next = views[name] ? name : "dashboard";
    if (currentView && currentView !== next && views[currentView].stop) views[currentView].stop();
    for (const [n, v] of Object.entries(views)) {
      $(v.el).hidden = n !== next;
      $(v.nav).classList.toggle("active", n === next);
      if (n === next) $(v.nav).setAttribute("aria-current", "page"); else $(v.nav).removeAttribute("aria-current");
    }
    if (currentView !== next) { currentView = next; views[next].load(); }
  }
  window.addEventListener("hashchange", route);

  // ابزارهایی که dashboard.js از آن‌ها استفاده می‌کند
  window.WH_UI = Object.freeze({
    api, h, ltr, fmtTime, fmtNum, show,
    role: () => (getSession() || {}).role,
    username: () => (getSession() || {}).username,
    registerView(name, view) { views[name] = view; },
    reloadDevices: () => loadDevices(),
  });

  // ---------- شروع ----------
  async function enterApp(s) {
    showApp(s);
    try {                                       // نقش و وضعیت را از سرور تازه می‌کنیم (نقش در پایگاه داده است)
      const me = await api("/api/auth/me");
      s.role = me.role; s.username = me.username;
      setSession(s);
      showApp(s);
    } catch (e) { return; }                     // اگر 401 بود، endSession قبلاً صفحه‌ی ورود را نشان داده
    state.filters = {};
    state.page = 1;
    currentView = null;
    loadDevices();
    route();
  }

  // dashboard.js بعد از این فایل بارگذاری می‌شود؛ شروع را تا پایان بارگذاری همه‌ی اسکریپت‌ها عقب می‌اندازیم
  document.addEventListener("DOMContentLoaded", () => {
    const existing = getSession();
    if (existing) enterApp(existing); else showLogin("");
  });
})();
