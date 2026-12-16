// Maryport item 4. Project true millimetre coordinates onto the review sheet.
// Local X runs towards the fascia and +v runs away from the mating cheek.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
function source(file, expected) {
  const raw = fs.readFileSync(path.resolve(__dirname, file));
  if (crypto.createHash('sha256').update(raw).digest('hex') !== expected)
    throw Error('Unrecognised survey ' + file);
  return JSON.parse(raw);
}
const c = source(
  '../collar-review/sections.json',
  'a111c620c5ec3ec9719cf4a752bb35414deb35a8b77069fc865509bf790d111f',
).C1A;
const trial = {
  centre: [47, 35],
  leg: [40, 40],
  body: [48.4, 48.4, 72],
  bore: 40.4,
  wall: 4,
  flange: [66, 66, 4],
  B_opening: 41.2,
  pilot: [2, 9],
  flange_bore: 3.2,
  stations: [
    [19, 7],
    [75, 7],
    [75, 63],
    [19, 63],
  ],
  leg_holes: 6.2,
  levels: [20, 50],
  clearance_web: 2.25,
  clearance_cheek: 2,
  shift: [-2.9, 14.9],
};
const range = (n, fn) => Array.from({ length: n + 1 }, (_, i) => fn(i / n));
const rect = (l, b, r, t) => [
  [l, b],
  [r, b],
  [r, t],
  [l, t],
];
const square = (d) => rect(47 - d / 2, 35 - d / 2, 47 + d / 2, 35 + d / 2);
const id = (name) => 'id="' + name + '"';
const circle = (u, v, r, project) =>
  range(48, (t) =>
    project(
      u + r * Math.cos(2 * Math.PI * t),
      v + r * Math.sin(2 * Math.PI * t),
    ),
  );
const leg = (x, y) => c.extrusion.map(([u, v]) => [u - 49.9 + x, v - 20.1 + y]);
const ccw = (arr) =>
  arr.reduce(
    (a, [x, y], i) =>
      a + x * arr[(i + 1) % arr.length][1] - y * arr[(i + 1) % arr.length][0],
    0,
  ) > 0
    ? arr
    : [...arr].reverse();
