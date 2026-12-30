// Real service worker on a disposable test origin. Only synthetic API data and
// the named public build files can be served. Never point this at a live site.
const assert = require("node:assert/strict");
const { readFileSync, readdirSync } = require("node:fs");
const { createServer } = require("node:http");
const { join, resolve, extname } = require("node:path");
const { once } = require("node:events");
const tools = resolve(process.argv[2]);
const dist = resolve(process.argv[3]);
const { chromium } = require(join(tools, "node_modules/playwright-core"));
const mime = {
  ".css": "text/css",
  ".js": "text/javascript",
  ".html": "text/html",
  ".png": "image/png",
  ".webmanifest": "application/manifest+json",
};
const paths = [
  "/",
  "/icon-192.png",
  "/icon-512.png",
  "/manifest.webmanifest",
  ...readdirSync(join(dist, "assets"))
    .filter((n) => /^index-[\w-]+\.(js|css)$/.test(n))
    .map((n) => "/assets/" + n),
];
assert.equal(paths.length, 6);
const files = new Map(
  [...paths, "/sw.js"].map((path) => [path, readFileSync(join(dist, path === "/" ? "index.html" : path))]),
);
const manifest = JSON.parse(files.get("/manifest.webmanifest"));
assert.equal(manifest.display, "standalone");
for (const key of ["id", "scope", "start_url"]) assert.equal(manifest[key], "/");
for (const icon of manifest.icons) {
  const bytes = files.get(icon.src);
  assert.equal(icon.sizes, `${bytes.readUInt32BE(16)}x${bytes.readUInt32BE(20)}`);
}
let disconnected = false,
  version = 1,
  locked = false,
  writes = 0,
  reads = 0;
const server = createServer((req, res) => {
  if (disconnected) return req.socket.destroy();
  res.setHeader("Cache-Control", "no-store");
  res.setHeader(
    "Content-Security-Policy",
    "default-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
  );
  res.setHeader("X-Content-Type-Options", "nosniff");
  if (req.method !== "GET") {
    writes++;
    return res.writeHead(403).end();
  }
  if (files.has(req.url)) {
    let body = files.get(req.url);
    if (req.url === "/sw.js" && version !== 1)
      body = body.toString().replace(/const revision = '[a-f0-9]+'/, `const revision = 'test-${version}'`);
    if (version === 2 && req.url === "/icon-512.png") body = "not the expected asset";
    res.setHeader("Content-Type", mime[extname(req.url)] || mime[".html"]);
    return res.end(body);
  }
  res.setHeader("Content-Type", "application/json");
  if (req.url === "/api/workspace") {
    reads++;
    if (locked) return res.writeHead(401).end("{}");
    return res.end(
      JSON.stringify({
        name: "Private Orchard",
        zone: "Asia/Kolkata",
        accent: "ocean",
        version: 1,
        capability: "readonly",
        fresh: true,
        view_id: "sample",
        as_of: "2026-12-29T00:00:00Z",
        devices: [],
        summary: [],
        events: [],
      }),
    );
  }
  if (req.url === "/api/status") return res.end('{"identity":"unavailable"}');
  res.writeHead(404).end("{}");
});

