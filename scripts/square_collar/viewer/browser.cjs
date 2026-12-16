// Validate the local document at two widths, using the native extraction as a comparison.
"use strict";
const { chromium } = require("playwright-core");
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const fs = require("node:fs");
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const [dir, native, out] = process.argv.slice(2);
const model = JSON.parse(fs.readFileSync(native));
const file = path.resolve(dir, "Curves.html");
const url = pathToFileURL(file).href;
const digest = (f) =>
  crypto.createHash("sha256").update(fs.readFileSync(f)).digest("hex");
async function proof() {
  assert.equal(model.sha, digest(path.resolve(dir, "Curves_Assembly.FCStd")));
  fs.mkdirSync(out);
  const b = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
    args: ["--disable-gpu"],
  });
  const errors = [];
  const views = [],
    collars = [];
  try {
    const page = await b.newPage();
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(msg.text());
    });
    await page.route("**/*", (route) =>
      route.request().url() === url ? route.continue() : route.abort(),
    );
    await page.goto(url);
    assert.equal(
      await page.locator("#source").getAttribute("title"),
      model.sha,
    );
    assert.equal(
      await page.locator("header a").getAttribute("href"),
      "Curves_Assembly.FCStd",
    );
    assert.equal(await page.locator("#heading").textContent(), "C1A · C1-02");
    for (const [width, height] of [
      [1360, 910],
      [390, 844],
    ]) {
      await page.setViewportSize({ width, height });
      assert.ok(await page.locator("header a").isVisible());
      for (const run of ["C1A", "C2A"]) {
        const c = model.runs[run].collar;
        await page.locator("#collars button").filter({ hasText: c.id }).click();
        for (const [cut, label, z] of [
          ["Sleeve", "Sleeve", 1405],
          ["Bolts", "Leg holes", 1412],
          ["Flange", "Flange", 1436],
          ["Opening", "Opening", 1356],
        ]) {
          await page.locator("#cuts button").filter({ hasText: label }).click();
          assert.equal(
            await page.locator("#heading").textContent(),
            run + " · " + c.id,
          );
          assert.ok(
            (await page.locator("#plane").textContent()).includes(String(z)),
          );
          const clearance = await page.locator("#clearance").textContent();
          assert.ok(
            clearance.includes("2.00 mm") && clearance.includes("2.25 mm"),
          );
          assert.equal(
            await page.locator("#diagram [data-profile=leg]").getAttribute("d"),
            c.leg[cut],
          );
          const collar = page.locator("#diagram [data-profile=collar]");
          if (cut === "Opening") assert.equal(await collar.count(), 0);
          else assert.equal(await collar.getAttribute("d"), c.sleeve[cut]);
          if (cut === "Opening" || cut === "Flange") {
            const layer = cut === "Opening" ? "Lower" : "Upper";
            assert.equal(
              await page
                .locator("#diagram [data-profile=former]")
                .getAttribute("d"),
              model.runs[run].parts.find((p) => p.name === layer + "Former")[
                layer
              ],
            );
          }
          const pilots = await page.locator("#diagram [data-pilot]").count();
          assert.equal(pilots, cut === "Flange" ? 4 : 0);
          const valid = await page.evaluate(
            ({ x, y, cut, sign }) => {
              const filled = (name, u, v) =>
                document
                  .querySelector("[data-profile=" + name + "]")
                  .isPointInFill(new DOMPoint(x + u, -y - sign * v));
              const inside = document
                .querySelector("#diagram")
                .getBoundingClientRect();
              const fits = [
                ...document.querySelectorAll(
                  "[data-profile=leg],[data-profile=collar]",
                ),
              ].every((el) => {
                const box = el.getBoundingClientRect();
                return (
                  box.left > inside.left &&
                  box.right < inside.right &&
                  box.top > inside.top &&
                  box.bottom < inside.bottom
                );
              });
              if (
                !fits ||
                document.documentElement.scrollWidth > innerWidth ||
                filled("leg", 0, 0) ||
                !filled("leg", 12, 12)
              )
                return false;
              if (cut === "Opening")
                return !filled("former", 0, 0) && filled("former", 21, 0);
              if (filled("collar", 0, 0) || !filled("collar", 22, 0))
                return false;
              if (cut === "Bolts")
                return !filled("collar", -22, 0) && !filled("collar", 0, 22);
              if (cut === "Flange")
                for (const u of [-28, 28])
                  for (const v of [-28, 28])
                    if (filled("collar", u, v) || filled("former", u, v))
                      return false;
              return true;
            },
            {
              x: c.leg.box[0] + 20,
              y: c.leg.box[1] + 20,
              cut,
              sign: run === "C1A" ? 1 : -1,
            },
          );
          assert.ok(valid, run + " " + cut + " occupancy or fit");
          await page.screenshot({
            path: path.join(out, run + "-" + cut + "-" + width + ".png"),
            fullPage: true,
          });
          await page.locator("#toggle").click();
          assert.equal(await page.locator("[data-profile=context]").count(), 0);
          await page.locator("#toggle").click();
          collars.push([width, run, cut]);
        }
        await page.locator("#detail").click();
        assert.equal(
          await page.locator("[data-collar]").getAttribute("d"),
          c.sleeve.Sleeve,
        );
        await page.locator("#detail").click();
      }
      for (const [run, group] of Object.entries(model.runs)) {
        await page.locator("#runs button").filter({ hasText: run }).click();
        const selects = page.locator("#selector button");
        assert.equal(await selects.count(), Object.keys(group.ends).length);
        for (const [num, end] of Object.entries(group.ends)) {
          await selects.filter({ hasText: "Web " + num }).click();
          for (const layer of ["Upper", "Lower"]) {
            await page
              .locator("#layers button")
              .filter({ hasText: layer })
              .click();
            const got = await page.evaluate(() => ({
              heading: document.querySelector("#heading").textContent,
              parts: document.querySelector("#parts").textContent,
              plane: document.querySelector("#plane").textContent,
              planeOutside:
                document.querySelector("#plane").getBoundingClientRect()
                  .bottom <
                document.querySelector("#diagram").getBoundingClientRect().top,
              fits: document.documentElement.scrollWidth <= innerWidth,
              stats: [...document.querySelectorAll("#schedule b")].map(
                (e) => e.textContent,
              ),
              axes: [...document.querySelectorAll("#diagram [data-axis]")].map(
                (e) => [
                  e.dataset.axis,
                  e.transform.baseVal[0].matrix.e,
                  e.transform.baseVal[0].matrix.f,
                ],
              ),
              paths: [
                ...document.querySelectorAll("#diagram path[fill-rule]"),
              ].map((e) => e.getAttribute("d")),
              positive:
                document.getElementById("diagram").viewBox.baseVal.width > 0,
              valid: [
                ...document.querySelectorAll("#diagram path[fill-rule]"),
              ].every((p) => p.getTotalLength() > 0),
            }));
            assert.equal(
              got.stats.length,
              end[layer].pilots.length
                ? 5
                : end[layer].fingers.length === 2
                  ? 5
                  : 3,
            );
            assert.ok(
              got.fits && got.valid && got.positive && got.planeOutside,
            );
            assert.equal(got.heading, run + " · Web " + num);
            assert.ok(
              got.parts.includes(end.id) &&
                got.parts.includes(
                  group.parts.find((p) => p.name === layer + "Former").id,
                ),
            );
            assert.ok(got.plane.includes(layer === "Upper" ? "1444" : "1356"));
            assert.equal(
              got.stats[0],
              end[layer].fingers.map(([d]) => d.toFixed(2)).join("  ·  "),
            );
            assert.equal(
              got.stats[1],
              end[layer].pilots.length ? end[layer].pilots[0].toFixed(2) : "—",
            );
            assert.equal(got.stats[2], end[layer].inset.toFixed(2));
            assert.deepEqual(
              got.paths.sort(),
              group.parts
                .flatMap((p) => [p.context, p[layer]])
                .filter(Boolean)
                .sort(),
            );
            const occupancy = await page.evaluate(
              ({ end, layer, former }) => {
                const read = (d, id) => {
                  const p = document.querySelector(
                    '[data-part="' + id + '"][data-slice="' + layer + '"]',
                  );
                  const q = new DOMPoint(
                    end.tip[0] + end.axis[0] * d,
                    -end.tip[1] - end.axis[1] * d,
                  );
                  return p.isPointInFill(q);
                };
                const stations = end[layer].fingers.map(([d]) => [
                  read(d, end.id),
                  read(d, former),
                ]);
                const holes = end[layer].pilots.map((d) => read(d, former));
                const front =
                  end[layer].fingers.length === 1 && holes.length
                    ? [read(10, end.id), read(10, former)]
                    : null;
                return { stations, holes, front };
              },
              {
                end,
                layer,
                former: group.parts.find((p) => p.name === layer + "Former").id,
              },
            );
            assert.ok(
              occupancy.stations.every(([web, former]) => web && !former),
              run + num + layer + " wrong finger or socket",
            );
            assert.ok(
              occupancy.holes.every((occupied) => !occupied),
              run + num + layer + " blocked bore",
            );
            if (occupancy.front)
              assert.deepEqual(
                occupancy.front,
                [false, true],
                run + num + layer + " residual front socket or finger",
              );
            const expected = Object.values(group.ends).flatMap((e) =>
              e[layer].pilots.map((d) => [
                e.id,
                e.tip[0] + d * e.axis[0],
                -e.tip[1] - d * e.axis[1],
              ]),
            );
            assert.equal(got.axes.length, expected.length);
            for (const [part, x, y] of expected)
              assert.ok(
                got.axes.some(
                  ([id, u, v]) =>
                    id === part && Math.hypot(x - u, y - v) < 0.0003,
                ),
              );
            const gap = {
              C2A08: [
                575,
                646.623312,
                575,
                696.623312,
                "50.00 mm",
                "05D-05",
                "40 mm minimum",
              ],
              C2B03: [
                649.247009,
                622.623312,
                661.5,
                608.944398,
                "18.36 mm",
                "06D-01",
                "unchanged",
              ],
            }[run + num];
            if (gap) {
              const [x1, y1, x2, y2, caption, cheek, rule] = gap;
              const label = await page.locator("#clearance").innerText();
              assert.ok(
                label.includes(caption) &&
                  label.includes(cheek) &&
                  label.includes(rule),
              );
              assert.equal(
                await page.locator("#gap-label").textContent(),
                caption,
              );
              const drawn = await page
                .locator("#gap-line")
                .evaluate((line) =>
                  ["x1", "y1", "x2", "y2"].map((k) =>
                    Number(line.getAttribute(k)),
                  ),
                );
              for (const [i, ref] of [x1, -y1, x2, -y2].entries())
                assert.ok(Math.abs(drawn[i] - ref) < 0.00001);
              assert.equal(
                await page.locator("[data-cheek]").getAttribute("d"),
                group.parts.find((p) => p.id === cheek).context,
              );
              const box = await page.locator("#measurement rect").boundingBox();
              const status = await page.evaluate(
                ({ end, layer }) => {
                  const block = document
                    .querySelector("#measurement rect")
                    .getBoundingClientRect();
                  const other = [
                    ...document.querySelectorAll(
                      "#diagram [data-axis], #plane",
                    ),
                  ].map((e) => e.getBoundingClientRect());
                  const transform = document
                    .querySelector("#diagram")
                    .getScreenCTM();
                  for (const [d, w] of end[layer].fingers) {
                    const [x, y] = [
                      end.tip[0] + end.axis[0] * d,
                      -end.tip[1] - end.axis[1] * d,
                    ];
                    const top = new DOMPoint(x - w / 2, y - 6).matrixTransform(
                      transform,
                    );
                    const bot = new DOMPoint(x + w / 2, y + 6).matrixTransform(
                      transform,
                    );
                    other.push({
                      left: top.x,
                      top: top.y,
                      right: bot.x,
                      bottom: bot.y,
                    });
                  }
                  return other.every(
                    (r) =>
                      r.right < block.left ||
                      r.left > block.right ||
                      r.top > block.bottom ||
                      r.bottom < block.top,
                  );
                },
                { end, layer },
              );
              assert.ok(
                status,
                run + num + " " + layer + " clearance label collision",
              );
              const diagram = await page.locator("#diagram").boundingBox();
              assert.ok(
                box.x > diagram.x &&
                  box.x + box.width < diagram.x + diagram.width &&
                  box.y > diagram.y &&
                  box.y + box.height < diagram.y + diagram.height,
              );
              await page.screenshot({
                path: path.join(
                  out,
                  run + num + "-" + layer + "-" + width + ".png",
                ),
                fullPage: true,
              });
            } else {
              assert.equal(await page.locator("#measurement").count(), 0);
              assert.equal(await page.locator("#clearance").isVisible(), false);
            }
            views.push([width, run, num, layer]);
            if (
              ["C1A07", "C1B03", "C3B02", "C2B07", "C3A05"].includes(
                run + num,
              ) &&
              layer === "Upper"
            )
              await page.screenshot({
                path: path.join(out, run + num + "-" + width + ".png"),
                fullPage: true,
              });
            assert.equal(
              await page.locator('[data-guide="1417"]').getAttribute("d"),
              group.parts.find((p) => p.id === end.id).context,
            );
            await page.locator("#toggle").click();
            assert.equal(await page.locator('[data-guide="1417"]').count(), 0);
            assert.equal(await page.locator("#measurement").count(), 0);

            assert.equal(
              await page.locator("#diagram path[fill-rule]").count(),
              group.parts.filter((p) => p[layer]).length,
            );
            await page.locator("#toggle").click();
          }
        }
        await page.locator("#detail").click();
        assert.equal(await page.locator("#measurement").count(), 0);
        const markers = page.locator(".target");
        assert.equal(await markers.count(), Object.keys(group.ends).length);
        if (run === "C2B")
          await page.screenshot({
            path: path.join(out, "run-" + width + ".png"),
            fullPage: true,
          });
        for (const num of Object.keys(group.ends)) {
          await page
            .locator('[data-web="' + num + '"]')
            .click({ timeout: 3000 });
          assert.equal(
            await page.locator("#heading").textContent(),
            run + " · Web " + num,
          );
          await page.locator("#detail").click();
        }
        await page.locator("#detail").click();
      }
    }
    assert.deepEqual(errors, []);
    assert.equal(views.length, 60);
    assert.equal(collars.length, 16);
    const report = {
      status: "PASS",
      viewer_sha256: digest(file),
      native_sha256: model.sha,
      sections_sha256: digest(native),
      browser: b.version(),
      playwright: require("playwright-core/package.json").version,
      node: process.version,
      views,
      collars,
    };
    fs.writeFileSync(
      path.join(out, "proof.json"),
      JSON.stringify(report, null, 2) + "\n",
      { flag: "wx" },
    );
    console.log(
      "PASS",
      views.length,
      "joint views,",
      collars.length,
      "collar views and overview controls",
    );
  } finally {
    await b.close();
  }
}
proof().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
