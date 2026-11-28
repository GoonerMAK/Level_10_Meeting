const fs = require("node:fs");
const path = require("node:path");
const { chromium, request } = require("@playwright/test");

const API = process.env.API_URL || "http://localhost:8000";
const WEB = process.env.WEB_URL || "http://localhost:3000";
const OUT = path.join(__dirname, "out");
const RAW = path.join(__dirname, "raw");
const REPO = path.resolve(__dirname, "..", "..");
const PUBLISHED = path.join(REPO, "docs", "evidence");
const SHOWN_RESPONSE_HEADERS = ["set-cookie", "retry-after", "location"];

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const redact = (value) => value.replace(/session=[^;]+/, "session=<redacted>");
const escapeHtml = (text) => String(text).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

async function signIn(userId) {
  const context = await request.newContext({ baseURL: API });
  const response = await context.post("/api/auth/sign-in", { data: { user_id: userId } });
  if (!response.ok()) throw new Error(`sign-in ${userId}: ${response.status()}`);
  return context;
}

async function call(context, who, method, url, { data, headers = {}, pick = (body) => body } = {}) {
  const response = await context.fetch(url, { method, data, headers });
  const text = await response.text();
  const body = text ? JSON.parse(text) : null;
  const shownHeaders = Object.entries(response.headers())
    .filter(([name]) => SHOWN_RESPONSE_HEADERS.includes(name))
    .map(([name, value]) => `${name}: ${redact(value)}`);
  return { who, method, url, headers, data, status: response.status(), shownHeaders, body, shown: pick(body) };
}

const STATUS_TEXT = { 200: "OK", 201: "Created", 204: "No Content", 403: "Forbidden", 404: "Not Found", 409: "Conflict", 422: "Unprocessable", 429: "Too Many Requests" };

function stepHtml(step, index) {
  const requestHeaders = Object.entries(step.headers).map(([name, value]) => `<div class="hdr">${escapeHtml(name)}: ${escapeHtml(value)}</div>`).join("");
  const requestBody = step.data ? `<pre class="req">${escapeHtml(JSON.stringify(step.data))}</pre>` : "";
  const responseHeaders = step.shownHeaders.map((line) => `<div class="hdr">${escapeHtml(line)}</div>`).join("");
  const responseBody = step.shown === undefined || step.shown === null ? "" : `<pre>${escapeHtml(JSON.stringify(step.shown, null, 2))}</pre>`;
  const kind = step.status < 300 ? "ok" : "err";
  return `<section class="step">
    <div class="line"><span class="n">${index + 1}</span><span class="who">${escapeHtml(step.who)}</span><span class="m">${step.method}</span><span class="u">${escapeHtml(step.url)}</span></div>
    ${requestHeaders}${requestBody}
    <div class="line"><span class="badge ${kind}">${step.status} ${STATUS_TEXT[step.status] || ""}</span></div>
    ${responseHeaders}${responseBody}
  </section>`;
}

function pageHtml(title, note, inner) {
  return `<!doctype html><html><head><meta charset="utf-8"><style>
    body { margin: 0; background: #0c0a09; font-family: "Segoe UI", Inter, Helvetica, Arial, sans-serif; }
    .card { width: 870px; box-sizing: border-box; padding: 24px 28px; background: #1c1917; color: #e7e5e4; border: 1px solid #44403c; border-radius: 16px; }
    h1 { margin: 0; font-size: 20px; color: #fafaf9; }
    .note { margin: 6px 0 14px; font-size: 14px; color: #a8a29e; }
    .step { border-top: 1px solid #292524; padding: 12px 0 4px; }
    .line { display: flex; gap: 10px; align-items: baseline; margin-bottom: 6px; font-size: 14px; }
    .n { width: 22px; height: 22px; border-radius: 11px; background: #292524; color: #d6d3d1; font-size: 12px; display: inline-flex; align-items: center; justify-content: center; flex: none; }
    .who { color: #a8a29e; font-size: 13px; }
    .m { font-family: Consolas, "Cascadia Mono", ui-monospace, monospace; font-weight: 700; color: #fafaf9; }
    .u { font-family: Consolas, "Cascadia Mono", ui-monospace, monospace; color: #e7e5e4; word-break: break-all; }
    .badge { font-family: Consolas, ui-monospace, monospace; font-size: 13px; font-weight: 700; padding: 2px 10px; border-radius: 10px; }
    .badge.ok { background: #e7e5e4; color: #1c1917; }
    .badge.err { border: 1.5px solid #d6d3d1; color: #fafaf9; }
    .hdr { font-family: Consolas, ui-monospace, monospace; font-size: 13px; color: #a8a29e; margin: 0 0 4px 32px; }
    pre { margin: 4px 0 8px 32px; padding: 10px 12px; background: #0c0a09; border-radius: 8px; font-family: Consolas, "Cascadia Mono", ui-monospace, monospace; font-size: 13px; line-height: 1.45; color: #e7e5e4; white-space: pre-wrap; word-break: break-word; }
    pre.req { color: #d6d3d1; }
    pre.term { margin-left: 0; }
    .grid { display: flex; gap: 16px; }
    .grid figure { margin: 0; flex: 1; }
    .grid img { width: 100%; border: 1px solid #44403c; border-radius: 10px; display: block; }
    figcaption { font-size: 13px; color: #a8a29e; margin-top: 6px; }
  </style></head><body><div class="card"><h1>${escapeHtml(title)}</h1><div class="note">${escapeHtml(note)}</div>${inner}</div></body></html>`;
}