// Chromium emulation only: the standalone flag does not install the app.
async function deviceChecks(context, origin) {
  const page = await context.newPage();
  await page.addInitScript(() => Object.defineProperty(navigator, "standalone", { value: true }));
  const cdp = await context.newCDPSession(page);
  const portrait = { top: 47, bottom: 34, left: 0, right: 0 };
  const landscape = { top: 0, bottom: 21, left: 44, right: 44 };
  const button = (name) => page.getByRole("button", { name, exact: true });
  await page.setViewportSize({ width: 390, height: 600 });
  await cdp.send("Emulation.setSafeAreaInsetsOverride", { insets: portrait });
  await page.goto(origin);
  await page.getByText("Access overview", { exact: true }).waitFor();
  await page.keyboard.press("Tab");
  await page.locator(".skip-main:focus-visible").waitFor();
  assert(await button("Skip to main content").evaluate((el) => {
    const box = el.getBoundingClientRect();
    return box.top >= 47 && box.bottom <= innerHeight - 34 && box.height >= 48 &&
      getComputedStyle(el).transitionDuration === "0s";
  }));
  await page.keyboard.press("Enter");
  await page.locator("main:focus").waitFor();
  await button("Toggle navigation").tap();
  await button("Help & guidance").tap();
  await page.getByText("OmniFlow is installed.").waitFor();
  await page.keyboard.press("Escape");
  await page.locator('.top [aria-controls="navigation"]:focus').waitFor();
  await page.keyboard.press("Control+k");
  await page.locator("dialog input:focus").waitFor();
  for (const [width, height, insets] of [
    [320, 420, portrait], [568, 320, landscape], [844, 390, landscape],
    [900, 390, landscape], [390, 600, portrait],
  ]) {
    await page.setViewportSize({ width, height });
    await cdp.send("Emulation.setSafeAreaInsetsOverride", { insets });
    assert(await page.locator("dialog").evaluate((el, safe) => {
      const r = el.getBoundingClientRect();
      return el.scrollWidth <= el.clientWidth && document.body.scrollWidth <= innerWidth &&
        r.left >= safe.left && r.right <= innerWidth - safe.right &&
        r.top >= safe.top && r.bottom <= innerHeight - safe.bottom;
    }, insets), `Dialog outside safe area at ${width}`);
    await page.keyboard.press("ArrowUp");
    await page.locator("dialog .result:focus").waitFor();
    assert(await page.locator("dialog .result:focus").evaluate((el) => {
      const box = el.getBoundingClientRect(), dialog = el.closest("dialog").getBoundingClientRect();
      return box.top >= dialog.top && box.bottom <= dialog.bottom && box.height >= 48;
    }), `Hidden keyboard result at ${width}`);
    await page.keyboard.press("ArrowDown");
    await page.locator("dialog input:focus").waitFor();
  }
  await page.keyboard.press("Escape");
  await page.close();
  console.log("PASS keyboard bypass, simulated standalone, touch drawer and rotating safe areas");
}