function rim(profile) {
  // Reconnect only the 50 mm gap previously occupied by a curved support.
  const arc = (i, v) => {
    const [x, y, r] = profile.arcs[i];
    return x + (i === 0 ? -1 : 1) * Math.sqrt(r * r - (v - y) ** 2);
  };
  const slope = (i, v) =>
    (profile.arcs[i][1] - v) / (arc(i, v) - profile.arcs[i][0]);
  const bridge = (t) =>
    (2 * t ** 3 - 3 * t * t + 1) * arc(1, 31) +
    (t ** 3 - 2 * t * t + t) * 50 * slope(1, 31) +
    (-2 * t ** 3 + 3 * t * t) * arc(2, 81) +
    (t ** 3 - t * t) * 50 * slope(2, 81);
  const j = profile.outline.findIndex(([x, y]) => x === 82 && y === 0);
  if (j < 0) throw Error('Lost tangent');
  const y1 = profile.outline[j + 1][1];
  const edge = [
    ...range(10, (t) => [arc(0, t * y1), t * y1]),
    ...range(10, (t) => {
      const y = y1 + t * (31 - y1);
      return [arc(1, y), y];
    }).slice(1),
    ...range(30, (t) => [bridge(t), 31 + 50 * t]).slice(1),
    ...range(7, (t) => [arc(2, 81 + 9 * t), 81 + 9 * t]).slice(1),
  ];
  // Replacing the old open notch in B gives the same outside boundary as A.
  return {
    edge,
    outline: [...profile.outline.slice(0, 6), ...edge, profile.outline.at(-1)],
  };
}
function helpers(s) {
  const {
    emit,
    path: shape,
    line,
    poly,
    pt,
    ink,
    text,
    teal,
    slate,
    paper,
    front,
    violet,
    end,
  } = s;
  const run = (pts) => 'M' + pts.map(pt).join('L');
  const dash = 'stroke-dasharray="7 6"';
  const metal = '#34556b',
    dark = '#134f4c',
    wood = '#905820';
  const flat = (proj, points, z) => points.map(([x, y]) => proj(x, y, z));
  const side = (proj, pts, z0, z1, f, stroke = dark, w = 1.55) =>
    shape(
      poly([...flat(proj, pts, z0), ...flat(proj, [...pts].reverse(), z1)]),
      f,
      stroke,
      w,
    );
  const surface = (proj, arr, z, colour, outline = dark, w = 1.8, extra = '') =>
    shape(poly(flat(proj, arr, z)), colour, outline, w, extra);
  const paint = (p, arr, fill, colour = ink, w = 1.65, extra = '') =>
    shape(poly(arr.map(([x, y]) => p(x, y))), fill, colour, w, extra);
  const grad = (key, a, b, x = '1', y = '.1') =>
    emit(
      '<linearGradient id="' +
        key +
        '" x1="0" y1="0" x2="' +
        x +
        '" y2="' +
        y +
        '"><stop stop-color="' +
        a +
        '"/><stop offset="1" stop-color="' +
        b +
        '"/></linearGradient>',
    );
  emit('<defs>');
  grad('innerLeft', '#175550', '#508f83', '0', '1');
  grad('innerRight', '#35796f', '#206157', '0', '1');
  grad('coolLight', '#9bdcce', '#66b8a9', '0.6', '1');
  grad('coolDark', '#459d8c', '#247469', '1', '0.6');
  grad('rimTop', '#d5f5e9', '#7bcabb', '0.35', '1');
  grad('steel', '#dce8f1', '#98b2c7');
  grad('darkSteel', '#8ca9be', '#5a788e');
  grad('tunnel', '#794418', '#c48645', '0', '1');
  emit('</defs>');
  function hole(p, x, y, r, extra = '') {
    const edge = poly(circle(x, y, r, p));
    shape(edge, '#123c3d', '#114740', 1.4, extra);
    shape(poly(circle(x, y - 0.17, r * 0.69, p)), '#306860', 'none');
    line(
      run(
        range(16, (t) =>
          p(
            x + r * Math.cos((1 + t) * Math.PI),
            y + r * Math.sin((1 + t) * Math.PI),
          ),
        ),
      ),
      '#b7e5d7',
      1.2,
    );
  }
  function squareBody(proj) {
    const a = square(48.4),
      f = square(66),
      b = square(40.4);
    side(proj, [a[2], a[3]], 0, 72, 'url(#coolLight)');
    side(proj, [a[3], a[0]], 0, 72, 'url(#coolDark)');
    for (const i of [0, 2]) {
      const pts = [a[i], a[3]];
      side(proj, pts, 69.8, 72, '#125347', 'none');
      line(run(flat(proj, pts, 1)), '#9bd1c3', 1);
    }
    line(run([proj(...a[3], 1), proj(...a[3], 69.8)]), '#b8ebdd', 1.6);
    for (const z of trial.levels) {
      hole(
        (x, h) => proj(x, 59.2, h),
        47,
        z,
        3.1,
        'data-level="' + z + '" data-face="depth"',
      );
      hole(
        (y, h) => proj(22.8, y, h),
        35,
        z,
        3.1,
        'data-level="' + z + '" data-face="x"',
      );
    }
    side(proj, [f[2], f[3]], 72, 76, '#59ae9f');
    side(proj, [f[3], f[0]], 72, 76, '#2d776d');
    // The sleeve is open all the way through. Its two far inside walls
    // occlude the base at this camera altitude.
    const inner = poly(flat(proj, b, 76));
    emit(
      '<defs><clipPath id="sleeve-inside"><path d="' +
        inner +
        '"/></clipPath></defs><g clip-path="url(#sleeve-inside)">',
    );
    side(proj, [b[1], b[2]], 0, 76, 'url(#innerLeft)');
    side(proj, [b[0], b[1]], 0, 76, 'url(#innerRight)');
    // Visible portion of the inside seam.
    line(run([proj(...b[1], 76), proj(...b[1], 0)]), '#153e3a', 1.65);
    end();
    shape(
      poly(flat(proj, f, 76)) + inner,
      'url(#rimTop)',
      dark,
      1.95,
      'fill-rule="evenodd" id="top-ring"',
    );
    line(run(flat(proj, [f[2], f[3], f[0]], 76)), front, 3.1);
    for (const q of trial.stations) hole((x, y) => proj(x, y, 76), ...q, 1.6);
  }
  function legEnd(p, x, y) {
    paint(p, leg(x, y), '#f6fbfd', metal, 1.6, id('leg-section'));
    shape(poly(circle(x, y, 3.6, p)), '#688496', metal, 1.25);
  }
  function plan(p, detail) {
    const edge = rim(c.upper).edge;
    const crop = edge.slice(0, 51),
      top = crop.at(-1)[1];
    paint(p, [[0, 0], ...crop, [10, top], [0, 72]], '#fff2d7', '#ba7c35', 1.25);
    line(run(crop.map(([x, y]) => p(x, y))), front, 3);
    line(run(crop.map(([x, y]) => p(x + 2, y))), violet, 2.4, dash);
    paint(
      p,
      rect(0, -12, 82, 0),
      'url(#blue)',
      slate,
      1.65,
      id('cheek-section'),
    );
    paint(
      p,
      rect(17.871927, 70.25, 29.871927, top),
      '#d4e8e3',
      teal,
      1.5,
      id('web-section'),
    );
    paint(p, square(66), '#d3f1e9', teal, 1.8, id('square-flange'));
    for (const [i, q] of trial.stations.entries())
      shape(
        poly(circle(...q, 1.6, p)),
        paper,
        teal,
        1.55,
        id('plate-hole-' + i),
      );
    shape(
      poly(flat(p, square(48.4), 0)) + poly(flat(p, square(40.4), 0)),
      '#439987',
      dark,
      1.55,
      'fill-rule="evenodd" id="square-section"',
    );
    legEnd(p, 47, 35);
    if (detail) {
      line(
        run([p(47, -4), p(47, 71)]),
        ink,
        1.55,
        'stroke-dasharray="14 5 3 5"',
      );
      text(...p(47, 74), 'X', 19, 700, ink, 'middle');
      text(...p(47, -10), 'X', 19, 700, ink, 'middle');
    }
  }
  return {
    squareBody,
    run,
    flat,
    side,
    surface,
    paint,
    hole,
    plan,
    legEnd,
    dash,
    dark,
    metal,
    wood,
  };
}
module.exports = {
  c,
  source,
  trial,
  square,
  rect,
  leg,
  range,
  ccw,
  rim,
  helpers,
  id,
  circle,
};
