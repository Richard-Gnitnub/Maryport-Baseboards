// Renders a local, standalone review sheet with Chromium at its intended size.
'use strict';
const { chromium } = require('playwright-core');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const assert = require('node:assert/strict');
const svg = path.resolve(process.argv[2]);
assert.match(svg, /\.svg$/);
const png = process.argv[3] || svg.replace(/\.svg$/, '.png');
assert.match(png, /\.png$/);
const register = JSON.parse(fs.readFileSync(svg.replace(/\.svg$/, '.json')));
async function proof() {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 2000, height: 1300 },
      deviceScaleFactor: 1,
    });
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    page.on('console', (msg) => {
      if (msg.type() === 'error') errors.push(msg.text());
    });
    const local = pathToFileURL(svg).href;
    await page.route('**/*', (route) =>
      route.request().url() === local ? route.continue() : route.abort(),
    );
    await page.goto(local);
    const defects = await page.evaluate(async () => {
      await document.fonts.ready;
      const labels = [...document.querySelectorAll('text')];
      const rects = labels.map((e) => e.getBoundingClientRect());
      const defects = [];
      for (const [i, a] of rects.entries()) {
        if (
          a.left < 0 ||
          a.right > 2000 ||
          a.top < 0 ||
          a.bottom > 1300 ||
          !a.width ||
          !a.height
        )
          defects.push('Outside sheet ' + labels[i].textContent);
        for (let j = 0; j < i; j++) {
          const b = rects[j];
          if (
            a.left < b.right &&
            a.right > b.left &&
            a.top < b.bottom &&
            a.bottom > b.top
          )
            defects.push(
              'Overlap ' +
                labels[i].textContent +
                ' / ' +
                labels[j].textContent,
            );
        }
      }
      if (
        document.documentElement.scrollWidth !== 2000 ||
        document.documentElement.scrollHeight !== 1300
      )
        defects.push('Canvas size');
      return defects;
    });
    assert.deepEqual([...errors, ...defects], []);
    for (const id of [...Object.keys(register.parts), ...register.details]) {
      const delta = await page.evaluate((id) => {
        const part = document.getElementById(id);
        const old = part.getAttribute('transform');
        const box = part.getBoundingClientRect();
        const y = box.y;
        part.setAttribute('transform', 'translate(0 -10) ' + (old || ''));
        const change = part.getBoundingClientRect().y - y;
        if (old === null) part.removeAttribute('transform');
        else part.setAttribute('transform', old);
        return [box.width, box.height, change];
      }, id);
      assert.ok(
        delta[0] > 1 && delta[1] > 1 && Math.abs(delta[2] + 10) < 0.01,
        'Group move ' + id,
      );
    }
    const preview = await page.screenshot({ fullPage: true });
    fs.writeFileSync(png, preview, { flag: 'wx' });
    console.log('PASS', browser.version(), png, preview.length, 'bytes');
  } finally {
    await browser.close();
  }
}
proof().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
