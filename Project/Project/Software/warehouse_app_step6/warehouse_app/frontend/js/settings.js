// صفحه‌ی تنظیمات (گام ۶): پارامترهای تشخیص، لیفتراک‌ها و کلیدها، کاربران.
// مثل بقیه‌ی فایل‌ها: داده‌ی سرور فقط با textContent وارد صفحه می‌شود. دکمه‌های مدیریتی برای غیرمدیر
// فقط پنهان‌اند (ظاهر)؛ جلوی دسترسی واقعی را سرور با بررسی نقش در هر مسیر می‌گیرد.
(function () {
  "use strict";
  const UI = window.WH_UI;
  if (!UI) { console.error("settings: app.js بارگذاری نشده است"); return; }
  const { api, h, ltr, fmtTime, fmtNum } = UI;
  const $ = (id) => document.getElementById(id);

  const METHODS = ["ORB", "SIFT", "AKAZE", "BRISK"];
  const FILTERS = [["none", "بدون فیلتر"], ["gaussian", "گاوسی"], ["median", "میانه"], ["bilateral", "دوطرفه"], ["clahe", "CLAHE"]];
  const ROLES = [["viewer", "بیننده"], ["operator", "اپراتور"], ["admin", "مدیر"]];
  const POLL_MS = 5000;                      // وضعیت دستگاه‌ها هر ۵ ثانیه تازه می‌شود تا «اعمال شد» دیده شود

  let cur = null;                            // آخرین تنظیمات سرور
  let timer = null;
  let seq = 0;
  let pwUserId = null;

  const isAdmin = () => UI.role() === "admin";
  const canEdit = () => UI.role() === "admin" || UI.role() === "operator";

  function say(id, text, kind) {
    const el = $(id);
    el.textContent = text || "";
    el.className = "s-msg" + (kind ? " " + kind : "");
  }
  const fail = (id, e) => { if (e.status !== 401) say(id, e.message, "err"); };
  const json = (obj) => ({ body: JSON.stringify(obj), headers: { "Content-Type": "application/json" } });

  // دکمه‌ی دو مرحله‌ای برای کارهای خطرناک (بدون confirm مرورگر)
  function confirmButton(label, armedLabel, action, cls) {
    let t = null;
    const b = h("button", { class: "btn small " + (cls || ""), type: "button" }, label);
    b.addEventListener("click", async () => {
      if (!b.dataset.armed) {
        b.dataset.armed = "1";
        b.textContent = armedLabel;
        t = setTimeout(() => { b.dataset.armed = ""; b.textContent = label; }, 4000);
        return;
      }
      clearTimeout(t);
      b.disabled = true;
      try { await action(); } finally { b.disabled = false; b.dataset.armed = ""; b.textContent = label; }
    });
    return b;
  }

  // ---------- پارامترهای تشخیص ----------
  function fillOptions() {
    const m = $("s-method"), f = $("s-filter");
    if (!m.options.length) for (const x of METHODS) m.append(h("option", { value: x }, x));
    if (!f.options.length) for (const [v, t] of FILTERS) f.append(h("option", { value: v }, t));
  }
  function fillForm(s) {
    $("s-method").value = s.method;
    $("s-filter").value = s.filter_name;
    $("s-L").value = s.quant_level;
    $("s-score").value = s.min_score;
    $("s-interval").value = s.send_interval;
    $("s-images").checked = s.send_images;
    const ro = !canEdit();
    for (const id of ["s-method", "s-filter", "s-L", "s-score", "s-interval", "s-images", "s-save", "s-revert"]) $(id).disabled = ro;
    $("s-meta").textContent = "نسخه‌ی تنظیمات: " + s.version +
      (s.updated_by ? " · آخرین تغییر: " + s.updated_by + (s.updated_at ? " در " + fmtTime(s.updated_at) : "") : " · هنوز تغییری داده نشده (مقدار پیش‌فرض)") +
      (ro ? " · فقط‌خواندنی (نقش شما اجازه‌ی تغییر ندارد)" : "");
  }
  function readForm() {
    const L = Number($("s-L").value), sc = Number($("s-score").value), iv = Number($("s-interval").value);
    if (!Number.isInteger(L) || L < 2 || L > 256) throw new Error("L باید عدد صحیح بین ۲ و ۲۵۶ باشد.");
    if (!(sc >= 0 && sc <= 1) || $("s-score").value === "") throw new Error("آستانه‌ی امتیاز باید بین ۰ و ۱ باشد.");
    if (!(iv >= 0.2 && iv <= 60) || $("s-interval").value === "") throw new Error("فاصله‌ی ارسال باید بین ۰٫۲ و ۶۰ ثانیه باشد.");
    return { method: $("s-method").value, filter_name: $("s-filter").value, quant_level: L, min_score: sc,
             send_interval: iv, send_images: $("s-images").checked };
  }

  $("s-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    say("s-msg", "");
    let vals;
    try { vals = readForm(); } catch (e) { say("s-msg", e.message, "err"); return; }
    const diff = {};
    for (const k of Object.keys(vals)) if (!cur || vals[k] !== cur[k]) diff[k] = vals[k];
    if (!Object.keys(diff).length) { say("s-msg", "تغییری برای ذخیره نیست."); return; }
    $("s-save").disabled = true;
    try {
      cur = await api("/api/settings", Object.assign({ method: "PATCH" }, json(diff)));
      fillForm(cur);
      say("s-msg", "ذخیره شد (نسخه‌ی " + cur.version + "). لیفتراک‌های روشن ظرف چند ثانیه آن را می‌گیرند.", "ok");
      refreshDevices();
    } catch (e) { fail("s-msg", e); } finally { $("s-save").disabled = !canEdit(); }
  });
  $("s-revert").addEventListener("click", () => { if (cur) { fillForm(cur); say("s-msg", ""); } });

  // ---------- لیفتراک‌ها ----------
  function cfgPill(d) {
    if (!d.is_active) return h("span", { class: "pill idle" }, "—");
    if (d.applied_version == null) return h("span", { class: "pill idle" }, "هنوز نگرفته");
    if (cur && d.applied_version >= cur.version) return h("span", { class: "pill ok" }, "اعمال شد");
    return h("span", { class: "pill bad" }, "در انتظار");
  }
  function showKey(title, key) {
    $("key-title").textContent = title;
    $("key-value").textContent = key;
    $("key-copied").textContent = "";
    if (!$("key-dialog").open) $("key-dialog").showModal();
  }
  function closeKey() {
    $("key-value").textContent = "";           // کلید بعد از بستن از صفحه پاک می‌شود
    $("key-copied").textContent = "";
    if ($("key-dialog").open) $("key-dialog").close();
  }
  $("key-close").addEventListener("click", closeKey);
  $("key-dialog").addEventListener("close", () => { $("key-value").textContent = ""; });
  $("key-copy").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText($("key-value").textContent);
      $("key-copied").textContent = "کپی شد.";
    } catch (e) {
      const r = document.createRange();         // اگر مرورگر اجازه نداد، متن را انتخاب می‌کنیم تا دستی کپی شود
      r.selectNodeContents($("key-value"));
      const sel = getSelection(); sel.removeAllRanges(); sel.addRange(r);
      $("key-copied").textContent = "متن انتخاب شد؛ Ctrl+C بزنید.";
    }
  });

  async function refreshDevices() {
    const my = seq;
    try {
      const devices = await api("/api/devices");
      if (my !== seq) return;
      renderDevices(devices);
    } catch (e) { if (e.status !== 401) say("s-dev-msg", e.message, "err"); }
  }
  let devSig = "";
  const devCells = new Map();                  // شناسه → { status, seen, cfg }
  function statusPill(d) {
    return !d.is_active ? h("span", { class: "pill bad" }, "ابطال‌شده")
      : d.online ? h("span", { class: "pill ok" }, "آنلاین") : h("span", { class: "pill idle" }, "آفلاین");
  }
  function renderDevices(devices) {
    $("s-devices-empty").hidden = devices.length > 0;
    // اگر فهرست دستگاه‌ها (نام و فعال بودن) عوض نشده، فقط سلول‌های وضعیت درجا تازه می‌شوند؛ سطرها و دکمه‌ها دست نمی‌خورند.
    // پس تازه‌سازی ۵ ثانیه‌ای نه کلیک کاربر را گم می‌کند و نه دکمه‌ی «مطمئنید؟» را پاک می‌کند.
    const sig = devices.map((d) => d.id + ":" + d.name + ":" + d.is_active).join("|");
    if (sig === devSig) {
      for (const d of devices) {
        const c = devCells.get(d.id);
        c.status.replaceChildren(statusPill(d));
        c.seen.replaceChildren(d.last_seen ? ltr(fmtTime(d.last_seen)) : "—");
        c.cfg.replaceChildren(cfgPill(d));
      }
      return;
    }
    devSig = sig;
    devCells.clear();
    const tb = $("s-devices");
    tb.replaceChildren();
    for (const d of devices) {
      const c = { status: h("td", null, statusPill(d)), seen: h("td", null, d.last_seen ? ltr(fmtTime(d.last_seen)) : "—"),
                  cfg: h("td", null, cfgPill(d)) };
      devCells.set(d.id, c);
      const act = h("td", { class: "admin-col" }, h("div", { class: "inline-actions" },
        h("button", { class: "btn small", type: "button", onclick: () => toggleDevice(d) }, d.is_active ? "ابطال" : "فعال‌سازی"),
        confirmButton("تعویض کلید", "مطمئنید؟ کلید قبلی فوراً باطل می‌شود", () => rotateKey(d), "danger")));
      tb.append(h("tr", null, h("td", null, d.name), c.status, c.seen, c.cfg, act));
    }
  }
  async function toggleDevice(d) {
    say("s-dev-msg", "");
    try { await api("/api/devices/" + d.id, Object.assign({ method: "PATCH" }, json({ is_active: !d.is_active }))); refreshDevices(); }
    catch (e) { fail("s-dev-msg", e); }
  }
  async function rotateKey(d) {
    say("s-dev-msg", "");
    try {
      const r = await api("/api/devices/" + d.id + "/rotate-key", { method: "POST" });
      showKey("کلید جدید «" + r.name + "»", r.api_key);
      refreshDevices();
    } catch (e) { fail("s-dev-msg", e); }
  }
  $("s-dev-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const name = $("s-dev-name").value.trim();
    if (!/^[A-Za-z0-9_. -]{2,50}$/.test(name)) { say("s-dev-msg", "نام باید ۲ تا ۵۰ حرف انگلیسی، عدد، فاصله یا _ - . باشد.", "err"); return; }
    say("s-dev-msg", "");
    try {
      const r = await api("/api/devices", Object.assign({ method: "POST" }, json({ name })));
      $("s-dev-name").value = "";
      showKey("کلید «" + r.name + "»", r.api_key);
      refreshDevices();
      UI.reloadDevices();                      // فهرست لیفتراک‌ها در فیلتر تاریخچه تازه شود
    } catch (e) { fail("s-dev-msg", e); }
  });

  // ---------- کاربران (فقط مدیر) ----------
  async function loadUsers() {
    try { renderUsers(await api("/api/users")); } catch (e) { fail("s-user-msg", e); }
  }
  function renderUsers(users) {
    const tb = $("s-users");
    tb.replaceChildren();
    const me = UI.username();
    for (const u of users) {
      const self = u.username === me;          // مدیر نمی‌تواند نقش یا وضعیت خودش را عوض کند (سرور هم رد می‌کند)
      const sel = h("select", { "aria-label": "نقش " + u.username, disabled: self });
      for (const [v, t] of ROLES) sel.append(h("option", { value: v, selected: v === u.role }, t));
      sel.addEventListener("change", () => patchUser(u, { role: sel.value }));
      tb.append(h("tr", null,
        h("td", null, ltr(u.username), self ? h("span", { class: "muted" }, " (شما)") : null),
        h("td", null, sel),
        h("td", null, h("span", { class: "pill " + (u.is_active ? "ok" : "bad") }, u.is_active ? "فعال" : "غیرفعال")),
        h("td", null, h("div", { class: "inline-actions" },
          h("button", { class: "btn small", type: "button", disabled: self, onclick: () => patchUser(u, { is_active: !u.is_active }) },
            u.is_active ? "غیرفعال‌سازی" : "فعال‌سازی"),
          h("button", { class: "btn small", type: "button", onclick: () => openPw(u) }, "رمز جدید")))));
    }
  }
  async function patchUser(u, body) {
    say("s-user-msg", "");
    try { await api("/api/users/" + u.id, Object.assign({ method: "PATCH" }, json(body))); say("s-user-msg", "ذخیره شد.", "ok"); }
    catch (e) { fail("s-user-msg", e); }
    loadUsers();
  }
  $("s-user-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const username = $("s-u-name").value.trim(), password = $("s-u-pass").value;
    if (!/^[A-Za-z0-9_.-]{3,50}$/.test(username)) { say("s-user-msg", "نام کاربری: ۳ تا ۵۰ حرف انگلیسی، عدد یا _ - .", "err"); return; }
    if (password.length < 10) { say("s-user-msg", "رمز عبور حداقل ۱۰ حرف باشد.", "err"); return; }
    say("s-user-msg", "");
    try {
      await api("/api/users", Object.assign({ method: "POST" }, json({ username, password, role: $("s-u-role").value })));
      $("s-u-name").value = ""; $("s-u-role").value = "viewer";
      say("s-user-msg", "کاربر «" + username + "» ساخته شد.", "ok");
      loadUsers();
    } catch (e) { fail("s-user-msg", e); } finally { $("s-u-pass").value = ""; }
  });

  function openPw(u) {
    pwUserId = u.id;
    $("pw-title").textContent = "رمز جدید برای «" + u.username + "»";
    $("pw-input").value = "";
    UI.show($("pw-msg"), "");
    $("pw-dialog").showModal();
    $("pw-input").focus();
  }
  function closePw() { pwUserId = null; $("pw-input").value = ""; if ($("pw-dialog").open) $("pw-dialog").close(); }
  $("pw-cancel").addEventListener("click", closePw);
  $("pw-dialog").addEventListener("close", () => { pwUserId = null; $("pw-input").value = ""; });
  $("pw-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const pw = $("pw-input").value;
    if (pw.length < 10) { UI.show($("pw-msg"), "رمز عبور حداقل ۱۰ حرف باشد."); return; }
    try {
      await api("/api/users/" + pwUserId, Object.assign({ method: "PATCH" }, json({ password: pw })));
      closePw();
      say("s-user-msg", "رمز تغییر کرد.", "ok");
    } catch (e) { if (e.status !== 401) UI.show($("pw-msg"), e.message); }
  });

  // ---------- چرخه‌ی صفحه ----------
  async function load() {
    const my = ++seq;
    fillOptions();
    $("page-settings").classList.toggle("no-admin", !isAdmin());
    for (const id of ["s-msg", "s-dev-msg", "s-user-msg"]) say(id, "");
    try {
      cur = await api("/api/settings");
      if (my !== seq) return;
      fillForm(cur);
    } catch (e) { fail("s-msg", e); }
    refreshDevices();
    if (isAdmin()) loadUsers();
    clearTimeout(timer);
    const tick = () => {
      if (my !== seq) return;
      if (!document.hidden) refreshDevices();
      timer = setTimeout(tick, POLL_MS);
    };
    timer = setTimeout(tick, POLL_MS);
  }
  function stop() { seq++; clearTimeout(timer); timer = null; }
  function reset() {                           // با خروج از حساب، داده‌ی کاربر قبلی در صفحه نماند
    stop();
    cur = null;
    $("s-devices").replaceChildren();
    devSig = "";
    devCells.clear();
    $("s-users").replaceChildren();
    $("s-form").reset();
    $("s-meta").textContent = "";
    for (const id of ["s-msg", "s-dev-msg", "s-user-msg"]) say(id, "");
    closeKey();
    closePw();
  }
  UI.registerView("settings", { el: "page-settings", nav: "nav-settings", load, stop, reset });
})();