async function run(browser) {
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  const origin = `http://127.0.0.1:${server.address().port}`;
  const context = await browser.newContext({ reducedMotion: "reduce", hasTouch: true });
  context.setDefaultTimeout(8000);
  const errors = [];
  context.on("weberror", (error) => errors.push(error.error().name));
  const page = await context.newPage();
  await page.goto(origin);
  await page.getByText("Access overview", { exact: true }).waitFor();
  await page.waitForFunction(() => !!navigator.serviceWorker.controller);
  const cdp = await context.newCDPSession(page);
  const detected = await cdp.send("Page.getAppManifest");
  assert.equal(detected.url, origin + "/manifest.webmanifest");
  assert.deepEqual(detected.errors, []);
  assert.equal(JSON.parse(detected.data).name, manifest.name);
  const report = await cdp.send("Page.getInstallabilityErrors");
  assert.deepEqual(report.installabilityErrors, []);
  const keys = (p) =>
    p.evaluate(async () => {
      const names = (await caches.keys()).filter((n) => n.startsWith("omniflow-public-"));
      return Promise.all(
        names.map(async (name) => [name, (await (await caches.open(name)).keys()).map((r) => r.url).sort()]),
      );
    });
  const baseline = await keys(page);
  assert.equal(baseline.length, 1);
  assert.deepEqual(baseline[0][1], paths.map((p) => origin + p).sort());
  await deviceChecks(context, origin);
  await page.bringToFront();
  // A synthetic event exercises the UI only, not native OS installation.
  await page.evaluate(() => {
    window.prompts = 0;
    const event = new Event("beforeinstallprompt", { cancelable: true });
    event.prompt = async () => {
      window.prompts++;
      return { outcome: "dismissed" };
    };
    window.dispatchEvent(event);
  });
  await page.getByRole("button", { name: "Install OmniFlow" }).click();
  await page.getByText("Installation dismissed.").waitFor();
  assert.equal(await page.evaluate(() => window.prompts), 1);
  await page.reload();
  await page.getByText("Access overview", { exact: true }).waitFor();
  assert((await page.locator("body").innerText()).includes("Private Orchard"));
  assert.deepEqual(
    await page.evaluate(async () =>
      Promise.all([
        fetch("/api/workspace"),
        fetch("/?private=1"),
        fetch("/api/change", { method: "POST" }),
        fetch("/activate"),
      ]).then((results) => results.map((r) => r.status)),
    ),
    [200, 404, 403, 404],
  );
  assert.deepEqual(await keys(page), baseline);
  locked = true;
  const before = reads;
  disconnected = true;
  await context.setOffline(true);
  await page.getByText("Offline · Private workspace locked").waitFor();
  assert(!(await page.locator("body").innerText()).includes("Private Orchard"));
  await page.reload();
  await page.getByText("Offline · Private workspace locked").waitFor();
  await page.locator(".offline-lock h1:focus").waitFor();
  for (const [width, height] of [[320, 800], [390, 800], [667, 320], [900, 800], [1366, 800]]) {
    await page.setViewportSize({ width, height });
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    const box = await page.getByRole("button", { name: "Check connection" }).boundingBox();
    assert(box.width >= 48 && box.height >= 48);
  }
  await page.keyboard.press("Tab");
  await page.locator(".offline-lock button:focus-visible").waitFor();
  await page.keyboard.press("Enter");
  await page.getByText("Unable to connect. Check your network.").waitFor();
  await page.locator(".offline-lock button:focus").waitFor();
  assert.equal(
    await page.evaluate(async () =>
      fetch("/api/workspace").then(
        () => false,
        () => true,
      ),
    ),
    true,
  );
  assert.equal(reads, before);
  disconnected = false;
  await context.setOffline(false);
  await page.evaluate(() => window.dispatchEvent(new Event("online")));
  await page.getByText("Finish setup", { exact: true }).waitFor();
  await page.locator("main:focus").waitFor();
  await page.getByRole("button", { name: "Check verification status" }).click();
  await page.getByText("Identity service not connected. Private data stays locked.").waitFor();
  await page.keyboard.press("Escape");
  assert(reads > before);
  assert.equal(writes, 1);
  assert.deepEqual(await keys(page), baseline);
  console.log("PASS manifest, prompt UI, public cache, offline reload, revocation and no replay");

  await page.evaluate(() => caches.open("unrelated"));
  async function update(next) {
    version = next;
    const state = await page.evaluate(async () => {
      const reg = await navigator.serviceWorker.ready;
      const result = new Promise((resolve) =>
        reg.addEventListener(
          "updatefound",
          () => {
            const worker = reg.installing;
            worker.addEventListener("statechange", () => {
              if (["installed", "redundant"].includes(worker.state)) resolve(worker.state);
            });
          },
          { once: true },
        ),
      );
      await reg.update();
      return result;
    });
    assert.equal(state, next === 2 ? "redundant" : "installed");
  }
  await update(2);
  assert.deepEqual(await keys(page), baseline);
  await update(3);
  await page.getByText(/Update ready/).waitFor();
  assert.equal((await keys(page)).length, 2);
  const active = await page.evaluate(async () => {
    const reg = await navigator.serviceWorker.ready;
    return !!reg.active && !!reg.waiting;
  });
  assert(active);
  await page.close();
  const reopened = await context.newPage();
  await reopened.goto(origin);
  await reopened.waitForFunction(
    async () => (await caches.keys()).length === 2 && !!navigator.serviceWorker.controller,
  );
  assert.deepEqual(await keys(reopened), [["omniflow-public-v1-test-3", baseline[0][1]]]);
  assert(await reopened.evaluate(() => caches.has("unrelated")));
  assert.deepEqual(errors, []);
  console.log("PASS rejected damaged update, waiting lifecycle and scoped cache cleanup");
  await context.close();
}
(async () => {
  const browser = await chromium.launch({
    executablePath: join(tools, "chromium"),
    args: ["--disable-gpu"],
    env: { HOME: tools, LD_LIBRARY_PATH: join(tools, "lib") },
  });
  try {
    await run(browser);
  } finally {
    await browser.close();
    server.close();
    server.closeAllConnections();
  }
})().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
