"use strict";
// Each tab keeps its own results in memory. The offline file contains masked examples.
function createDashboard(DATA) {
  const $ = (sel) => document.querySelector(sel);
  const all = (sel) => Array.from(document.querySelectorAll(sel));
  const esc = (x) =>
    String(x ?? "").replace(
      /[&<>"']/g,
      (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
    );
  const num = (n) => n.toLocaleString("en-US");
  const percent = (a, b) => (b ? ((100 * a) / b).toFixed(1) + "%" : "—");
  const keys = ["ALL", "ALLOW", "REVIEW", "REJECT"];
  const colors = ["#3e60ec", "#10ad85", "#f5a930", "#ef6475"];
  const site = "https://github.com/JiaruiCao7/sms-number-preflight";
  let chinese = false;
  const t = (en, zh) => (chinese ? zh : en);
  const titles = {
    home: ["Overview", "总览"],
    log: ["Request log", "请求记录"],
    check: ["Number check", "单号检查"],
    batch: ["Batch check", "批量检查"],
    risk: ["Batch risk", "批次风险"],
    cost: ["Delivery & cost", "送达与费用"],
    bench: ["Benchmarks", "方案对比"],
    rules: ["Rulebook", "规则说明"],
  };
  const reasons = {
    UNCHANGED: ["Passed all checks", "原样通过"],
    BAD_SYNTAX: ["Format mismatch", "格式不符"],
    HK_FIXED_ROUTE: ["Fixed line restricted", "通道限制固网"],
    ROUTE_FORMAT: ["Route format mismatch", "路由格式不符"],
    HK_EXTRA_ZERO: ["Extra leading zero", "前导零多余"],
    STALE_SNAPSHOT: ["Expired rule snapshot", "规则已过期"],
    RESERVED_BLOCK: ["Reserved range", "保留号段"],
    NANP_NXX: ["Invalid NANP structure", "北美号码结构冲突"],
    NPA_UNREVIEWED: ["Unreviewed area code", "区号待核实"],
    NON_GEOGRAPHIC: ["Service number", "非地理服务号"],
    REGION_REQUIRED: ["Missing default region", "缺少默认地区"],
    ORIGIN_REQUIRED: ["Missing dialling origin", "缺少拨号来源地"],
    PARSE_CHANGED_INPUT: ["Parser changed digits", "解析改变了数字"],
    PLAN_UNCONFIRMED: ["Unconfirmed range", "号段待确认"],
    BAD_CC_START: ["Calling code required", "呼叫码错误"],
    OVER_15: ["Over 15 digits", "超过 15 位"],
    SHORT_OR_SPECIAL: ["Short or incomplete", "短码或不完整号码"],
    HK_SPECIAL_OR_LENGTH: ["HK service or length", "香港特殊号码或长度"],
    REGION_CONFLICT: ["Region conflict", "地区冲突"],
    REGION_UNREVIEWED: ["Unreviewed region", "地区待核实"],
    BLOCK_PENDING: ["Pending allocation", "分配尚未生效"],
    IDD_IN_NATIONAL: ["International prefix", "含国际拨号前缀"],
    SOURCE_CONFLICT: ["Conflicting sources", "证据冲突"],
    UNPINNED_METADATA: ["Metadata version mismatch", "元数据版本不符"],
    IDD_MISMATCH: ["Wrong access prefix", "拨号前缀不符"],
    UNKNOWN_MODE: ["Unknown input mode", "未知格式"],
    ROUTE_UNKNOWN: ["Unknown route", "路由待确认"],
    BAD_RECORD: ["Malformed record", "记录格式错误"],
    OUT_OF_SCOPE: ["Special service", "特殊服务"],
    PARSE_UNCERTAIN: ["Unclear numbering plan", "无法确定编号计划"],
    MISSING_OR_NOT_TEXT: ["Missing or non-text", "空值或非文本"],
    NANP_LENGTH: ["Incomplete NANP format", "北美号码长度异常"],
    NATIONAL_LENGTH_UNCERTAIN: ["National length unclear", "国内号码长度待核实"],
    FIXED_UNCORROBORATED: ["Unconfirmed fixed line", "固网属性待核实"],
    SERVICE_OR_UNKNOWN_TYPE: ["Unconfirmed type", "类型待确认"],
  };
  const regions = {
    HK: ["Hong Kong", "中国香港"],
    MY: ["Malaysia", "马来西亚"],
    CN: ["China", "中国内地"],
    US: ["United States", "美国"],
    CA: ["Canada", "加拿大"],
    PR: ["Puerto Rico", "波多黎各"],
    IT: ["Italy", "意大利"],
    "001": ["Global service", "全球服务"],
  };
  const namesCN = [
    "香港号码中间的 0",
    "纯数字接口收到加号",
    "加号接口接收加号",
    "下游只收纯数字",
    "香港固网模拟通道",
    "香港固网受限通道",
    "香港多余的 0",
    "马来西亚国内格式",
    "马来西亚国际格式",
    "马来西亚加号格式",
    "马来西亚国际拨号",
    "马来西亚较长号段",
    "意大利有效前导零",
    "美国",
    "加拿大",
    "波多黎各 787",
    "波多黎各 939",
    "模拟携号转网",
    "过期快照",
    "待核实区号",
    "虚构保留号段",
    "北美交换码",
    "全球服务号",
    "多余国内前缀",
    "缺失地区",
  ];
  const label = (key) =>
    t(
      ...{
        ALL: ["Total checks", "检查总数"],
        ALLOW: ["Allowed", "放行"],
        REVIEW: ["Review", "待复核"],
        REJECT: ["Rejected", "拒绝"],
      }[key],
    );
  const reason = (r) => (reasons[r] ? t(...reasons[r]) : esc(r));
  const caseName = (i) => t(DATA.catalog[i].name, namesCN[i] || DATA.catalog[i].name);
  const country = (id) =>
    regions[id] ? t(...regions[id]) : id === "UNKNOWN" ? t("Unknown", "未知") : esc(id);
  const modeLabel = (m) =>
    ({
      digits: t("Digits only", "国际纯数字"),
      plus: t("Plus format", "加号国际格式"),
      idd: t("IDD prefix", "国际拨号前缀"),
      national: t("National", "国内格式"),
    })[m] || t("Unknown", "未知");
  const routeLabel = (r) =>
    ({
      sandbox: t("Sandbox", "模拟通道"),
      "digits-only": t("Digits only", "纯数字通道"),
      "plus-hk": t("Plus · HK", "加号 · 香港"),
    })[r] || t("Unknown", "未知");
  const paths = {
    home: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    log: "M8 5h13M8 12h13M8 19h13M3 5h.5M3 12h.5M3 19h.5",
    check:
      "M8 3H5Q3 3 3 5V8M16 3H19Q21 3 21 5V8M3 16V19Q3 21 5 21H8M16 21H19Q21 21 21 19V16M7 12L10.5 15.5L17 9",
    batch: "M3 6H9L11 8H21V20H3ZM6 3H12L14 5H19M12 17V11M9.5 13.5L12 11L14.5 13.5",
    risk: "M12 2L20.5 6V11C20.5 16 17 20 12 22C7 20 3.5 16 3.5 11V6ZM12 8V12M12 16h.01",
    cost: "M3 3V21H21M7 16V11M12 16V5M17 16V8",
    bench: "M5 19V11M12 19V7M19 19V13M3 7L11 2L19 8M15 8H19V4",
    rules: "M12 6Q8 3 2 4V19Q8 18 12 21Q16 18 22 19V4Q16 3 12 6V21",
    ext: "M10 5H4V20H19V14M14 4H20V10M20 4L10 14",
    lang: "M2 5H14M8 3V5M12 5Q10 13 3 17M5 9L12 16M13 21L17.5 10L22 21M15 17H20",
    db: "M3 6a9 3.5 0 1 0 18 0a9 3.5 0 1 0-18 0 M3 6V18a9 3.5 0 0 0 18 0V6M3 12a9 3.5 0 0 0 18 0",
    lock: "M12 2L20.5 6V11C20.5 16 17 20 12 22C7 20 3.5 16 3.5 11V6ZM8 12L11 15L16 9",
    calendar: "M5 5H19Q21 5 21 7V19Q21 21 19 21H5Q3 21 3 19V7Q3 5 5 5ZM3 10H21M8 3V7M16 3V7",
    down: "M6 9L12 15L18 9",
    right: "M9 6L15 12L9 18",
    left: "M15 6L9 12L15 18",
    plus: "M12 5V19M5 12H19",
    ALL: "M21 3L14.5 21L10 14L3 9.5ZM10 14L21 3",
    ALLOW: "M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0 M7.5 12L10.5 15L16.5 9",
    REVIEW: "M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0 M12 6V12L15.5 14",
    REJECT: "M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0 M8.5 8.5L15.5 15.5M15.5 8.5L8.5 15.5",
    info: "M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0 M12 11V16M12 7h.01",
    search: "M17.5 10.5a7 7 0 1 1-14 0a7 7 0 1 1 14 0 M16 16L21 21",
    download: "M3 16V20H21V16M12 3V15M7 10L12 15L17 10",
    upload: "M3 16V20H21V16M12 15V3M7 8L12 3L17 8",
    x: "M6 6L18 18M6 18L18 6",
    menu: "M4 6H20M4 12H20M4 18H20",
    reset: "M3 11a9 9 0 1 1 2 7M3 4V11H10",
    file: "M6 2H14L20 8V22H4V2ZM14 2V8H20M8 12H16M8 16H14",
    cmp: "M4 5H10V19H4ZM14 10H20V19H14Z",
    globe: "M22 12a10 10 0 1 1-20 0a10 10 0 1 1 20 0 M2 12H22M12 2C6 6 6 18 12 22C18 18 18 6 12 2",
  };
  function ico(key, size = 18, cls = "") {
    return `<svg aria-hidden="true" class="icon ${cls}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[key]}"/></svg>`;
  }
  function logo() {
    return `<svg aria-hidden="true" width="36" height="36" viewBox="0 0 36 36"><path fill="#89acff" d="M1 14 34 3 13 20Z"/><path fill="#3f68ff" d="M34 3 22 34 13 20Z"/><path fill="#dce8ff" d="M34 3 13 20 9 28 10 17Z"/><path fill="#2648d7" d="M9 28 13 20 16 24Z"/></svg>`;
  }
  function orbit() {
    let dots = "";
    for (let ring = 0; ring < 19; ring++) {
      let lat = (ring - 10) * 0.086;
      for (let i = 0; i < 53; i++) {
        let lng = (i - 26) * 0.058,
          x = Math.sin(lng) * Math.cos(lat),
          y = Math.cos(lng) * Math.cos(lat);
        let z = Math.sin(lat),
          ry = 0.73 * y - 0.68 * z,
          front = 0.68 * y + 0.73 * z;
        if (front < 0) continue;
        let xx = 119 + 147 * x + 21 * ry,
          yy = 203 - 147 * ry + 21 * x;
        if (yy < 185)
          dots += `<circle cx="${xx.toFixed(1)}" cy="${yy.toFixed(1)}" r="1.25" fill="#6691ff" opacity="${(0.18 + 0.4 * front).toFixed(2)}"/>`;
      }
    }
    return `<svg width="225" height="182" viewBox="0 0 225 182" aria-hidden="true" preserveAspectRatio="xMidYMax slice">
    <defs><radialGradient id="halo" cx=".5" cy=".9" r=".68"><stop stop-color="#1e53cf" stop-opacity=".55"/><stop offset="1" stop-color="#133786" stop-opacity="0"/></radialGradient></defs>
    <rect width="225" height="182" fill="url(#halo)"/>${dots}
    <g fill="none" stroke="#6f9dff" stroke-width="1.15"><path opacity=".75" d="M-18 143Q53 -37 164 103"/><path opacity=".55" d="M36 119Q165 -20 245 85"/><path opacity=".4" d="M8 102Q130 25 208 159"/></g>
    ${[
      [36, 119],
      [164, 103],
      [84, 79],
      [207, 62],
    ]
      .map(
        ([x, y]) =>
          `<circle cx="${x}" cy="${y}" r="7" fill="#4671ff" opacity=".36"/><circle cx="${x}" cy="${y}" r="3.2" fill="#93c6ff"/>`,
      )
      .join("")}
  </svg>`;
  }
  function flag(k) {
    const stripe = Array.from(
      { length: 6 },
      (_, i) => `<path stroke="white" stroke-width="1.45" d="M0 ${2.1 + i * 2.78}H27"/>`,
    ).join("");
    const star = `<path d="M0 -4 2.4 3.2 -3.8 -1.2H3.8L-2.4 3.2Z"/>`;
    const f = {
      CN: `<g fill="#ffdf44"><g transform="translate(6 6) scale(.82)">${star}</g><circle cx="11" cy="2" r=".85"/><circle cx="13" cy="5" r=".85"/><circle cx="13" cy="8" r=".85"/><circle cx="11" cy="11" r=".85"/></g>`,
      HK: Array.from(
        { length: 5 },
        (_, i) =>
          `<path fill="white" transform="translate(13.5 9) rotate(${i * 72})" d="M0 0Q-4 -4 1.5 -7Q.3 -5 2 -3Q3 -1 0 0"/>`,
      ).join(""),
      MY:
        stripe +
        '<path fill="#153782" d="M0 0H14V10H0Z"/><circle cx="6" cy="5" r="3.7" fill="#ffdf44"/><circle cx="7" cy="5" r="3.2" fill="#153782"/><circle cx="10" cy="5" r="1.8" fill="#ffdf44"/>',
      IT: '<path stroke="#21a66c" stroke-width="9" d="M4.5 0V18"/><path stroke="white" stroke-width="9" d="M13.5 0V18"/>',
      US:
        stripe +
        '<path fill="#22458e" d="M0 0H12V10H0Z"/>' +
        Array.from(
          { length: 12 },
          (_, i) =>
            `<circle cx="${2 + (i % 4) * 2.6}" cy="${2 + Math.floor(i / 4) * 3}" r=".65" fill="white"/>`,
        ).join(""),
      PR: `<path stroke="white" stroke-width="3.6" d="M0 5.4H27M0 12.6H27"/><path fill="#2653a8" d="M0 0L15 9L0 18Z"/><g fill="white" transform="translate(5.5 9) scale(.68)">${star}</g>`,
      CA: '<rect x="6" width="15" height="18" fill="white"/><path fill="#ed3945" d="M13.5 2L15 5 17 4 16 8 19 7 18 11 15 12 13.8 12 13.8 16 13 16 13 12 11 12 8 10 7.5 7 11 8 10 4 12 5Z"/>',
    };
    return f[k]
      ? `<svg class="flag" aria-hidden="true" viewBox="0 0 27 18" preserveAspectRatio="none"><rect width="27" height="18" fill="#ec3946"/>${f[k]}</svg>`
      : ico("globe", 18);
  }
  function button(action, txt, icon, cls = "btn", extra = "") {
    return `<button type="button" data-action="${action}" class="${cls}" ${extra}>${icon ? ico(icon) : ""}${txt}</button>`;
  }
  function pick(id, list, val, aria, cls = "", icon = "") {
    return `<span class="picker ${cls} ${icon ? "leading" : ""}">${icon ? ico(icon, 17) : ""}<select id="${id}" aria-label="${esc(aria)}">${list.map(([k, v]) => `<option value="${esc(k)}" ${String(val) === String(k) ? "selected" : ""}>${esc(v)}</option>`).join("")}</select>${ico("down", 15)}</span>`;
  }
  const pill = (k) => `<span class="pill ${k}"><i class="dot"></i>${label(k)}</span>`;
  const note = (txt) => `<div class="note">${ico("info")}<span>${txt}</span></div>`;
  const helpButton = (key) =>
    button(
      "help",
      "",
      "info",
      "info",
      `data-topic="${key}" aria-label="${t("More information", "了解详情")}"`,
    );
  let view = "home",
    range = 14,
    selected = "ALL",
    logFilter = "ALL",
    filterCountry = "*",
    query = "",
    pageNo = 0,
    previous = true,
    source = "traffic",
    loaded = [],
    dataRows = [],
    filterReason = "*",
    helpTopic = "",
    menu = false;
  let riskSet = "large_without_provider_lookup",
    feedback = false,
    held = 10,
    loss = 0;
  const config = { sample: 2, mode: "plus", route: "sandbox", context: "", custom: false };
  let result = null,
    error = "",
    busy = false,
    rawBatch = false;
  function sidebar() {
    const group = (txt, items) =>
      `<div class="navgroup"><div class="navlabel">${txt}</div>${items.map((k) => `<button type="button" class="nav ${view === k ? "active" : ""}" data-nav="${k}" ${view === k ? 'aria-current="page"' : ""}>${ico(k, 19)}${t(...titles[k])}</button>`).join("")}</div>`;
    $("#rail").innerHTML = `<div class="brand">${logo()}Preflight</div>
    <nav>${group(t("Workspace", "工作区"), ["home", "log", "check", "batch"])}
    ${group(t("Analysis", "分析"), ["risk", "cost", "bench"])}
    ${group(t("Resources", "资源"), ["rules"])}
    <a class="nav" style="display:flex;margin-top:4px" href="${site}" rel="noopener noreferrer" target="_blank"><svg width="19" height="19" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="6" cy="5" r="2.7"/><circle cx="6" cy="19" r="2.7"/><circle cx="18" cy="5" r="2.7"/><path d="M6 8V16M18 8Q18 15 8 15"/></svg>GitHub ${ico("ext", 15, "external")}</a></nav>
    <div class="globe">${orbit()}</div><div class="railfoot">
    <div class="row">${ico("lock", 21)}<div><div class="label">${DATA.live ? t("Local engine", "本地引擎") : t("Offline replay", "离线回放")}</div><div class="meta">${t("Rules", "规则")} · ${DATA.policy.version}</div></div></div>
    ${button("lang", t("简体中文", "English"), "lang", "lang")}</div>`;
  }
  function dayLabel(d, year = false) {
    return new Date(d + "T12:00:00Z").toLocaleDateString(chinese ? "zh-CN" : "en-US", {
      month: "short",
      day: "numeric",
      ...(year ? { year: "numeric" } : {}),
      timeZone: "UTC",
    });
  }
  function heading() {
    const summary = view === "home" || view === "log";
    const badge =
      summary && source === "import"
        ? t("Imported batch", "已导入批次")
        : summary && source === "cases"
          ? t("25 test cases", "25 个测试案例")
          : (view === "check" && config.custom) || (view === "batch" && rawBatch)
            ? t("Local engine", "本地引擎")
            : t("Demo data", "模拟数据");
    const end = DATA.timeline.at(-1).day;
    const periods = [7, 14, 28].map((n) => {
      const start = DATA.timeline.at(-n).day;
      return [
        n,
        chinese
          ? dayLabel(start, true) + " – " + dayLabel(end)
          : dayLabel(start) + " – " + dayLabel(end, true),
      ];
    });
    const period =
      source === "traffic"
        ? pick("range", periods, range, t("Demo period", "演示时间段"), "", "calendar")
        : button("reset", t("Demo traffic", "模拟流量"), "reset");
    const actions = summary
      ? period +
        (view === "home"
          ? button("run", t("Run check", "发起检查"), "plus", "btn primary")
          : button("export", t("Export CSV", "导出 CSV"), "download", "btn primary"))
      : "";
    return `<header class="top split wrap"><div class="page-heading">${button("menu", "", "menu", "iconbtn mobile", `aria-label="${t("Menu", "菜单")}"`)}<h1>${t(...titles[view])}</h1>${view === "rules" ? "" : button("data", badge, "db", "demo")}</div><div class="row actions">${actions}</div></header>`;
  }
  function getTimeline() {
    return DATA.timeline.slice(-2 * range);
  }
  function makeRows() {
    if (source === "import") return loaded;
    function row(i, num, day, clock) {
      const fixture = DATA.catalog[i];
      return {
        id: num,
        caseIndex: i,
        mask: fixture.masked,
        report: DATA.reports[fixture.base],
        day,
        clock,
      };
    }
    if (source === "cases") return DATA.catalog.map((c, i) => row(i, i + 1, null, null));
    const rows = [];
    for (let d = DATA.timeline.length - 1; d >= DATA.timeline.length - range; d--) {
      const day = DATA.timeline[d],
        pool = [];
      day.counts.forEach((count, i) => {
        for (let j = 0; j < count; j++) pool.push(i);
      });
      let seed = 443 + d;
      for (let i = pool.length - 1; i > 0; i--) {
        seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
        const k = seed % (i + 1);
        [pool[k], pool[i]] = [pool[i], pool[k]];
      }
      if (d === DATA.timeline.length - 1) {
        [0, 23, 5, 13, 17, 12, 16, 19, 8, 6, 14].forEach((idx, i) => {
          const k = pool.indexOf(idx, i);
          if (k >= i) [pool[k], pool[i]] = [pool[i], pool[k]];
        });
      }
      pool.forEach((idx, i) => {
        const tm = new Date((86398 - Math.floor((i * 86400) / pool.length)) * 1000)
          .toISOString()
          .slice(11, 19);
        rows.push(row(idx, (d + 1) * 10000 + pool.length - i, day.day, tm));
      });
    }
    return rows;
  }
  function series(k) {
    if (source === "traffic")
      return getTimeline().map((day) =>
        day.counts.reduce(
          (sum, n, i) =>
            sum + (k === "ALL" || DATA.reports[DATA.catalog[i].base].decision === k ? n : 0),
          0,
        ),
      );
    return [];
  }
  function counts() {
    const a = { ALL: dataRows.length, ALLOW: 0, REJECT: 0, REVIEW: 0 };
    dataRows.forEach((row) => a[row.report.decision]++);
    return a;
  }
  function points(values, w, h, top = 0, max = Math.max(...values), min = 0) {
    return values.map((n, i) => [
      (values.length === 1 ? 0.5 : i / (values.length - 1)) * w,
      top + h - ((n - min) * h) / (max - min || 1),
    ]);
  }
  function curve(p) {
    let path = "M" + p[0].join(" ");
    for (let i = 1; i < p.length; i++) {
      const [x, y] = p[i],
        [a, b] = p[i - 1],
        dx = (x - a) * 0.38;
      path += `C${a + dx},${b} ${x - dx},${y} ${x},${y}`;
    }
    return path;
  }
  function spark(k, seq) {
    const id = "spark" + k;
    if (seq.length < 3) return "";
    const line = curve(points(seq, 102, 28, 4, Math.max(...seq), Math.min(...seq)));
    return `<svg aria-hidden="true" class="spark" viewBox="-2 0 106 45"><defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop stop-color="var(--tone)" stop-opacity=".22"/><stop stop-color="var(--tone)" offset="1" stop-opacity="0"/></linearGradient></defs><path d="${line}L102 44H0Z" fill="url(#${id})"/><path d="${line}" stroke="var(--tone)" stroke-width="2.3" stroke-linecap="round" fill="none"/></svg>`;
  }
  function kpis(totals) {
    return `<div class="kpis">${keys
      .map((k) => {
        const seq = series(k),
          now = source === "traffic" ? seq.slice(range) : seq;
        const old = seq.slice(0, range).reduce((a, b) => a + b, 0),
          delta = old ? (totals[k] / old - 1) * 100 : 0;
        const sub =
          k !== "ALL"
            ? `<span class="delta">${percent(totals[k], totals.ALL)}</span>${t("of total", "占比")}`
            : source === "traffic"
              ? `<span class="delta">${delta >= 0 ? "+" : ""}${delta.toFixed(1)}%</span>${t("vs prior", "环比")}`
              : t("All records", "全部记录");
        return `<button type="button" class="kpi ${k}" data-filter="${k}"><span class="k-label"><span class="tile">${ico(k, 20)}</span>${label(k)}</span><span class="k-number">${num(totals[k])}</span><span class="k-note">${sub}</span>${spark(k, now)}</button>`;
      })
      .join("")}</div>`;
  }
  // A row number tells us the order only. For batches without dates, show reasons.
  function breakdown() {
    const groups = new Map();
    let size = 0;
    for (const { report } of dataRows) {
      if (selected !== "ALL" && report.decision !== selected) continue;
      const key = report.reason;
      const group = groups.get(key) || { decision: report.decision, total: 0 };
      group.total++;
      groups.set(key, group);
      size++;
    }
    const ranked = [...groups].sort((a, b) => b[1].total - a[1].total);
    const choices = keys.map((k) => [k, k === "ALL" ? t("All checks", "全部检查") : label(k)]);
    const bars = ranked
      .slice(0, 5)
      .map(
        ([key, { decision, total }]) =>
          `<button class="breakdown ${decision}" data-key="${key}" data-action="causeLog">
       <span class="split"><span>${reason(key)}</span><b>${num(total)} <small>${percent(total, size)}</small></b></span>
       <span class="track"><span style="width:${(100 * total) / size}%"></span></span></button>`,
      )
      .join("");
    return `<section class="panel"><div class="panelhead split wrap"><h2>${t("Top reasons", "主要决策原因")}</h2>
      ${pick("curve", choices, selected, t("Decision scope", "统计范围"), "mini")}</div>
      <div class="ranklist">${bars || `<div class="empty">${t("No requests have this decision.", "该决定下没有记录。")}</div>`}</div>
      ${ranked.length > 5 ? `<button class="link allreasons" data-filter="${selected}">${t("See all", "查看全部")} ${ranked.length} ${t("reasons", "种原因")}</button>` : ""}
    </section>`;
  }
  function traffic() {
    if (source !== "traffic") return breakdown();
    const choices = keys.map((k) => [k, k === "ALL" ? t("All checks", "全部检查") : label(k)]);
    return `<section class="panel traffic">
    <div class="panelhead split"><h2>${t("Check volume", "检查量趋势")}</h2>${pick("curve", choices, selected, t("Check volume filter", "检查量筛选"), "mini")}</div>
    <div class="legend"><span class="legenditem"><i class="dashsample" style="border-color:${colors[keys.indexOf(selected)]}"></i>${t("Current period", "当前时段")}</span>
      <button data-action="compare" class="legenditem ${previous ? "" : "off"}" aria-pressed="${previous}"><i class="dashsample dashed"></i>${t("Previous period", "上一时段")}</button>
    </div>
    <div class="plot" id="plot" tabindex="0" role="img" aria-label="${t("Use the left and right keys for exact counts.", "按左右键查看具体数值。")}"></div>
  </section>`;
  }
  function tickIndices(n, width) {
    if (n <= 1) return [0];
    const step = width / (n - 1);
    const spacing = Math.ceil(68 / step);
    const intervals = Math.max(1, Math.floor((n - 1) / spacing));
    return Array.from({ length: intervals + 1 }, (_, i) => Math.round((i * (n - 1)) / intervals));
  }
  function drawPlot() {
    const plot = $("#plot");
    if (!plot) return;
    const seq = series(selected),
      compare = previous;
    const now = seq.slice(range),
      before = compare ? seq.slice(0, range) : [];
    const names = DATA.timeline.slice(-range).map((d) => dayLabel(d.day));
    const width = plot.clientWidth,
      height = plot.clientHeight,
      left = 45,
      right = chinese ? 25 : 20,
      base = height - 30,
      top = 13,
      w = width - left - right,
      h = base - top;
    if (w < 10) return;
    const peak = Math.max(...now, ...before, 1);
    const unit =
      [
        1, 2, 4, 5, 10, 15, 20, 25, 30, 40, 50, 75, 100, 125, 150, 200, 250, 300, 400, 500, 750, 1000,
      ].find((x) => 4 * x >= peak) || Math.ceil(peak / 4);
    const pts = (ar) => points(ar, w, h, top, 4 * unit).map(([x, y]) => [x + left, y]);
    const path = curve(pts(now)),
      hue = colors[keys.indexOf(selected)],
      p = pts(now);
    let guides = "",
      ticks = "";
    for (let i = 0; i <= 4; i++) {
      const y = base - (i * h) / 4;
      guides += `<path d="M${left} ${y} H${width - right}" stroke="#dfe6f3" stroke-dasharray="${i ? "4 4" : "none"}"/><text x="${left - 11}" y="${y + 4}" text-anchor="end">${num(i * unit)}</text>`;
    }
    for (const k of tickIndices(p.length, w)) {
      ticks += `<text x="${p[k][0]}" y="${height - 3}" text-anchor="middle">${names[k]}</text>`;
    }
    plot.innerHTML = `<svg aria-hidden="true" width="${width}" height="${height}"><defs><linearGradient id="vol" x1="0" x2="0" y1="0" y2="1"><stop stop-color="${hue}" stop-opacity=".21"/><stop offset="1" stop-color="${hue}" stop-opacity=".008"/></linearGradient></defs>
    ${guides}${ticks}
    <path d="${path}V${base}H${left}Z" fill="url(#vol)"/>
    ${compare ? `<path d="${curve(pts(before))}" fill="none" stroke="#a2b4eb" stroke-width="2.2" stroke-linecap="round" stroke-dasharray="5 6"/>` : ""}
    <path d="${path}" fill="none" stroke="${hue}" stroke-width="3" stroke-linecap="round"/>
    <g id="guide" opacity="0"><path d="M0 ${top}V${base}" stroke="${hue}" stroke-opacity=".65" stroke-dasharray="4 4"/></g>
    <g id="focusPt"><circle r="10" fill="${hue}" opacity=".13"/><circle r="5.2" fill="${hue}" stroke="white" stroke-width="2.5"/></g>
    </svg><div class="tooltip" role="status" hidden></div>`;
    let cursor = p.length - 1;
    function focus(index, show = true) {
      cursor = Math.min(p.length - 1, Math.max(0, index));
      const [x, y] = p[cursor];
      $("#focusPt").setAttribute("transform", `translate(${x} ${y})`);
      $("#guide").setAttribute("transform", `translate(${x} 0)`);
      $("#guide").setAttribute("opacity", show ? 1 : 0);
      const tip = plot.querySelector(".tooltip");
      tip.hidden = !show;
      if (!show) return;
      tip.style.left = Math.max(0, Math.min(width - 156, x > width / 2 ? x - 171 : x + 14)) + "px";
      tip.innerHTML = `<div class="label">${names[cursor]}</div><div class="split">${label(selected)}<b>${num(now[cursor])}</b></div>${compare ? `<div class="split">${t("Prior", "上一时段")}<b>${num(before[cursor])}</b></div>` : ""}`;
    }
    focus(p.length - 1, false);
    plot.onpointermove = plot.onpointerdown = (e) =>
      focus(
        Math.round(((e.clientX - plot.getBoundingClientRect().left - left) / w) * (now.length - 1)),
      );
    plot.onpointerleave = plot.onblur = () => focus(p.length - 1, false);
    plot.onkeydown = (e) => {
      if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
        e.preventDefault();
        focus(cursor + (e.key === "ArrowRight" ? 1 : -1));
      }
      if (e.key === "Escape") focus(p.length - 1, false);
    };
  }
  function mix(totals) {
    const statuses = keys.slice(1),
      segments = statuses.filter((k) => totals[k] > 0);
    let offset = 0;
    const arcs = segments
      .map((k) => {
        const part = (100 * totals[k]) / totals.ALL;
        const gap = segments.length === 1 ? 0 : Math.min(0.65, part / 3);
        const circle = `<circle data-filter="${k}" class="segment ${k}" cx="80" cy="80" r="68" stroke="var(--tone)" stroke-width="18" pathLength="100" stroke-dasharray="${part - gap} ${100 - part + gap}" stroke-dashoffset="${-offset - gap / 2}" fill="none"/>`;
        offset += part;
        return circle;
      })
      .join("");
    const focus = segments[0] || "ALLOW";
    return `<section class="panel mix"><div class="panelhead split"><h2>${t("Decision mix", "决策分布")}</h2>${helpButton("mix")}</div><div class="ringwrap"><svg viewBox="0 0 160 160" aria-hidden="true">${arcs}</svg>
    <div class="ringcenter"><b id="mixvalue">${percent(totals[focus], totals.ALL)}</b><small id="mixname">${label(focus)}</small></div></div>
    <div class="ringlist">${statuses.map((k) => `<button type="button" data-filter="${k}" class="ringitem ${k}"><i class="dot"></i>${label(k)}<b>${num(totals[k])}</b><span class="pct">${percent(totals[k], totals.ALL)}</span></button>`).join("")}</div></section>`;
  }
  function bindMix(totals) {
    const set = (k) => {
      $("#mixvalue").textContent = percent(totals[k], totals.ALL);
      $("#mixname").textContent = label(k);
      all(".segment").forEach((el) => (el.style.opacity = k === el.dataset.filter ? "1" : ".32"));
    };
    all(".mix [data-filter]").forEach((el) => {
      el.onpointerenter = el.onfocus = () => set(el.dataset.filter);
      el.onpointerleave = el.onblur = () => {
        set(keys.slice(1).find((k) => totals[k] > 0) || "ALLOW");
        all(".segment").forEach((e) => (e.style.opacity = "1"));
      };
    });
  }
  const idOf = (row) =>
    (source === "import" ? "ROW-" : source === "cases" ? "CASE-" : "PF-") +
    String(row.id).padStart(source === "traffic" ? 6 : 4, "0");
  function tableRows(rows, short) {
    if (!rows.length)
      return `<div class="empty">${t("No matches. Try a different filter or search term.", "没有符合条件的记录，请调整筛选条件。")}</div>`;
    const heads = [
      t("Recipient", "收件号码"),
      t("Destination", "编号地区"),
      t("Input mode", "输入模式"),
      t("Decision", "决定"),
      t("Reason", "原因"),
      source === "traffic" ? t("Time (UTC)", "时间 (UTC)") : t("Record", "序号"),
      "",
    ];
    return `<div class="tablewrap"><table><thead><tr>${heads.map((k) => `<th scope="col">${k}</th>`).join("")}</tr></thead><tbody>${rows
      .map((row) => {
        const r = row.report,
          region = r.layers.region;
        return `<tr data-row="${row.id}"><td><button class="mono" type="button" aria-label="${t("Inspect", "查看")} ${idOf(row)}">${row.mask || idOf(row)}</button></td>
      <td class="flagcell"><div class="row">${flag(region)}${country(region)}</div></td>
      <td>${modeLabel(r.mode)}</td><td>${pill(r.decision)}</td><td>${reason(r.reason)}</td>
      <td>${row.day ? (short ? "" : dayLabel(row.day) + " · ") + row.clock : "#" + row.id}</td>
      <td>${ico("right", 16)}</td></tr>`;
      })
      .join("")}</tbody></table></div>`;
  }
  function filtered(ignoreReason = false) {
    const q = query.trim().toLowerCase();
    return dataRows.filter((row) => {
      const r = row.report;
      return (
        (ignoreReason || filterReason === "*" || r.reason === filterReason) &&
        (logFilter === "ALL" || r.decision === logFilter) &&
        (filterCountry === "*" || r.layers.region === filterCountry) &&
        (!q ||
          [
            idOf(row),
            row.mask,
            country(r.layers.region),
            r.layers.region,
            reason(r.reason),
            r.reason,
            r.route,
            r.mode,
            row.caseIndex != null ? caseName(row.caseIndex) : "",
          ]
            .join(" ")
            .toLowerCase()
            .includes(q))
      );
    });
  }
  // Keep the other filters in place when comparing causes across the same cohort.
  function reasonFilters() {
    const totals = new Map();
    for (const { report } of filtered(true)) {
      if (report.decision === "ALLOW") continue;
      totals.set(report.reason, (totals.get(report.reason) || 0) + 1);
    }
    if (!totals.size) return "";
    const options = [...totals].sort((a, b) => b[1] - a[1]);
    const controls = options.map(([k, n]) =>
      button(
        "reason",
        `${reason(k)} <b>${num(n)}</b>`,
        null,
        "cause",
        `aria-pressed="${filterReason === k}" data-key="${k}"`,
      ),
    );
    return `<div class="causes"><span class="meta">${t("Review and rejection reasons", "复核与拒绝原因")}</span>
  <div class="row wrap">${controls.slice(0, 4).join("")}${controls.length > 4 ? `<details ${options.slice(4).some(([k]) => k === filterReason) ? "open" : ""}><summary>${t("More", "更多")} (+${controls.length - 4})</summary><div class="row wrap">${controls.slice(4).join("")}</div></details>` : ""}</div></div>`;
  }
  function results(short) {
    const rows = filtered(),
      step = 12;
    const footer = short
      ? ""
      : `<div class="split pagers"><span class="meta">${rows.length ? num(pageNo * step + 1) + "–" + num(Math.min(rows.length, (pageNo + 1) * step)) : "0"} / ${num(rows.length)} ${t("checks", "条记录")}</span>
    <div class="row">${button("prev", t("Previous", "上一页"), null, "btn mini", pageNo ? "" : "disabled")}${button("next", t("Next", "下一页"), null, "btn mini", (pageNo + 1) * step >= rows.length ? "disabled" : "")}</div></div>`;
    return (
      (short ? "" : reasonFilters()) +
      tableRows(short ? rows.slice(0, 6) : rows.slice(pageNo * step, (pageNo + 1) * step), short) +
      footer
    );
  }
  function logPanel(short) {
    const status = pick(
      "status",
      keys.map((k) => [k, k === "ALL" ? t("All decisions", "全部决定") : label(k)]),
      logFilter,
      t("Decision filter", "筛选决定"),
      "mini",
    );
    const choices = [
      ["*", t("All destinations", "全部地区")],
      ...[...new Set(dataRows.map((row) => row.report.layers.region))]
        .sort()
        .map((k) => [k, country(k)]),
    ];
    const controls = short
      ? `<h2>${source === "traffic" ? t("Recent checks", "最近检查") : t("Check results", "检查结果")}</h2><div class="row">${status}<i class="rule"></i>${button("all", t("View all", "查看全部"), null, "link")}</div>`
      : `<label class="search">${ico("search", 17)}<input id="search" autocomplete="off" maxlength="64" placeholder="${t("Search ID, region or reason", "搜索编号、地区或原因")}" value="${esc(query)}"></label><div class="row wrap">${pick("country", choices, filterCountry, t("Destination", "编号地区"), "mini")}${status}${button("clear", t("Clear", "清空"), null, "link")}</div>`;
    return `<section class="panel log"><div class="panelhead split wrap">${controls}</div><div id="matches">${results(short)}</div></section>`;
  }
  function home() {
    const totals = counts();
    return `${kpis(totals)}<div class="charts">${traffic()}${mix(totals)}</div>${logPanel(true)}`;
  }
  const layers = {
    interface: ["Interface", "接口格式"],
    round_trip: ["Round trip", "原样核对"],
    length: ["Length", "长度"],
    plan_match: ["Library pattern", "库模式匹配"],
    structure: ["Plan structure", "编号结构"],
    region: ["Plan region", "编号地区"],
    npa_status: ["Area code", "区号状态"],
    allocation: ["Allocation", "分配证据"],
    number_type: ["Number type", "号码类型"],
    range_holder: ["Range holder", "号段持有者"],
    original_carrier: ["Range carrier", "原始运营商"],
    current_provider: ["Current provider", "当前服务商"],
    current_line_type: ["Current type", "当前类型"],
    physical_location: ["Actual location", "实际位置"],
    parent_company: ["Parent company", "母公司"],
    settlement_party: ["Settlement party", "结算方"],
    active: ["In service", "在网状态"],
    sms_capability: ["SMS capability", "短信能力"],
    route_support: ["Route support", "通道支持"],
    delivery: ["Delivery", "送达回执"],
    metadata_state: ["Metadata", "元数据时效"],
  };
  const tips = {
    D1: ["Input contract", "接口约定"],
    D2: ["Digits-only route", "纯数字通道"],
    D3: ["HK route policy", "香港通道政策"],
    P1: ["E.164", "E.164"],
    P2: ["Dialling context", "拨号环境"],
    P3: ["Italian geographic plan", "意大利地理号码"],
    L1: ["Number metadata", "号码元数据"],
    H1: ["HK structure", "香港号码结构"],
    H2: ["OFCA allocation", "香港号段分配"],
    N1: ["NANP structure", "北美编号结构"],
    N2: ["NPA assignments", "北美区号分配"],
    N3: ["Reserved numbers", "保留号码"],
    C1: ["Portability", "携号转网"],
  };
  const explain = {
    PREFLIGHT_PASSED: "保留原始号码。发送前还需单独检查用户同意、发件人和消息内容等条件。",
    INVALID_INPUT: "请按照所选接口格式重新提交号码。系统不会自动改写或发送号码。",
    ROUTE_UNSUPPORTED: "请更换可原样接收的通道，或请客户重新提交。此限制只针对该路由。",
    NUMBER_PLAN_CONFLICT: "请根据当地编号规则核对呼叫码、前缀及有效号码后重新提交。",
    INSUFFICIENT_EVIDENCE: "请核实地区、号段和规则生效时间。当前信息不足，不能判定号码是否存在。",
  };
  function facts(r, showAll = false) {
    const keys = showAll
      ? Object.keys(layers)
      : [
          "interface",
          "round_trip",
          "length",
          "plan_match",
          "region",
          "number_type",
          "current_provider",
          "route_support",
          "active",
          "delivery",
        ];
    return `<dl class="facts">${keys
      .map((k) => {
        const v = r.layers[k] || "UNKNOWN";
        return `<div><dt>${t(...layers[k])}</dt><dd class="${v === "UNKNOWN" ? "muted" : ""}">${v === "UNKNOWN" ? t("Unknown", "未知") : esc(v.replaceAll("_", " "))}</dd></div>`;
      })
      .join("")}</dl>`;
  }
  function decision(r, detail = false) {
    return `<div class="decision ${r.decision}"><div class="split wrap">${pill(r.decision)}<code>${esc(r.reason)}</code></div>
    <h2>${reason(r.reason)}</h2><p>${chinese ? explain[r.category] : esc(r.next_step)}</p>
    <div class="meta">${esc(r.category)} · ${esc(r.target)}</div></div>
    <div class="split section-title"><h3>${t("Check details", "检查详情")}</h3><span class="meta">${esc(r.as_of)}</span></div>
    ${facts(r, detail)}<h3 class="section-title">${t("Evidence", "证据来源")}</h3><div class="row wrap">
    ${r.evidence
      .filter((k) => Object.hasOwn(tips, k))
      .map((k) => `<span class="tag">${k} · ${t(...tips[k])}</span>`)
      .join("")}</div>
    <p class="fine">${t("Rules", "规则")} ${esc(r.rules)} · phonenumbers ${esc(r.library)}</p>
    ${detail ? `<a class="link" href="${site}/blob/main/docs/evidence.md" target="_blank" rel="noopener noreferrer">${t("Check the sources", "查看证据表")}${ico("ext", 15)}</a>` : ""}`;
  }
  function chooseCase(i) {
    const item = DATA.catalog[i];
    Object.assign(config, {
      sample: i,
      mode: item.mode,
      context: item.context,
      route: item.route,
      custom: false,
    });
    error = "";
    result = null;
  }
  function prepareLocal() {
    Object.assign(config, {
      custom: true,
      mode: DATA.policy.default_mode,
      route: DATA.policy.default_route,
      context: "",
    });
  }
  function fixtureReport() {
    const item = DATA.catalog[config.sample];
    return DATA.reports[item.variants[[config.mode, config.context, config.route].join("/")]];
  }
  function toggle(id, opts, current) {
    return `<div class="toggle">${opts.map(([k, v]) => `<button type="button" data-action="${id}" data-key="${k}" aria-pressed="${current === k}">${v}</button>`).join("")}</div>`;
  }
  function checkPage() {
    const c = config,
      cat = DATA.catalog[c.sample];
    const contexts = c.mode === "idd" ? Object.keys(DATA.policy.idd) : DATA.policy.regions;
    const r = c.custom ? result : fixtureReport();
    return `<div class="cols">
    <section class="panel stack form">
      <h2>${t("Recipient and route", "收件号码与通道")}</h2>
      ${
        DATA.live
          ? toggle(
              "inputType",
              [
                ["demo", t("Examples", "合成案例")],
                ["custom", t("Local input", "本机输入")],
              ],
              c.custom ? "custom" : "demo",
            )
          : ""
      }
      ${
        c.custom
          ? `<label>${t("Original number", "原始号码")}<textarea id="raw" rows="2" autocomplete="off" spellcheck="false" ${busy ? "disabled" : ""} placeholder="${t("Enter the number exactly as submitted", "请输入未经改写的原始号码")}"></textarea></label>`
          : `<label>${t("Synthetic test case", "合成测试案例")}${pick(
              "sample",
              DATA.catalog.map((x, i) => [i, caseName(i)]),
              c.sample,
              "Case",
            )}</label>
        <div class="masked"><span class="mono">${cat.masked}</span>${ico("lock", 20)}</div>`
      }
      <label>${t("Input contract", "接口约定")}${pick(
        "mode",
        ["digits", "plus", "idd", "national"].map((k) => [k, modeLabel(k)]),
        c.mode,
        "Format",
      )}</label>
      ${["idd", "national"].includes(c.mode) ? `<label>${c.mode === "idd" ? t("Dialling origin", "拨号来源地") : t("Default region", "默认地区")}${pick("context", [["", t("Unspecified", "未指定")], ...contexts.map((k) => [k, country(k)])], c.context, "Region")}</label>` : ""}
      <label>${t("Downstream route", "下游通道")}${pick(
        "route",
        Object.keys(DATA.policy.routes).map((k) => [k, routeLabel(k)]),
        c.route,
        "Route",
      )}</label>
      <div class="row wrap">${c.custom ? button("validate", busy ? t("Checking…", "检查中…") : t("Check locally", "本机检查"), "check", "btn primary", busy ? "disabled" : "") : button("restore", t("Restore case", "恢复默认条件"), "reset")}
      ${r ? button("details", t("All evidence", "全部证据"), "log") : ""}</div>
      ${error ? `<p role="alert" class="warning">${error}</p>` : ""}
      ${note(c.custom ? t("The number stays on this computer. The form clears when you run the check. No SMS is sent.", "号码只交给本机的 Python 进程。发起检查时输入框会清空，不发送短信。") : t("Keep the number the same. Change the format or route and see which check makes the difference.", "切换格式或通道即可查看同一号码的决定。每种组合都来自 Python 引擎的脱敏回放。"))}
      ${DATA.live ? "" : `<p class="fine">${t("To check a new number, install the package and run", "如需检查自定义号码，请在本机安装后运行")} <code>sms-preflight dashboard</code></p>`}
    </section><section class="panel">${r ? decision(r) : `<div class="empty">${ico("check", 34)}${t("Run a check to see the decision and what led to it.", "检查后将在这里显示决定和证据。")}</div>`}</section>
  </div>`;
  }
  function batchPage() {
    const instructions = rawBatch
      ? t(
          "Choose a UTF-8 CSV with a raw_number column or a JSONL file with one request per line. Python checks it on this computer.",
          "选择 UTF-8 CSV（含 raw_number 表头）或每行一条请求的 JSONL 文件。Python 引擎在本机运行。",
        )
      : t(
          "Choose the redacted JSONL file from sms-preflight batch. This tab reads it locally.",
          "打开批量命令行工具输出的脱敏 JSONL 报告。文件仅在当前浏览器标签页中读取。",
        );
    return `<div class="cols">
    <section class="panel stack form"><h2>${t("Explore a batch", "查看批次")}</h2>
      <p>${t("Count each of the 25 examples once and see why it passed, failed or needs review.", "每个合成案例仅展示一次，共 25 个案例，不含模拟流量权重。")}</p>
      ${button("cases", t("Open 25 test cases", "查看 25 个案例"), "batch", "btn primary")}
      <div class="divider"></div><h3>${t("Your own checks", "自己的检查记录")}</h3>
      ${
        DATA.live
          ? toggle(
              "batchType",
              [
                ["redacted", t("Result file", "脱敏结果")],
                ["raw", t("Run locally", "本地批检")],
              ],
              rawBatch ? "raw" : "redacted",
            )
          : ""
      }
      <p>${instructions}</p>
      <label class="uploadbox">${ico("upload", 26)}${t("Choose file", "选择文件")}<small>${rawBatch ? "CSV / JSONL · 2 MiB" : "JSONL · 5 MiB"} · ${num(DATA.maxRows)} ${t("rows max", "条上限")}</small><input id="file" type="file" accept="${rawBatch ? ".csv,.jsonl" : ".jsonl"}" ${busy ? "disabled" : ""}></label>
      <div role="status" id="fileState" class="meta">${error}</div>
      ${loaded.length ? button("openBatch", t("View imported results", "查看已导入结果"), "log") : ""}
    </section>
    <section class="panel stack form"><h2>${t("Run the Python engine locally", "在本机运行 Python 引擎")}</h2>
      <p>${t("Once you’ve installed the package, run this command to check one number or a CSV or JSONL file.", "安装项目后，启动本机仪表盘，即可检查单号或导入 CSV 和 JSONL 批次。")}</p>
      <pre>sms-preflight dashboard</pre>
      <p>${t("You can also create a redacted report in the terminal and open it here.", "也可直接生成脱敏报告，然后在这里选择报告文件。")}</p>
      <pre>sms-preflight batch --format csv &lt; input.csv &gt; checks.jsonl</pre>
      <a class="link" target="_blank" rel="noopener noreferrer" href="${site}#try-it-in-two-minutes">${t("Installation instructions", "安装说明")} ${ico("ext", 15)}</a>
      ${note(t("Your file updates Overview and Request log only. Batch risk, Delivery & cost and Benchmarks use separate examples.", "仅总览和请求记录会使用导入结果。风险、计费和方案对比始终使用模拟数据。"))}
    </section></div>`;
  }
  const signalNames = {
    original_share_increase: ["Original carrier share increased", "原始运营商占比上升"],
    current_share_increase: ["Current provider share increased", "当前运营商占比上升"],
    VOLUME_SPIKE: ["Request volume increased", "请求量激增"],
    COST_SPIKE: ["Batch cost increased", "批次费用上升"],
    PREFIX_CONCENTRATION: ["More requests share a prefix", "收件号码前缀集中"],
    OTP_CONVERSION_DROP: ["Verification rate decreased", "验证码校验率下降"],
    CHECK_DECLARED_CAMPAIGN: ["Check the scheduled campaign", "核实已申报的营销活动"],
    OTP_FEEDBACK_UNKNOWN: ["No OTP feedback available", "没有回填数据"],
    original_small_sample: ["Small original carrier sample", "原始运营商样本较小"],
    current_small_sample: ["Small current provider sample", "当前运营商样本较小"],
    current_limited_history: [
      "No comparable current provider history",
      "缺少可比的当前运营商历史数据",
    ],
  };
  function meter(name, value, color = "var(--blue)", extra = "") {
    return `<div class="meter"><div class="split"><span>${name}</span><b>${value == null ? t("Unknown", "未知") : value.toFixed(1) + "%"} ${extra}</b></div><div class="track"><div style="width:${value || 0}%;background:${color}"></div></div></div>`;
  }
  function riskPage() {
    const r = DATA.risk[riskSet],
      possible = r.verification_per_issued;
    const scenarios = [
      ["small", t("4 checks · small sample", "4 条 · 小样本")],
      ["large_without_provider_lookup", t("400 checks · no provider lookup", "400 条 · 无实时查询")],
      ["large", t("400 checks · provider data", "400 条 · 含服务商数据")],
      [
        "large_with_synthetic_customer_feedback",
        t("400 checks · OTP feedback", "400 条 · 含验证码反馈"),
      ],
    ];
    return `<section class="panel split wrap"><h2>${t("Simulated campaign", "模拟营销活动")}</h2>${pick("riskSet", scenarios, riskSet, t("Scenario", "场景"))}</section>
    <div class="cols">${["original", "current"]
      .map((k, i) => {
        const { observed: o, baseline: b } = r.mix[k];
        return `<section class="panel stack form"><h2>${i ? t("Current provider", "当前运营商") : t("Original range carrier", "原始号段运营商")}</h2>
        <div class="big">${o.known ? percent(o.target, o.known) : t("Unknown", "未知")} <small>${o.known ? o.target + " / " + o.known + " " + t("known", "已知") : ""}</small></div>
        ${meter(t("Current batch", "当前批次"), o.known ? 100 * o.share_known : null, i ? "var(--green)" : "var(--blue)")}
        ${meter(t("Pooled history", "历史基线"), b.known ? 100 * b.share_known : null, "#a4b5dd")}
        <div class="split wrap readout"><div>${t("Coverage", "覆盖率")} <b>${percent(o.known, o.known + o.unknown)}</b></div><div>${t("Unknown", "未知")} <b>${o.unknown}</b></div></div>
        <div class="meta">${t("95% Wilson interval", "95% Wilson 区间")} · ${o.wilson ? o.wilson.map((v) => percent(v, 1)).join(" – ") : "—"}</div></section>`;
      })
      .join("")}</div>
    <section class="panel stack form"><div class="split"><h2>${t("Review signals", "复核信号")} · ${r.signals.length}</h2>${helpButton("risk")}</div>
    <div class="row wrap">${r.signals.map((k) => `<span class="pill REVIEW"><i class="dot"></i>${t(...signalNames[k])}</span>`).join("") || t("No signals at this sample size.", "该样本量下未触发预警。")}</div>
    ${possible ? meter(t("Verified per issued OTP", "按发出计算校验率"), 100 * possible.observed, "var(--orange)", t("vs", "对比") + " " + percent(possible.baseline, 1)) : ""}
    <div class="row wrap">${r.notes.map((k) => `<span class="tag">${signalNames[k] ? t(...signalNames[k]) : esc(k)}</span>`).join("")}</div>
    ${note(t("2 in 4 and 200 in 400 both give 50%. Compare coverage across four similar periods for the same customer, destination and OTP use. Check campaigns and charges. A share alone can’t establish fraud or justify blocking a number.", "4 条里有 2 条，400 条里有 200 条，占比都是 50%。先看覆盖率，再对比同一客户、目的地、验证码业务及时段的四个历史窗口，核实活动和计费变化。单凭占比不能判定盗刷或拒绝单号。"))}</section>`;
  }
  function simulation() {
    const { metrics: m, charges: c } = DATA.sweep[held],
      prior = DATA.sweep[0].charges;
    const gross = Number(prior.platform_costs.supplier) - Number(c.platform_costs.supplier);
    const actual = Number(prior.platform_total) - Number(c.platform_total) - loss;
    return `<div class="split"><span>${t("Confirmed deliveries", "确认送达数")}</span><b class="big">${m.confirmed_delivered} <small>/ ${m.original}</small></b></div>
  ${meter(t("Per 100 original requests", "每百条原始请求"), m.delivered_per_100_original)}
  ${meter(t("Per 100 submissions", "每百条下游提交"), m.delivered_per_100_submitted, "var(--green)")}
  <div class="readout cost-lines">
    <div class="split">${t("Submitted requests", "下游提交数")}<b>${m.submitted}</b></div>
    <div class="split">${t("Customer charges", "客户账单")}<b>${c.customer_charges}</b></div>
    <div class="split">${t("Supplier charges", "供应商结算")}<b>${c.platform_costs.supplier}</b></div>
    <div class="split">${t("Gross supplier savings", "供应商费用减少额")}<b>${gross.toFixed(3)}</b></div>
    <div class="split">${t("Savings after assumed loss", "假设损失后净节省")}<b style="color:${actual < 0 ? "var(--red-text)" : "var(--green-text)"}">${actual.toFixed(3)}</b></div>
  </div>`;
  }
  function costPage() {
    const cohort = feedback ? DATA.cost.with_synthetic_customer_feedback : DATA.cost.receipts_only;
    const price = DATA.cost.assumptions,
      otp = cohort.otp;
    return `<div class="cols">
    <section class="panel stack form"><h2>${t("Did more messages get through?", "送达率提高了，多送达了几条？")}</h2>
      <p>${t("Of 100 requests, 80 had delivery confirmations and 20 failed. Move the first slider to hold back some known failures. Watch the count as well as the rate.", "假设有 100 条原始请求，80 条确认送达，20 条已知失败。拖动滑块拦下部分已知失败请求。")}</p>
      <label><span class="split">${t("Failures withheld", "拦下的失败请求")} <output id="countHeld">${held}</output></span><input type="range" min="0" max="20" value="${held}" id="held"></label>
      <label><span class="split">${t("Additional false-block cost", "额外误拦代价")} <output id="costLoss">${loss.toFixed(2)}</output></span><input id="loss" type="range" min="0" max="1" step=".05" value="${loss}"></label>
      ${note(t("The second slider only changes the cost in demo credits. In practice, we can’t know whether a request we blocked would have reached the recipient.", "单位为模拟计费点。误拦代价只用于成本敏感性分析。实际被拦截的请求没有投递结果。"))}
      <details><summary>${t("Pricing assumptions", "计费假设")}</summary><p>${t("Customer fee per accepted request with failed deliveries refunded", "受理后按请求向客户收费，失败退款")} · ${price.customer.unit}</p><p>${t("Supplier fee per submitted segment including retries", "按提交分段向供应商结算，含重试")} · ${price.supplier.unit} + ${price.supplier.failure_fee} ${t("per failed attempt", "每次失败的额外费用")}</p></details>
    </section>
    <section class="panel stack form" id="simulation" aria-live="polite">${simulation()}</section>
    </div>
    <section class="panel stack form"><div class="split wrap"><h2>${t("Receipt coverage · 24-hour replay", "回执覆盖 · 24 小时回放")}</h2>${toggle(
      "feedback",
      [
        ["off", t("Receipts only", "仅用回执")],
        ["on", t("With OTP feedback", "含回填数据")],
      ],
      feedback ? "on" : "off",
    )}</div>
    <p>${t("These six requests form a separate example. One needed a retry. A segment receipt for another arrived at hour 25.", "这里单独回放 6 条请求。其中一条重试过，另一条的第二段回执在第 25 小时才到。")}</p>
    <div class="mini-grid">${[
      ["Original", "原始请求", cohort.original],
      ["Submitted", "提交", cohort.submitted],
      ["Accepted", "受理", cohort.accepted],
      ["Delivered", "送达", cohort.confirmed_delivered],
      ["Failed DLR", "失败回执", cohort.failed_dlr],
      ["Unknown", "未知", cohort.timeout_or_unknown],
    ]
      .map(([a, b, n]) => `<div><small>${t(a, b)}</small><b>${n}</b></div>`)
      .join("")}</div>
    <p class="meta">${t("Rejected", "拒绝")} ${cohort.rejected} · ${t("Held for review", "待复核")} ${cohort.review} · ${t("Not accepted", "未受理")} ${cohort.not_accepted} · ${t("Attempts", "提交尝试")} ${cohort.attempts}</p>
    <div class="cols compact">${meter(t("Conclusive DLR per accepted", "受理后的明确回执率"), cohort.conclusive_dlr_per_100_accepted)}
    ${meter(t("Entries per issued OTP", "按发出计算回填率"), feedback ? otp.entered_per_100_issued : null, "var(--green)")}
    ${meter(t("Verified per issued OTP", "按发出计算校验率"), feedback ? otp.verified_per_100_issued : null, "var(--green)")}</div>
    ${note(t("Switch between the two views. The receipts stay the same. Only the simulated app events tell us whether someone entered a code and whether it passed verification.", "运营商回执无法说明用户是否填写验证码。切换至含回填数据后，将对同一批请求关联模拟的应用事件。"))}</section>`;
  }
  function benchmark() {
    const g = DATA.evaluation;
    const labels = {
      no_preflight: t("Pass all", "无预检"),
      library_only: t("Library only", "仅用号码库"),
      rules: t("Library and rules", "号码库与规则"),
    };
    return `<section class="panel stack form"><div class="split wrap"><h2>${t("Expected rejections caught", "正确识别应拒请求")}</h2><span class="tag">${t("17 labelled cases", "17 个手工标注案例")}</span></div>
    ${Object.entries(g)
      .map(([k, r]) =>
        meter(
          labels[k],
          (r.correct_blocks / 9) * 100,
          k === "rules" ? "var(--green)" : "var(--blue)",
          `· ${r.correct_blocks} / 9`,
        ),
      )
      .join("")}
    ${note(t("The 17 cases cover five passes, three reviews and nine rejections. They tell us which rules work on these examples. We’d need independent traffic data to estimate accuracy.", "五个案例应放行，三个应复核，九个应拒绝。结果反映既定规则的覆盖情况，无法估算线上准确率。"))}
  </section>
  <section class="panel log"><div class="panelhead split"><h2>${t("Decision audit", "决策复核")}</h2></div><div class="tablewrap"><table><thead><tr>${[t("Method", "方案"), t("Correct blocks", "正确拦截"), t("False blocks", "误拦"), t("Missed blocks", "漏拦"), t("Review share", "复核率")].map((x) => `<th>${x}</th>`).join("")}</tr></thead>
    <tbody>${Object.entries(g)
      .map(
        ([k, r]) =>
          `<tr><td>${labels[k]}</td><td>${r.correct_blocks}</td><td>${r.false_blocks}</td><td>${r.missed_blocks}</td><td>${percent(r.review_share, 1)}</td></tr>`,
      )
      .join("")}</tbody></table></div></section>
    <section class="panel stack form"><h2>${t("Why did six requests get through?", "单用号码库会遗漏什么")}</h2>
      <p>${t("Four broke the agreed input format. Two needed a route check. Try one of each below and change just the format or the route.", "仅用号码库漏掉的 6 条里，4 条不符合接口格式，2 条受通道限制。下面各有一个例子。保持号码不变，试着只改接口格式或下游通道。")}</p>
      <div class="row wrap">${button("try", t("Plus under digits", "纯数字接口收到加号"), "check", "btn", 'data-idx="1"')}${button("try", t("Fixed line restriction", "固网通道限制"), "check", "btn", 'data-idx="5"')}</div></section>`;
  }
  function rulebook() {
    const p = DATA.policy;
    return `<div class="cols">
    <section class="panel stack form"><h2>${t("Decision policy", "决策规则")}</h2>
      ${keys
        .slice(1)
        .map(
          (k, i) =>
            `<div class="stack smallgap"><div>${pill(k)}</div><p>${
              [
                t(
                  "The request passed these checks. Keep the original number. We still don’t know if it’s active, whether we have consent or if the SMS will arrive.",
                  "检查通过时保留原串，送达、在网和用户授权仍需另行判断。",
                ),
                t(
                  "Check what’s missing. You may need the dialling origin, service rules or a current source that resolves a disagreement.",
                  "核实缺失的上下文、特殊服务、证据冲突和过期的元数据。",
                ),
                t(
                  "Explain which format, numbering rule or route caused the rejection. Leave the number unchanged.",
                  "返回具体的输入错误、编号冲突或通道限制，绝不自动修号。",
                ),
              ][i]
            }</p></div>`,
        )
        .join("")}
    </section>
    <section class="panel stack form"><h2>${t("Snapshot", "规则快照")}</h2>
      <dl class="facts">${[
        [t("Version", "版本"), p.version],
        ["phonenumbers", p.metadata],
        [t("Reviewed", "核查日期"), p.snapshot],
        [t("Review by", "有效期至"), p.review_by],
        [t("NANP areas", "北美区号"), Object.keys(p.nanp_reviewed).join(" · ")],
        [t("HK examples", "香港示例"), Object.keys(p.hk_blocks).join(" · ")],
      ]
        .map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`)
        .join("")}</dl>
      ${note(t("The examples use fixed dates. New checks use today’s UTC date. Once a snapshot expires, checks that need it go to review.", "本机检查使用 UTC。快照过期后，依赖该快照的请求将转复核。合成回放使用固定规则日期。"))}
      <a class="link" href="${site}/blob/main/docs/evidence.md" target="_blank" rel="noopener noreferrer">${t("Evidence register", "证据与来源表")}${ico("ext", 16)}</a>
    </section></div>
    <section class="panel stack form"><h2>${t("Route profiles", "模拟通道")}</h2>
      <div class="cols compact">${Object.keys(p.routes)
        .map(
          (k, i) =>
            `<div><h3>${routeLabel(k)}</h3><p>${[t("Accepts all four input formats in this demo.", "在模拟场景中接受四种已声明的输入模式。"), t("Start with the calling code and use digits 0–9. Leave out the plus sign and international dialling prefix.", "只接受不含加号和国际拨号前缀的纯数字国际号码。"), t("Requires a leading +. This route rejects a Hong Kong fixed line when the block and the number type agree.", "要求加号格式，并限制有证据支持的香港固网号码。")][i]}</p></div>`,
        )
        .join("")}</div>
    </section>`;
  }
  function infoText() {
    if (helpTopic === "mix")
      return t(
        "Each request counts once. Allowed means the request passed these checks. Review means we need more evidence. If a request was rejected, check whether the restriction applies to the route.",
        "每条原始请求只计一次。放行表示通过预检，待复核表示缺少必要证据。即使号码有效，当前通道也可能拒绝请求。",
      );
    if (helpTopic === "risk")
      return t(
        "The example compares four periods with at least 200 known cases in total against at least 40 known cases now. Both groups need 80% coverage. The share must rise by 15 percentage points or more and the Wilson intervals must be separate. Volume, cost, prefix concentration and verification have their own checks. None changes a recipient’s decision.",
        "占比预警示例要求四个窗口、历史至少 200 条和当前至少 40 条已知记录、80% 覆盖率、至少 15 个百分点的增幅以及不重叠的 Wilson 区间。另有流量、成本、号段集中度和验证转化预警。所有信号均不影响单号判断。",
      );
    if (source === "import" && ["home", "log"].includes(view))
      return t(
        "The rows follow the order in your file. There’s no traffic history for this batch. Choose Demo traffic to clear the imported results.",
        "按原文件顺序展示导入的脱敏结果，没有历史流量。重置为演示流量时将清空导入结果。",
      );
    if ((view === "check" && config.custom) || (view === "batch" && rawBatch))
      return t(
        "Python checks your input on this computer and returns a redacted report. No SMS is sent.",
        "本地版仅向当前设备的 Python 进程提交请求，只返回脱敏报告，不发送短信。",
      );
    return t(
      "The demo repeats 25 Python examples across a fictional calendar. Counts, times and trends are simulated. One example tests an expired policy. The others use the review date. Batch risk, Delivery & cost and Benchmarks each use their own synthetic data.",
      "仪表盘回放 25 个 Python 合成案例。流量、时间戳和增减均为虚构演示，除过期案例外统一使用同一规则快照。风险、费用和方案对比使用独立合成实验。",
    );
  }
  function openSheet(row = null, topic = "") {
    helpTopic = topic;
    const d = $("#sheet");
    d.className = row ? "detail" : "about";
    d.innerHTML = `<div class="panelhead split"><h2 id="sheetTitle">${row ? (row.standalone ? t("Check details", "检查详情") : idOf(row)) : t("Where the data come from", "数据说明")}</h2>${button("close", "", "x", "iconbtn", `aria-label="${t("Close", "关闭")}"`)}</div>
  ${
    row
      ? `<div class="split wrap subhead"><strong class="mono">${row.mask || t("Redacted input", "已脱敏")}</strong><span class="meta">${modeLabel(row.report.mode)} · ${routeLabel(row.report.route)}</span></div>
  ${row.caseIndex != null ? `<div class="split wrap casehead"><span>${caseName(row.caseIndex)}</span>${button("try", t("Try this case", "试用该案例"), null, "link", `data-idx="${row.caseIndex}"`)}</div>` : ""}
  ${decision(row.report, true)}`
      : `<p>${infoText()}</p><div class="row wrap section-title">${button("gotoRules", t("View rulebook", "查看规则"), "rules")}${button("close", t("Got it", "知道了"), null, "btn primary")}</div>`
  }`;
    d.showModal();
    d.scrollTop = 0;
  }
  function resetFilters() {
    query = "";
    logFilter = "ALL";
    filterCountry = "*";
    filterReason = "*";
    pageNo = 0;
  }
  function setSource(next, records = loaded) {
    if (next === "import") loaded = records;
    source = next;
    if (next !== "import") loaded = [];
    selected = "ALL";
    resetFilters();
    dataRows = makeRows();
  }
  function setRange(n) {
    range = n;
    dataRows = makeRows();
    resetFilters();
  }
  function navigate(next, preserve = false) {
    if (!preserve) resetFilters();
    if (next !== "check") {
      config.custom = false;
      result = null;
    }
    if (next !== "batch") rawBatch = false;
    menu = false;
    error = "";
    view = next;
    render();
    window.scrollTo(0, 0);
  }
  function render() {
    document.documentElement.lang = chinese ? "zh-CN" : "en";
    document.title = t(...titles[view]) + " · Preflight";
    document.body.classList.toggle("show-nav", menu);
    sidebar();
    const inner = {
      home,
      log: () => logPanel(false),
      check: checkPage,
      batch: batchPage,
      risk: riskPage,
      cost: costPage,
      bench: benchmark,
      rules: rulebook,
    }[view]();
    const footer =
      source === "import" && ["home", "log"].includes(view)
        ? t("Imported results · this tab only", "导入结果 · 仅本标签页")
        : (view === "check" && config.custom) || (view === "batch" && rawBatch)
          ? t("Local checks · no SMS sent", "本机检查 · 不发送短信")
          : source === "traffic" && ["home", "log"].includes(view)
            ? t("Synthetic traffic · 25 replayed cases", "模拟流量 · 25 个案例回放")
            : t("Synthetic examples · no SMS sent", "合成示例 · 不发送短信");
    $("#main").innerHTML =
      heading() +
      `<div class="stack">${inner}</div><footer class="footer"><span>${footer}</span>${button("data", t("Where the data come from", "数据说明"), "info", "link")}</footer>`;
    if (view === "home") {
      drawPlot();
      bindMix(counts());
    }
  }
  function reloadRows() {
    $("#matches").innerHTML = results(view === "home");
    const ex = $('[data-action="export"]');
    if (ex) ex.disabled = !filtered().length;
  }
  function csvText() {
    const fields = [
      "record",
      "source",
      "plan_region",
      "mode",
      "route",
      "decision",
      "category",
      "reason",
      "policy",
      "as_of",
    ];
    const lines = filtered().map((row) => {
      const r = row.report;
      return [
        idOf(row),
        source === "import" ? "imported" : "synthetic",
        r.layers.region,
        r.mode,
        r.route,
        r.decision,
        r.category,
        r.reason,
        r.rules,
        r.as_of,
      ].join(",");
    });
    return [fields.join(","), ...lines].join("\r\n") + "\r\n";
  }
  function exportCsv() {
    const url = URL.createObjectURL(new Blob([csvText()], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "preflight-" + (source === "import" ? "results" : "demo") + ".csv";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  }
  async function post(kind, body) {
    if (!DATA.live) throw Error();
    const r = await fetch("/check/" + kind, {
      method: "POST",
      headers: { "Content-Type": "application/octet-stream", "X-Preflight-Request": "1" },
      body,
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
    });
    if (!r.ok) throw Error();
    return r.json();
  }
  async function validate() {
    if (!DATA.live || busy || !config.custom) return;
    const input = $("#raw");
    const opts = { mode: config.mode, route: config.route, raw_number: input.value };
    if (config.context) opts[config.mode === "idd" ? "origin" : "region"] = config.context;
    input.value = "";
    busy = true;
    error = "";
    result = null;
    render();
    const pending = $("#raw");
    try {
      const [report] = await post("single", JSON.stringify(opts));
      if ($("#raw") === pending) result = report;
    } catch {
      if ($("#raw") === pending)
        error = t(
          "The check failed. Make sure the local dashboard is still running.",
          "检查失败，请确认本地引擎正在运行。",
        );
    } finally {
      busy = false;
      if ($("#raw") === pending) render();
      else unlockInputs();
    }
  }
  function unlockInputs() {
    for (const control of all('#file,#raw,[data-action="validate"]')) control.disabled = false;
    const button = $('[data-action="validate"]');
    if (button) button.innerHTML = ico("check") + t("Check locally", "本机检查");
  }
  function readReport(row, i) {
    // Imported files cannot provide HTML, links, user identifiers or unbounded labels.
    if (
      !row ||
      typeof row !== "object" ||
      row.record !== i + 1 ||
      "raw_number" in row ||
      "handoff" in row ||
      typeof row.reason !== "string" ||
      typeof row.category !== "string" ||
      !row.layers ||
      typeof row.layers !== "object" ||
      Array.isArray(row.layers) ||
      !keys.slice(1).includes(row.decision) ||
      !Object.hasOwn(reasons, row.reason) ||
      !Object.hasOwn(explain, row.category) ||
      !Array.isArray(row.evidence) ||
      row.evidence.length > 32 ||
      !row.evidence.every((x) => typeof x === "string" && Object.hasOwn(tips, x)) ||
      !["UNKNOWN", "digits", "idd", "national", "plus"].includes(row.mode) ||
      !["UNKNOWN", ...Object.keys(DATA.policy.routes)].includes(row.route)
    )
      throw Error();
    const expectedAction =
      { PREFLIGHT_PASSED: "ALLOW", INSUFFICIENT_EVIDENCE: "REVIEW" }[row.category] || "REJECT";
    if (
      row.decision !== expectedAction ||
      (row.reason === "UNCHANGED") !== (row.decision === "ALLOW")
    )
      throw Error();
    const safe = (v, re) => {
      if (typeof v !== "string" || !re.test(v) || /[0-9]{7}/.test(v)) throw Error();
      return v;
    };
    const r = {
      mode: row.mode,
      route: row.route,
      category: row.category,
      reason: row.reason,
      decision: row.decision,
      evidence: row.evidence,
      rules: safe(row.rules, /^\d{4}\.\d{2}\.\d{2}\.\d{1,4}$/),
      as_of: safe(row.as_of, /^\d{4}-\d\d-\d\d$/),
      library: safe(row.library, /^\d+\.\d+\.\d+$/),
      target: safe(row.target, /^[A-Z_]{1,42}$/),
      next_step: {
        INVALID_INPUT: "Check the agreed format and ask for a new submission.",
        NUMBER_PLAN_CONFLICT: "Check the applicable numbering plan before resubmitting.",
        ROUTE_UNSUPPORTED: "Look for a route that accepts the number as submitted.",
        PREFLIGHT_PASSED: "Keep the original number. Delivery is still unknown.",
        INSUFFICIENT_EVIDENCE: "Check the missing details and when the evidence applies.",
      }[row.category],
      layers: {},
    };
    for (const key of Object.keys(layers))
      r.layers[key] = safe(row.layers[key] ?? "UNKNOWN", /^[\p{L}0-9_ ./&()'-]{1,80}$/u);
    if (!/^(?:[A-Z]{2}|001|UNKNOWN)$/.test(r.layers.region)) throw Error();
    return { id: i + 1, report: r };
  }
  async function handleFile(file) {
    if (!file || busy) return;
    const status = $("#fileState");
    busy = true;
    error = "";
    status.textContent = t("Reading checks…", "正在读取…");
    try {
      const csv = file.name.toLowerCase().endsWith(".csv");
      if (
        file.size > (rawBatch ? DATA.maxBytes : 5 * 1024 * 1024) ||
        (!csv && !file.name.toLowerCase().endsWith(".jsonl"))
      )
        throw Error();
      let imported;
      if (rawBatch) {
        imported = (await post(csv ? "csv" : "jsonl", file)).map((r) => ({
          id: r.record,
          report: r,
        }));
      } else {
        if (csv) throw Error();
        const lines = (await file.text()).trim().split(/\r?\n/);
        if (!lines.length || lines.length > DATA.maxRows) throw Error();
        imported = lines.map((line, i) => readReport(JSON.parse(line), i));
      }
      if ($("#fileState") !== status) return;
      setSource("import", imported);
      navigate("home");
    } catch {
      if ($("#fileState") === status) {
        status.textContent = t(
          "Couldn’t read the batch. Check the file type, columns, size and row count. For a redacted report, use the JSONL output from sms-preflight batch.",
          "无法读取。请检查类型、字段、文件大小及行数。脱敏结果应来自批量命令行输出。",
        );
        status.className = "warning";
        $("#file").value = "";
      }
    } finally {
      busy = false;
      unlockInputs();
    }
  }
  function mount() {
    chinese = navigator.language.toLowerCase().startsWith("zh");
    $("#sheet").addEventListener("close", () => {
      $("#sheet").replaceChildren();
    });
    document.addEventListener("change", (e) => {
      const { id, value } = e.target;
      switch (id) {
        case "range":
          setRange(Number(value));
          break;
        case "curve":
          selected = value;
          break;
        case "status":
          logFilter = value;
          pageNo = 0;
          filterReason = "*";
          return reloadRows();
        case "country":
          filterCountry = value;
          pageNo = 0;
          filterReason = "*";
          return reloadRows();
        case "sample":
          chooseCase(Number(value));
          break;
        case "riskSet":
          riskSet = value;
          break;
        case "mode":
        case "route":
        case "context": {
          if (id === "mode") config.context = "";
          config[id] = value;
          result = null;
          error = "";
          const pending = $("#raw")?.value;
          render();
          if (pending && $("#raw")) $("#raw").value = pending;
          return;
        }
        case "file":
          return handleFile(e.target.files[0]);
        default:
          return;
      }
      render();
    });
    document.addEventListener("input", (e) => {
      const { id, value } = e.target;
      if (id === "search") {
        query = value;
        pageNo = 0;
        filterReason = "*";
        reloadRows();
      }
      if (id === "held" || id === "loss") {
        if (id === "held") held = Number(value);
        else loss = Number(value);
        $("#countHeld").value = held;
        $("#costLoss").value = loss.toFixed(2);
        $("#simulation").innerHTML = simulation();
      }
    });
    function toggleMenu() {
      menu = !menu;
      document.body.classList.toggle("show-nav", menu);
      if (menu) $("#rail button").focus();
    }
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && menu) toggleMenu();
    });
    document.addEventListener("click", (e) => {
      if (e.target.id === "shade") return toggleMenu();
      if (e.target.id === "sheet" && e.clientX < $("#sheet").getBoundingClientRect().left)
        return $("#sheet").close();
      const node = e.target.closest("[data-nav],[data-action],[data-row],[data-filter]");
      if (!node) return;
      const { nav, action, filter, row, idx, topic, key } = node.dataset;
      if (nav) return navigate(nav);
      if (filter) {
        resetFilters();
        logFilter = filter;
        return navigate("log", true);
      }
      if (row) return openSheet(dataRows.find((x) => x.id === Number(row)));
      switch (action) {
        case "menu":
          return toggleMenu();
        case "lang":
          chinese = !chinese;
          menu = false;
          break;
        case "run":
          chooseCase(2);
          if (DATA.live) prepareLocal();
          return navigate("check");
        case "data":
          return openSheet(null, "data");
        case "help":
          return openSheet(null, topic);
        case "close":
          return $("#sheet").close();
        case "gotoRules":
          $("#sheet").close();
          return navigate("rules");
        case "try":
          $("#sheet").close();
          chooseCase(Number(idx));
          return navigate("check");
        case "details":
          return openSheet({
            id: config.sample + 1,
            mask: config.custom ? null : DATA.catalog[config.sample].masked,
            report: config.custom ? result : fixtureReport(),
            standalone: true,
          });
        case "all":
          return navigate("log", true);
        case "causeLog":
          resetFilters();
          if (key === "UNCHANGED") logFilter = "ALLOW";
          else {
            logFilter = selected;
            filterReason = key;
          }
          return navigate("log", true);
        case "reason":
          filterReason = filterReason === key ? "*" : key;
          pageNo = 0;
          return reloadRows();
        case "clear":
          resetFilters();
          break;
        case "prev":
          pageNo--;
          return reloadRows();
        case "next":
          pageNo++;
          return reloadRows();
        case "export":
          return exportCsv();
        case "compare":
          previous = !previous;
          break;
        case "reset":
          setSource("traffic");
          break;
        case "cases":
          setSource("cases");
          return navigate("home");
        case "openBatch":
          setSource("import");
          return navigate("home");
        case "restore":
          chooseCase(config.sample);
          break;
        case "inputType":
          chooseCase(config.sample);
          if (key === "custom") prepareLocal();
          break;
        case "batchType":
          rawBatch = key === "raw";
          error = "";
          break;
        case "validate":
          return validate();
        case "feedback":
          feedback = key === "on";
          break;
        default:
          return;
      }
      render();
    });
    let resizeId;
    window.addEventListener("resize", () => {
      clearTimeout(resizeId);
      resizeId = setTimeout(drawPlot, 80);
    });
    setSource("traffic");
    render();
  }
  return {
    mount,
    counts,
    series,
    setRange,
    setSource,
    readReport,
    csvText,
    tickIndices,
    home,
    riskPage,
    costPage,
    benchmark,
    checkPage,
    batchPage,
  };
}
if (typeof module !== "undefined" && module.exports) {
  module.exports = createDashboard;
} else {
  createDashboard(JSON.parse(document.getElementById("model").textContent)).mount();
}
