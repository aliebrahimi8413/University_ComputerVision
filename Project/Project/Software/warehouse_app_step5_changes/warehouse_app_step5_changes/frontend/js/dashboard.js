// داشبورد (گام ۵): شاخص‌ها، نمودارها و جدول‌ها از GET /api/stats.
// مثل app.js: داده‌ی سرور فقط با textContent وارد صفحه می‌شود (نه innerHTML). Chart.js روی canvas می‌کشد، پس CSP عوض نمی‌شود.
(function () {
  "use strict";
  const UI = window.WH_UI;
  if (!UI || !window.Chart) { console.error("dashboard: app.js یا Chart.js بارگذاری نشده است"); return; }
  const { api, h, ltr, fmtTime, fmtNum, show } = UI;
  const $ = (id) => document.getElementById(id);

  const REFRESH_MS = 30000;
  const RANGES = { "24h": 24 * 3600e3, "7d": 7 * 24 * 3600e3, "30d": 30 * 24 * 3600e3 };
  const charts = {};
  let timer = null;
  let seq = 0;
  let last = null;                       // آخرین پاسخ، برای ترسیم دوباره‌ی نمودارها هنگام تغییر حالت تیره/روشن
  let devicesFilled = false;

  // اعداد و تاریخ داخل متن فارسی را در یک «جزیره‌ی چپ‌به‌راست» می‌گذاریم تا ترتیبشان به‌هم نریزد
  const LTR = (s) => "\u2066" + s + "\u2069";
  const pct = (v) => (v == null ? "—" : (v * 100).toFixed(1) + "٪");
  const two = (n) => String(n).padStart(2, "0");
  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

  // ---------- درخواست ----------
  function query() {
    const q = new URLSearchParams();
    const r = $("d-range").value;
    if (RANGES[r]) q.set("date_from", new Date(Date.now() - RANGES[r]).toISOString());
    if ($("d-device").value) q.set("device_id", $("d-device").value);
    q.set("tz_offset", String(-new Date().getTimezoneOffset()));      // دقیقه‌ی اختلاف با UTC (ایران: ۲۱۰)
    return q.toString();
  }

  async function load() {
    const my = ++seq;
    show($("d-error"), "");
    try {
      const data = await api("/api/stats?" + query());
      if (my !== seq) return;
      last = data;
      render(data);
    } catch (e) {
      if (my !== seq || e.status === 401) return;
      show($("d-error"), e.message);
    }
  }

  // ---------- نمایش ----------
  function render(d) {
    const t = d.totals;
    $("k-total").textContent = LTR(t.total);
    $("k-last").textContent = t.last_event ? "آخرین: " + LTR(fmtTime(t.last_event)) : "";
    $("k-rate").textContent = pct(t.success_rate);
    $("k-found").textContent = t.total ? LTR(t.found) + " موفق، " + LTR(t.not_found) + " ناموفق" : "";
    $("k-ms").textContent = t.avg_ms == null ? "—" : LTR(fmtNum(t.avg_ms, 1) + " ms");
    $("k-p95").textContent = t.p95_ms == null ? "" : "میانه " + LTR(fmtNum(t.p50_ms, 1)) + " · ۹۵٪ زیر " + LTR(fmtNum(t.p95_ms, 1));
    $("k-score").textContent = t.avg_score == null ? "—" : fmtNum(t.avg_score, 3);
    const active = d.devices.filter((x) => x.is_active);
    const online = active.filter((x) => x.online).length;
    $("k-online").textContent = LTR(online) + " از " + LTR(active.length);
    $("k-online-sub").textContent = "";
    show($("d-note"), d.truncated ? "تعداد رکوردها از سقف خواندن بیشتر است؛ آمار روی جدیدترین ۲۰۰٬۰۰۰ رکورد حساب شده است." : "");

    fillDeviceSelect(d.devices);
    renderCharts(d);
    renderConfigs(d.configs);
    renderDevices(d.devices);
  }

  function fillDeviceSelect(devices) {
    if (devicesFilled) return;                                   // فقط بار اول (تا انتخاب کاربر نپرد)
    const sel = $("d-device");
    for (const dv of devices) sel.append(h("option", { value: dv.id }, dv.name));
    devicesFilled = true;
  }

  function renderConfigs(configs) {
    const tb = $("d-configs");
    tb.replaceChildren();
    $("d-configs-empty").hidden = configs.length > 0;
    for (const c of configs) {
      tb.append(h("tr", null,
        h("td", null, ltr(c.method)), h("td", null, ltr(c.filter_name)),
        h("td", null, ltr(c.quant_level == null ? "—" : c.quant_level)),
        h("td", null, ltr(c.total)), h("td", null, ltr(pct(c.success_rate))),
        h("td", null, ltr(fmtNum(c.avg_ms, 1))), h("td", null, ltr(fmtNum(c.avg_score, 3)))));
    }
  }

  function renderDevices(devices) {
    const tb = $("d-devices");
    tb.replaceChildren();
    $("d-devices-empty").hidden = devices.length > 0;
    for (const dv of devices) {
      // وضعیت هم با رنگ و هم با متن (فقط رنگ نیست)
      const st = !dv.is_active ? ["باطل‌شده", "bad"] : dv.online ? ["آنلاین", "ok"] : ["آفلاین", "idle"];
      tb.append(h("tr", null,
        h("td", null, dv.name),
        h("td", null, h("span", { class: "pill " + st[1] }, st[0])),
        h("td", null, dv.last_seen ? ltr(fmtTime(dv.last_seen)) : "هرگز"),
        h("td", null, ltr(dv.total)), h("td", null, ltr(pct(dv.success_rate)))));
    }
  }

  // ---------- نمودارها ----------
  function theme() {
    return {
      found: css("--series-1"), bad: css("--series-2"), text: css("--text"), muted: css("--muted"),
      grid: css("--border"), surface: css("--surface"),
      font: getComputedStyle(document.body).fontFamily,
      motion: !window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    };
  }

  function baseOptions(c) {
    return {
      responsive: true, maintainAspectRatio: false, animation: c.motion ? { duration: 300 } : false,
      plugins: {
        legend: { rtl: true, textDirection: "rtl", labels: { color: c.text, font: { family: c.font }, boxWidth: 12, boxHeight: 12 } },
        tooltip: { rtl: true, textDirection: "rtl", titleFont: { family: c.font }, bodyFont: { family: c.font } },
      },
    };
  }

  function axes(c, yTitle) {
    return {
      x: { grid: { display: false }, border: { color: c.grid }, ticks: { color: c.muted, font: { family: c.font }, maxRotation: 0, autoSkip: true, maxTicksLimit: 12 } },
      y: { beginAtZero: true, grid: { color: c.grid }, border: { display: false },
           ticks: { color: c.muted, font: { family: c.font }, precision: 0 },
           title: yTitle ? { display: true, text: yTitle, color: c.muted, font: { family: c.font } } : undefined },
    };
  }

  function put(id, config) {
    if (charts[id]) { charts[id].destroy(); }
    charts[id] = new Chart($(id), config);
  }

  function bucketLabel(iso, bucket) {
    const x = new Date(iso);
    const day = `${two(x.getMonth() + 1)}/${two(x.getDate())}`;
    return bucket === "hour" ? `${day} ${two(x.getHours())}:00` : day;
  }

  function renderCharts(d) {
    const c = theme();
    Chart.defaults.font.family = c.font;
    Chart.defaults.locale = "en-US";                      // ارقام لاتین، هماهنگ با بقیه‌ی صفحه

    // ۱) زمان: ستون انباشته‌ی موفق/ناموفق
    const labels = d.timeline.map((p) => bucketLabel(p.start, d.bucket));
    const stackOpts = { ...baseOptions(c), scales: { ...axes(c, d.bucket === "hour" ? "در هر ساعت" : "در هر روز") } };
    stackOpts.scales.x.stacked = true;
    stackOpts.scales.y.stacked = true;
    stackOpts.interaction = { mode: "index", intersect: false };
    put("c-timeline", {
      type: "bar",
      data: { labels, datasets: [
        { label: "پیدا شد", data: d.timeline.map((p) => p.found), backgroundColor: c.found, borderColor: c.surface, borderWidth: 1, borderRadius: 2 },
        { label: "پیدا نشد", data: d.timeline.map((p) => p.not_found), backgroundColor: c.bad, borderColor: c.surface, borderWidth: 1, borderRadius: 2 },
      ] },
      options: stackOpts,
    });
    $("c-timeline").setAttribute("aria-label", "نمودار تشخیص‌ها در طول زمان: " + d.totals.found + " موفق و " + d.totals.not_found + " ناموفق");

    // ۲) سهم نتیجه‌ها: دونات
    put("c-share", {
      type: "doughnut",
      data: { labels: ["پیدا شد", "پیدا نشد"], datasets: [{ data: [d.totals.found, d.totals.not_found],
        backgroundColor: [c.found, c.bad], borderColor: c.surface, borderWidth: 2 }] },
      options: { ...baseOptions(c), cutout: "62%" },
    });
    $("c-share").setAttribute("aria-label", "سهم نتیجه‌ها: نرخ موفقیت " + pct(d.totals.success_rate));

    // ۳) توزیع زمان پردازش
    const hist = d.ms_histogram;
    const hl = hist.counts.map((_, i) => {
      const lastBin = i === hist.counts.length - 1;
      return LTR(lastBin ? hist.edges[i] + "+" : hist.edges[i] + "–" + hist.edges[i + 1]);
    });
    const histOpts = { ...baseOptions(c), scales: { ...axes(c, "تعداد") } };
    histOpts.plugins.legend = { display: false };
    put("c-ms", {
      type: "bar",
      data: { labels: hl, datasets: [{ label: "تعداد", data: hist.counts, backgroundColor: c.found, borderRadius: 3, borderWidth: 0 }] },
      options: histOpts,
    });
    $("c-ms").setAttribute("aria-label", "توزیع زمان پردازش به میلی‌ثانیه");
  }

  // ---------- چرخه‌ی زندگی ----------
  function start() {
    stop();
    load();
    timer = setInterval(() => { if (!document.hidden) load(); }, REFRESH_MS);
  }
  function stop() {
    clearInterval(timer);
    timer = null;
    seq++;                                                        // پاسخ‌های در راه را نادیده بگیر
  }
  function reset() {                                              // با خروج کاربر: داده‌ها پاک شود
    stop();
    last = null;
    devicesFilled = false;
    const sel = $("d-device");
    while (sel.options.length > 1) sel.remove(1);
    for (const k of Object.keys(charts)) { charts[k].destroy(); delete charts[k]; }
  }

  $("d-range").addEventListener("change", load);
  $("d-device").addEventListener("change", load);
  $("d-refresh").addEventListener("click", load);
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { if (last && timer) renderCharts(last); });

  UI.registerView("dashboard", { el: "page-dashboard", nav: "nav-dashboard", load: start, stop, reset });
})();