let renderPage;

async function render(slug, html, raw) {
  await renderPage.setContent(html, { waitUntil: "load" });
  await renderPage.locator(".card").screenshot({ path: path.join(OUT, `${slug}.png`) });
  if (raw !== undefined) fs.writeFileSync(path.join(RAW, `${slug}.json`), JSON.stringify(raw, null, 2) + "\n");
  console.log(`wrote ${slug}.png`);
}

const apiCard = (slug, title, note, steps) => render(slug, pageHtml(title, note, steps.map(stepHtml).join("")), steps);

function textCard(slug, title, note, file) {
  const text = fs.readFileSync(path.join(RAW, file), "utf8").replace(/\r/g, "").trimEnd();
  return render(slug, pageHtml(title, note, `<pre class="term">${escapeHtml(text)}</pre>`));
}

async function pictureCard(slug, title, note, pictures) {
  const figures = pictures.map(({ buffer, caption }) => `<figure><img src="data:image/png;base64,${buffer.toString("base64")}"><figcaption>${escapeHtml(caption)}</figcaption></figure>`).join("");
  await render(slug, pageHtml(title, note, `<div class="grid">${figures}</div>`));
}

async function browserAs(browser, name, teamPath) {
  const context = await browser.newContext({ baseURL: WEB, viewport: { width: 1280, height: 860 } });
  const page = await context.newPage();
  await page.goto("/sign-in");
  await page.getByRole("button", { name }).click();
  await page.waitForURL(/\/teams\//);
  await page.goto(teamPath);
  return page;
}

async function serverCards() {
  const blake = await signIn("u2");
  const casey = await signIn("u3");
  const ellis = await signIn("u5");
  const avery = await signIn("u1");

  const sourced = (key) => (list) => list.filter((item) => item[key]).slice(0, 1);
  await apiCard("issue-source", "An Issue's source is a Measurable and week pair", "The Issue made from an off-track score carries both; a plain Issue carries neither.", [
    await call(blake, "Blake", "GET", "/api/teams/team_lead/issues", {
      pick: (list) => [...sourced("source")(list), ...list.filter((item) => !item.source).slice(0, 1)].map(({ id, title, source }) => ({ id, title, source })),
    }),
  ]);
  await apiCard("todo-source", "A To-Do keeps its source Issue", "Each To-Do made in IDS points back to the Issue it came from.", [
    await call(blake, "Blake", "GET", "/api/teams/team_lead/todos", {
      pick: ({ todos }) => sourced("source_issue")(todos).map(({ id, title, done_at, source_issue }) => ({ id, title, done_at, source_issue })),
    }),
  ]);
  await apiCard("not-found-not-forbidden", "Another team's data is 404, not 403", "Casey is only on Leadership. Sales' Issues and a made-up team look the same.", [
    await call(casey, "Casey (Leadership only)", "GET", "/api/teams/team_sales/issues"),
    await call(casey, "Casey (Leadership only)", "GET", "/api/teams/no_such_team/issues"),
  ]);
  await apiCard("observer-refused", "Role checks in the services", "Ellis is an Observer on Leadership: reading works, writing is refused.", [
    await call(ellis, "Ellis (Observer)", "GET", "/api/teams/team_lead/issues", { pick: (list) => `${list.length} Issues` }),
    await call(ellis, "Ellis (Observer)", "POST", "/api/teams/team_lead/issues", { data: { title: "Observer tries to add an Issue" } }),
  ]);
  await apiCard("errors-422-409", "422 when the request is wrong, 409 when it clashes", "A bad value is the caller's mistake; solving a solved Issue clashes with current data.", [
    await call(blake, "Blake", "PUT", "/api/measurables/m1/scores/2026-11-02", { data: { value: "lots" } }),
    await call(blake, "Blake", "POST", "/api/issues/i6/solve", { data: { resolution_note: "Solved again" } }),
  ]);
  const signInStep = await call(await request.newContext({ baseURL: API }), "Browser", "POST", "/api/auth/sign-in", { data: { user_id: "u2" }, pick: () => undefined });
  await apiCard("signed-cookie", "Signed cookie, no session table", "Sign-in returns a signed, HttpOnly cookie; nothing is stored server side.", [signInStep]);

  const key = `evidence-${Date.now()}`;
  const newIssue = { title: "Weekend on-call has gaps" };
  await apiCard("idempotency-key", "Idempotency-Key on New Issue", "The same key sent twice, as a double submit or a retry would, returns the first Issue.", [
    await call(blake, "Blake", "POST", "/api/teams/team_lead/issues", { data: newIssue, headers: { "Idempotency-Key": key }, pick: ({ id, title }) => ({ id, title }) }),
    await call(blake, "Blake", "POST", "/api/teams/team_lead/issues", { data: newIssue, headers: { "Idempotency-Key": key }, pick: ({ id, title }) => ({ id, title }) }),
  ]);

  await sleep(11_000);
  const toggles = [];
  for (let n = 0; n < 21; n += 1) {
    toggles.push(await call(blake, "Blake", "POST", `/api/todos/t30/${n % 2 === 0 ? "done" : "undo"}`, { pick: () => undefined }));
  }
  const refused = toggles.at(-1);
  const summary = { ...refused, url: `${refused.url}   (change 21 of 21 in under 10 s)`, shown: refused.body };
  await apiCard("write-limit", "Write limit: 20 changes per 10 seconds", `Changes 1–20 returned ${[...new Set(toggles.slice(0, 20).map((step) => step.status))].join(", ")}; the 21st is refused with Retry-After. (Done and undo alternate, so the To-Do ends as it started.)`, [summary]);

}

async function lateServerCards() {
  await sleep(11_000);
  const blake = await signIn("u2");
  const avery = await signIn("u1");
  const makeIssue = (who) => call(blake, who, "POST", "/api/measurables/m1/scores/2026-10-05/issue", { pick: ({ id, title, source }) => ({ id, title, source }) });
  await apiCard("make-issue-201-200", "Make it an Issue: insert, or return the existing one", "New deals closed was off-track the week of Oct 5. The second click gets the same Issue, not an error.", [
    await makeIssue("Blake, first click"),
    await makeIssue("Blake, second click"),
  ]);
  await apiCard("admin-every-team", "Admins can open every team", "Avery is an Admin and a member of Leadership only, yet sees every team.", [
    await call(avery, "Avery (Admin)", "GET", "/api/teams", { pick: (list) => list.map(({ id, name }) => ({ id, name })) }),
  ]);
  await apiCard("audit-trail", "Audit trail", "Who, when, and each field's before and after, newest first (two entries shown).", [
    await call(blake, "Blake", "GET", "/api/teams/team_lead/activity", { pick: (list) => list.slice(0, 2) }),
  ]);
}

async function meetingShots(browser) {
  const dana = await browserAs(browser, "Dana Diaz", "/teams/team_ops");
  const harper = await browserAs(browser, "Harper Hill", "/teams/team_ops");
  await dana.getByRole("button", { name: "Start meeting" }).click();
  await dana.getByRole("dialog").getByRole("button", { name: "Start meeting" }).click();
  await dana.getByRole("heading", { level: 1, name: "Scorecard" }).waitFor();
  await harper.getByRole("link", { name: /Join meeting/ }).click();
  await harper.getByRole("heading", { level: 1, name: "Scorecard" }).waitFor();

  const danaApi = await signIn("u4");
  const harperApi = await signIn("u8");
  const active = await call(danaApi, "Dana", "GET", "/api/teams/team_ops/meetings/active");
  const meetingId = active.body.id;

  await dana.getByRole("button", { name: "Next: IDS" }).click();
  await dana.getByRole("heading", { level: 1, name: "IDS" }).waitFor();
  await harper.getByRole("heading", { level: 1, name: "IDS" }).waitFor({ timeout: 2_000 });
  await sleep(1_500);
  await pictureCard("two-browsers-in-sync", "One WebSocket per open team page", "Dana (facilitator) moved to IDS; Harper's browser followed on its own, with the same time left.", [
    { buffer: await dana.screenshot(), caption: "Dana, facilitator" },
    { buffer: await harper.screenshot(), caption: "Harper, following" },
  ]);

  const beforeReload = await harper.screenshot();
  await harper.reload();
  await harper.getByRole("heading", { level: 1, name: "IDS" }).waitFor();
  await sleep(1_000);
  await pictureCard("refresh-keeps-state", "Postgres owns the meeting", "Harper refreshed mid-meeting and came back to the same section, timer and attendees.", [
    { buffer: beforeReload, caption: "Before refresh" },
    { buffer: await harper.screenshot(), caption: "After refresh" },
  ]);

  const timing = ({ section, started_at, section_ends_at, server_now, over_time }) => ({ section, started_at, section_ends_at, server_now, over_time });
  const first = await call(danaApi, "Dana", "GET", `/api/meetings/${meetingId}`, { pick: timing });
  await sleep(3_000);
  const second = await call(harperApi, "Harper", "GET", `/api/meetings/${meetingId}`, { pick: timing });
  await apiCard("no-server-ticks", "No server ticks", "The state carries the section's end time and the server's now; each browser counts down from its own gap. Read 3 s apart.", [first, second]);
  await apiCard("two-clocks", "Two clocks", "Timestamps tick (server_now moves), while \"today\" stays on APP_NOW, so the current Scorecard week does not.", [
    await call(danaApi, "Dana", "GET", "/api/teams/team_ops/scorecard", { pick: ({ current_week }) => ({ current_week }) }),
    { ...second, shown: { server_now: second.body.server_now } },
  ]);
  await apiCard("one-meeting-per-team", "One running meeting per team", "Harper presses Start while Dana's meeting runs: 200 and the same meeting, joined, not a second one.", [
    await call(harperApi, "Harper", "POST", "/api/teams/team_ops/meetings", { pick: ({ id, facilitator, section }) => ({ id, facilitator, section }) }),
  ]);
  await apiCard("next-names-section", "Next names the section it leaves", "An old tab still showing Scorecard presses Next; the meeting is already in IDS, so nothing is skipped.", [
    await call(danaApi, "Dana (old tab)", "POST", `/api/meetings/${meetingId}/next`, { data: { from_section: "scorecard" } }),
  ]);

  await dana.getByRole("button", { name: "Next: Conclude" }).click();
  await harper.getByRole("heading", { level: 1, name: "Conclude" }).waitFor({ timeout: 2_000 });
  await dana.getByRole("group", { name: "Your rating" }).getByRole("button", { name: "9", exact: true }).click();
  await harper.getByRole("group", { name: "Your rating" }).getByRole("button", { name: "8", exact: true }).click();
  await sleep(1_000);
  await dana.getByRole("button", { name: "End meeting" }).click();
  await dana.getByRole("dialog").getByRole("button", { name: "End meeting" }).click();
  await dana.getByRole("heading", { level: 1, name: "Meeting summary" }).waitFor();
  await sleep(1_000);
  await dana.screenshot({ path: path.join(OUT, "meeting-summary.png") });
  console.log("wrote meeting-summary.png");

  await apiCard("summary-by-time-window", "Summary worked out when read", "Issues solved and To-Dos created between start and end, found by time window, not stored links.", [
    await call(danaApi, "Dana", "GET", `/api/meetings/${meetingId}/summary`, {
      pick: ({ started_at, ended_at, scorecard_week, issues_solved, todos_created, rating }) => ({ started_at, ended_at, scorecard_week, issues_solved: issues_solved.length, todos_created: todos_created.length, rating }),
    }),
  ]);
}

async function pageShots(browser) {
  const context = await browser.newContext({ baseURL: WEB, viewport: { width: 1280, height: 760 } });
  const page = await context.newPage();
  await page.goto("/sign-in");
  await page.screenshot({ path: path.join(OUT, "sign-in.png") });
  console.log("wrote sign-in.png");

  const blake = await browserAs(browser, "Blake Brooks", "/teams/team_lead");
  await blake.setViewportSize({ width: 1280, height: 900 });
  await blake.getByRole("heading", { name: "Scorecard" }).first().waitFor();
  await sleep(1_000);
  await blake.screenshot({ path: path.join(OUT, "scorecard-statuses.png") });
  console.log("wrote scorecard-statuses.png");

  const docs = await (await browser.newContext({ viewport: { width: 1280, height: 900 } })).newPage();
  await docs.goto(`${API}/docs`);
  await docs.locator(".opblock-tag-section").first().waitFor();
  for (const tag of ["issues", "meetings", "todos"]) {
    await docs.locator(`#operations-tag-${tag}`).scrollIntoViewIfNeeded();
    await docs.locator(".opblock-tag-section").filter({ has: docs.locator(`#operations-tag-${tag}`) }).screenshot({ path: path.join(OUT, `api-docs-${tag}.png`) });
    console.log(`wrote api-docs-${tag}.png`);
  }
  const solve = docs.locator(".opblock").filter({ has: docs.locator('[data-path="/api/issues/{issue_id}/solve"]') });
  await solve.locator(".opblock-summary").click();
  await solve.locator(".responses-table").waitFor();
  await solve.locator(".responses-wrapper").screenshot({ path: path.join(OUT, "api-docs-solve-errors.png") });
  console.log("wrote api-docs-solve-errors.png");
}

async function textCards() {
  await textCard("test-clock-restart", "The clock pauses while the server is stopped", "tests/test_clock.py, against its own test database.", "clock.txt");
  await textCard("test-auto-end", "A meeting nobody has open for 30 minutes ends itself", "tests/test_live.py, on a fixed clock moved forward by hand.", "autoend.txt");
  await textCard("test-one-issue", "Simultaneous clicks make one Issue; solved mid-click retries", "tests/test_issues.py: 10 clicks from 4 users, and an Issue solved between tries.", "issues.txt");
  await textCard("test-idempotency", "Idempotency-Key under simultaneous clicks and retries", "tests/test_idempotency.py", "idem.txt");
  await textCard("db-unique-indexes", "The database decides: partial unique indexes", "One unsolved Issue per Measurable and week; one running meeting per team.", "index.txt");
}

function publishLinked() {
  const decisions = fs.readFileSync(path.join(REPO, "DECISIONS.md"), "utf8");
  const linked = [...new Set([...decisions.matchAll(/docs\/evidence\/([a-z0-9-]+\.png)/g)].map((match) => match[1]))];
  fs.mkdirSync(PUBLISHED, { recursive: true });
  for (const file of linked) {
    const source = path.join(OUT, file);
    if (fs.existsSync(source)) fs.copyFileSync(source, path.join(PUBLISHED, file));
    else console.warn(`not generated: ${file}`);
  }
  console.log(`published ${linked.length} images linked from DECISIONS.md to docs/evidence`);
}

async function main() {
  fs.mkdirSync(RAW, { recursive: true });
  fs.mkdirSync(OUT, { recursive: true });
  const only = process.argv.slice(2);
  const run = (name) => only.length === 0 || only.includes(name);
  const browser = await chromium.launch();
  renderPage = await (await browser.newContext({ viewport: { width: 920, height: 600 }, deviceScaleFactor: 2 })).newPage();
  try {
    if (run("text")) await textCards();
    if (run("server")) await serverCards();
    if (run("server") || run("server-late")) await lateServerCards();
    if (run("pages")) await pageShots(browser);
    if (run("meeting")) await meetingShots(browser);
  } finally {
    await browser.close();
  }
  if (only.length === 0) publishLinked();
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
