// UI smoke test for the plugins, driven over raw CDP (Node >= 22, no dependencies).
//
// Opens an isolated browser context on a remote Chromium, authenticates every request with the
// Stash API key read from stdin (so the key never appears on the command line or in output),
// visits pages, and reports JS exceptions / console errors plus per-page DOM checks.
//
//   <api key on stdin> | node cdp-smoke.mjs <cdp-http-url> <stash-url> <checks.json>
//
// checks.json: [{ "name": "...", "path": "/scenes/1", "clicks": ["Filters"], "expect": ["X Slider"] }]
// "clicks" are link/button/tab texts clicked in order before checking; "expect" are texts that
// must appear in document.body.innerText.
import { readFileSync } from "node:fs";

const [cdpHttp, stashUrl, checksFile] = process.argv.slice(2);
const apiKey = readFileSync(0, "utf8").trim();
const checks = JSON.parse(readFileSync(checksFile, "utf8"));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const version = await (await fetch(`${cdpHttp}/json/version`)).json();
const ws = new WebSocket(version.webSocketDebuggerUrl.replace(/ws:\/\/[^/]+/, cdpHttp.replace(/^http/, "ws")));
await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });

let nextId = 1;
const pending = new Map();
const listeners = [];
ws.onmessage = (m) => {
  const msg = JSON.parse(m.data);
  if (msg.id && pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id);
    pending.delete(msg.id);
    msg.error ? reject(new Error(msg.error.message)) : resolve(msg.result);
  } else if (msg.method) {
    listeners.forEach((l) => l(msg));
  }
};
const send = (method, params = {}, sessionId) =>
  new Promise((resolve, reject) => {
    const id = nextId++;
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params, sessionId }));
  });

const { browserContextId } = await send("Target.createBrowserContext", { disposeOnDetach: true });
const { targetId } = await send("Target.createTarget", { url: "about:blank", browserContextId });
const { sessionId } = await send("Target.attachToTarget", { targetId, flatten: true });

let problems = [];
listeners.push((msg) => {
  if (msg.sessionId !== sessionId) return;
  if (msg.method === "Runtime.exceptionThrown") {
    const d = msg.params.exceptionDetails;
    problems.push(`EXCEPTION ${d.exception?.description?.split("\n")[0] ?? d.text} @ ${d.url ?? ""}:${d.lineNumber}`);
  } else if (msg.method === "Runtime.consoleAPICalled" && msg.params.type === "error") {
    problems.push(`console.error ${msg.params.args.map((a) => a.value ?? a.description ?? "").join(" ").slice(0, 300)}`);
  } else if (msg.method === "Log.entryAdded" && msg.params.entry.level === "error") {
    problems.push(`log ${msg.params.entry.text.slice(0, 200)} ${msg.params.entry.url ?? ""}`);
  }
});

await send("Runtime.enable", {}, sessionId);
await send("Log.enable", {}, sessionId);
await send("Page.enable", {}, sessionId);
await send("Network.enable", {}, sessionId);
await send("Network.setExtraHTTPHeaders", { headers: { ApiKey: apiKey } }, sessionId);
await send("Emulation.setDeviceMetricsOverride", { width: 1600, height: 1000, deviceScaleFactor: 1, mobile: false }, sessionId);

const evaluate = async (expression) =>
  (await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true }, sessionId)).result.value;

const clickText = (text) => evaluate(`(() => {
  const want = ${JSON.stringify(text)};
  const els = [...document.querySelectorAll("a, button, [role=tab], .nav-link, .dropdown-item")];
  const el = els.find((e) => e.innerText?.trim() === want) || els.find((e) => e.innerText?.trim().startsWith(want));
  if (!el) return false;
  el.click();
  return true;
})()`);

let failed = 0;
for (const c of checks) {
  problems = [];
  await send("Page.navigate", { url: stashUrl + c.path }, sessionId);
  await sleep(c.wait ?? 6000);
  const notes = [];
  for (const t of c.clicks ?? []) {
    notes.push(`click "${t}": ${(await clickText(t)) ? "ok" : "NOT FOUND"}`);
    await sleep(2500);
  }
  const text = (await evaluate("document.body.innerText")) ?? "";
  const missing = (c.expect ?? []).filter((e) => !text.includes(e));
  const extra = c.eval ? await evaluate(c.eval) : undefined;
  const ok = missing.length === 0 && problems.length === 0 && !notes.some((n) => n.includes("NOT FOUND"));
  if (!ok) failed++;
  console.log(`${ok ? "PASS" : "FAIL"}  ${c.name}  (${c.path})`);
  notes.forEach((n) => console.log(`      ${n}`));
  if (missing.length) console.log(`      missing text: ${missing.join(" | ")}`);
  if (extra !== undefined) console.log(`      eval: ${JSON.stringify(extra)}`);
  [...new Set(problems)].forEach((p) => console.log(`      ${p}`));
}

await send("Target.closeTarget", { targetId });
await send("Target.disposeBrowserContext", { browserContextId });
ws.close();
process.exit(failed ? 1 : 0);
