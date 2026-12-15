// Exercise the actual relative link without opening an interactive FreeCAD session.
"use strict";
const { chromium } = require("playwright-core");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const fs = require("node:fs");
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const [dir, output] = process.argv.slice(2);
const model = path.resolve(dir, "Curves_Assembly.FCStd");
const html = path.resolve(dir, "Curves.html");
const digest = (f) =>
  crypto.createHash("sha256").update(fs.readFileSync(f)).digest("hex");
const url = pathToFileURL(html).href;
const target = pathToFileURL(model).href;

async function check() {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
    args: ["--disable-gpu"],
  });
  try {
    const page = await browser.newPage({
      acceptDownloads: true,
      viewport: { width: 1360, height: 910 },
    });
    await page.route("**/*", (r) =>
      [url, target].includes(r.request().url()) ? r.continue() : r.abort(),
    );
    await page.goto(url);
    const link = page.locator("header a");
    assert.equal(await link.evaluate((a) => a.href), target);
    assert.equal(
      await page.locator("#source").getAttribute("title"),
      digest(model),
    );
    const [download] = await Promise.all([
      page.waitForEvent("download", { timeout: 5000 }),
      link.click(),
    ]);
    assert.equal(download.suggestedFilename(), "Curves_Assembly.FCStd");
    assert.equal(digest(await download.path()), digest(model));
    const result = {
      status: "PASS",
      target: download.suggestedFilename(),
      sha256: digest(model),
      viewer_sha256: digest(html),
      browser: browser.version(),
    };
    fs.writeFileSync(output, JSON.stringify(result, null, 2) + "\n", {
      flag: "wx",
    });
    console.log("PASS", result.target, result.sha256);
  } finally {
    await browser.close();
  }
}
check().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
