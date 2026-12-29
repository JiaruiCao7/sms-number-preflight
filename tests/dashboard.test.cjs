"use strict";

// Exercise the same JavaScript that ships inside the portable HTML. No DOM or web server.
const test = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const createDashboard = require("../sms_preflight/ui/app.js");
const html = readFileSync(
  process.env.PREFLIGHT_HTML || path.join(__dirname, "../examples/dashboard.html"),
  "utf8",
);
const data = JSON.parse(
  html.split('<script id="model" type="application/json">')[1].split("</script>")[0],
);

test("all date ranges reconcile the daily series, status cards and CSV", () => {
  const app = createDashboard(data);
  app.setSource("traffic");
  for (const n of [7, 14, 28]) {
    app.setRange(n);
    const totals = app.counts();
    const lines = app.csvText().trimEnd().split("\r\n").slice(1);
    assert.equal(lines.length, totals.ALL);
    assert.equal(new Set(lines.map((line) => line.split(",")[0])).size, totals.ALL);
    assert.equal(totals.ALL, totals.REVIEW + totals.ALLOW + totals.REJECT);
    for (const [key, value] of Object.entries(totals)) {
      const seq = app.series(key);
      assert.equal(seq.length, 2 * n);
      assert.equal(
        seq.slice(n).reduce((a, b) => a + b, 0),
        value,
      );
      if (key !== "ALL")
        assert.equal(lines.filter((line) => line.split(",")[5] === key).length, value);
    }
  }
});
test("the case view counts each fixture once and exports no recipient column", () => {
  const app = createDashboard(data);
  app.setSource("cases");
  assert.equal(app.counts().ALL, 25);
  assert.equal(app.csvText().trimEnd().split("\r\n").length, 26);
  assert.doesNotMatch(app.csvText(), /raw_number|recipient|handoff|••••/);
  assert.match(app.home(), /Top reasons/);
  assert.match(app.home(), /data-key="UNCHANGED" data-action="causeLog"/);
  assert.doesNotMatch(app.home(), /id="plot"|class="spark"/);
  assert.deepEqual(app.series("ALL"), []);
});
test("local and portable views expose different input controls", () => {
  const portable = createDashboard(data);
  const local = createDashboard({ ...data, live: true });
  assert.equal(data.live, false);
  assert.doesNotMatch(portable.checkPage(), /Local input|id="raw"/);
  assert.match(local.checkPage(), /Local input/);
  assert.doesNotMatch(portable.batchPage(), /Run locally/);
  assert.match(local.batchPage(), /Run locally/);
});
test("replay reports round-trip through the redacted importer", () => {
  const app = createDashboard(data);
  const reports = data.reports.map((r, i) => app.readReport({ ...r, record: i + 1 }, i));
  app.setSource("import", reports);
  assert.equal(app.counts().ALL, reports.length);
  assert.match(app.home(), /ROW-0001/);
  assert.doesNotMatch(app.home(), /Current period|Previous period|••••/);
  assert.equal(app.csvText().trimEnd().split("\r\n").length, reports.length + 1);
  app.setSource("traffic");
  assert.doesNotMatch(app.csvText(), /ROW-0001/);
});
test("imports reject recipient fields and untrusted output labels", () => {
  const app = createDashboard(data);
  const row = { record: 1, ...data.reports[data.catalog[0].base] };
  for (const patch of [
    { record: 2 },
    { raw_number: "private" },
    { handoff: "private" },
    { rules: "=formula" },
    { decision: "REJECT" },
    { mode: "<html>" },
    { reason: ["UNCHANGED"] },
    { evidence: ["<span>"] },
    { layers: { ...row.layers, region: "=formula" } },
  ]) {
    assert.throws(() => app.readReport({ ...row, ...patch }, 0));
  }
  const imported = app.readReport({ ...row, next_step: "<img>", custom: "private" }, 0);
  assert.doesNotMatch(JSON.stringify(imported), /<img>|private/);
});
test("labels stay separated on small and wide charts", () => {
  const app = createDashboard(data);
  for (const n of [1, 2, 7, 10, 14, 28]) {
    for (const w of [165, 263, 415, 559, 905]) {
      const ix = app.tickIndices(n, w);
      assert.equal(ix.at(0), 0);
      assert.equal(ix.at(-1), n - 1);
      for (let i = 1; i < ix.length; i++) assert.ok(((ix[i] - ix[i - 1]) * w) / (n - 1) >= 67.99);
    }
  }
});
test("independent experiments preserve missing feedback and the stated denominator", () => {
  const app = createDashboard(data);
  assert.match(app.riskPage(), /Current provider/);
  assert.match(app.riskPage(), /Unknown[\s\S]*400/);
  assert.match(app.costPage(), /Entries per issued OTP[\s\S]*Unknown/);
  assert.match(app.costPage(), /88\.9%/);
  assert.match(app.benchmark(), /9 \/ 9/);
});
