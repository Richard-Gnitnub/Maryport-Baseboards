// Two upper plan views. Project the drawing overlay and the native view with
// exactly the same camera as each other and the same handedness as Curves.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const raw = fs.readFileSync(path.join(__dirname, 'profiles.json'));
const sha = createHash('sha256').update(raw).digest('hex');
const data = JSON.parse(raw);
const { old_axis: ox, trial_axis: nx, old_tip: oy, A, B } = data;
const ny = A.tip_y;
const spec = {
  title: 'Maryport · C3B Web 02 · Lateral move',
  source: data.cad.slice(0, 8),
  cad_sha256: data.cad,
  commit: 'e25b1e6ced734951a0a252bf26ff586f3662d58d',
  status: 'Design review',
  parts: { A: '02A-01', W: '02A-02' },
  excluded: ['E'],
  details: ['current', 'trial'],
  profiles_sha256: sha,
  direction: 'Right (+X), web remains parallel to its original axis',
  trial_shift_mm: nx - ox,
  tip_xy_mm: [
    [ox, oy],
    [nx, ny],
  ],
  extension_mm: +(ny - oy).toFixed(6),
  stations_from_new_tip_mm: { A: A.stations, B: B.stations },
  decision: 'OPEN',
  manufacturing: 'BLOCKED',
};
const {
  group,
  end,
  line,
  path: shape,
  dots,
  text,
  rect,
  tag,
  ink,
  sub,
  brown,
  front,
  teal,
  slate,
  light,
  paper,
  poly,
  pt,
  leader,
  label,
  finish,
} = require('../drawing-standard/sheet.cjs')(spec, {
  project: 'MARYPORT    /    CURVED PERIMETERS',
  heading: 'C3B · Web 02',
  subheadX: 443,
  description:
    'The left plan shows the existing single finger. The right plan moves the whole web 35 mm right, extends it to the unchanged curve and adds a broad shoulder with two fingers and a centred screw. The offset is illustrative.',
  scope: 'Design review   /   Upper former at Z 1444 mm',
  caption: 'Matched plans   ·   10 mm grid',
});
const pine = '#135c52',
  red = '#c13e27',
  dash = 'stroke-dasharray="10 8"';
const id = (k) => 'id="' + k + '"';
const trace = (ps) => 'M' + ps.map(pt).join('L');
const bounds = ([x, y], off = 0) => [
  off + 60 + (x - 2160) * 4.2,
  278 + (710 - y) * 4.2,
];
group('guides', 'Shared 10 mm grid, right is positive X and up is positive Y');
line('M1000 185V1153', light, 2);
for (const off of [0, 980]) {
  rect(off + 60, 278, 900, 819, '#f8faf8');
  for (let x = off + 60; x < off + 960; x += 42)
    line('M' + x + ' 278v819', '#e8eeeb', 1);
  for (let y = 278; y <= 1097; y += 42)
    line('M' + (off + 60) + ' ' + y + 'h900', '#e8eeeb', 1);
  line('M' + (off + 60) + ' 278h900M' + (off + 60) + ' 1097h900', light, 1.5);
}
end();
function panel(trial) {
  const off = trial ? 980 : 0,
    key = trial ? 'trial' : 'current';
  const x = trial ? nx : ox,
    y = trial ? ny : oy;
  const P = (p) => bounds(p, off),
    local = (p) => P([x + p[0], y - p[1]]);
  const draw = (points) => poly(points.map(P));
  const box = (x, y, w, low) =>
    draw([
      [x - w, y],
      [x + w, y],
      [x + w, low],
      [x - w, low],
    ]);
  const oldCentre = P([ox, oy])[0],
    centre = P([x, y])[0];
  const heading = trial ? 'Move the whole web right' : 'Existing joint';
  group(key, heading);
  tag(
    off + 60,
    195,
    trial ? '02    /    TRIAL POSITION' : '01    /    CURRENT POSITION',
    trial ? teal : slate,
  );
  text(off + 59, 246, heading, 39, 700, ink);
  text(
    off + 960,
    242,
    'X = ' + x + ' mm',
    27,
    700,
    trial ? teal : slate,
    'end',
  );
  if (trial) {
    shape(
      box(ox, oy, 6, 515),
      '#e4e9ef',
      slate,
      2.2,
      id('old-web') + ' ' + dash,
    );
    line(trace([P([ox, oy]), P([ox, 515])]), slate, 1.4, dash);
  }
  shape(draw(data.cheek), 'url(#blue)', slate, 1.7, id('cheek-' + key));
  group(trial ? 'trial-web' : 'W', 'Web 02 · 02A-02');
  shape(box(x, y, 6, 515), '#d6ebe4', pine, 1.9, id('body-' + key));
  shape(
    box(x, y - (trial ? 62.15 : 41.12396), 6, 515),
    'url(#jade)',
    pine,
    2.3,
    id('stock-' + key),
  );
  end();
  group(trial ? 'trial-former' : 'A', 'Upper former · 02A-01');
  shape(
    draw(trial ? data.shoulder : data.original),
    'url(#honey)',
    brown,
    2.2,
    id('former-' + key),
  );
  line(trace(data.glue.map(P)), front, 5.2, id('glue-' + key));
  if (trial) {
    const native = data.original.filter(
      ([u, v]) =>
        u > 2260 &&
        u < 2305 &&
        v > 611 &&
        v < 681 &&
        u > 2270 + (v - 620) * 0.5 - 4,
    );
    line(
      trace(native.map(P)),
      brown,
      1.8,
      id('old-edge') + ' stroke-dasharray="6 7"',
    );
  }
  for (const d of trial ? [A.stations[0], A.stations[2]] : [12]) {
    shape(
      draw(data.socket.map(([a, b]) => [x + a - ox, y - d + b - (oy - 12)])),
      paper,
      brown,
      1.6,
      id(key + '-socket-' + d),
    );
    shape(
      box(x, y - d + 6, 6, y - d - 6),
      'url(#jade)',
      pine,
      2,
      id(key + '-finger-' + d),
    );
  }
  if (trial) {
    const m = local([0, A.stations[1]]);
    dots(...m, 13.02, 'url(#honeyCut)', brown, 2);
    dots(...m, 7.35, paper, ink, 2);
    line(
      'M' +
        (m[0] - 19) +
        ' ' +
        m[1] +
        'h38M' +
        m[0] +
        ' ' +
        (m[1] - 19) +
        'v38',
      ink,
      1.4,
    );
  }
  end();
  if (!trial) {
    label(
      'A',
      136,
      448,
      'Upper former',
      '02A-01',
      [[298, 448]],
      P([2274, 652]),
      brown,
    );
    label(
      'W',
      765,
      879,
      'Web 02',
      '02A-02',
      [[640, 879]],
      P([2250, 551]),
      pine,
      true,
    );
    leader([[678, 665], [612, 665], P([2252, oy - 12])], pine);
    text(694, 673, 'Single finger', 25, 700, pine);
  } else {
    const [gap, xm, ym] = A.gap_and_witness[1];
    const g = P([xm, ym]),
      corner = local([-6, 0]);
    line(trace([g, corner]), paper, 8);
    line(trace([g, corner]), ink, 3.5, id('minimum'));
    leader([[off + 330, 375], [off + 423, 375], g], ink);
    text(off + 109, 367, gap.toFixed(2) + ' mm gap', 27, 700, ink);
    text(off + 109, 400, 'Same glue edge', 22, 400, sub);
    for (const [d, title] of [
      [10, 'First finger'],
      [28, 'Centred screw'],
      [46, 'Second finger'],
    ]) {
      const target = local([d === 28 ? 3 : 2, d]),
        row = Math.round(target[1]);
      leader(
        [[off + 732, row - 14], [off + 694, row - 14], target],
        d === 28 ? brown : pine,
      );
      text(off + 746, row - 6, title, 23, 700, d === 28 ? brown : pine);
    }
    const shoulder = P([2296, 629]);
    leader([[off + 735, 699], [off + 693, 699], shoulder], brown);
    text(off + 746, 707, 'Wider shoulder', 23, 700, brown);
    line('M' + oldCentre + ' 898H' + centre, paper, 12);
    line('M' + oldCentre + ' 898H' + centre, red, 6, id('shift'));
    shape(
      poly([
        [centre, 898],
        [centre - 24, 884],
        [centre - 24, 912],
      ]),
      red,
      red,
      1.6,
      id('right-arrow'),
    );
    dots(oldCentre, 898, 5, red);
    text((oldCentre + centre) / 2, 865, '35 mm', 25, 700, red, 'middle');
    leader(
      [
        [off + 184, 1012],
        [off + 393, 1012],
        [oldCentre, 988],
      ],
      slate,
    );
    text(off + 170, 1020, 'Old web', 23, 700, slate, 'end');
    leader(
      [
        [off + 716, 1012],
        [off + 673, 1012],
        [centre, 988],
      ],
      pine,
    );
    text(off + 730, 1020, 'New position', 23, 700, pine);
  }
  end();
}
panel(false);
panel(true);
group('edge-key', 'Original glue edge and previous inside edge');
line('M60 1141h50', front, 5);
text(124, 1149, 'Curved glue edge', 24, 700, brown);
line('M1040 1141h50', brown, 2, 'stroke-dasharray="6 7"');
text(1104, 1149, 'Previous inside edge', 24, 700, brown);
end();
const svg = finish({
  first: [
    'Trial move',
    '35 mm right and ' +
      (ny - oy).toFixed(2) +
      ' mm longer. The web tip stays 2.00 mm inside both curved edges.',
    252,
  ],
  second: [
    'Joint',
    'Web 07 pattern on both faces. The rear joint and both crossing slots move with the web.',
    252,
  ],
  stamp: 'CAD   a028fa95   /   C3B',
}).replace('>Exploded view</text>', '>Lateral move</text>');
const out = process.argv[2];
fs.mkdirSync(out);
for (const [ext, content] of [
  ['svg', svg],
  ['json', JSON.stringify(spec, null, 2) + '\n'],
])
  fs.writeFileSync(path.join(out, 'C3B-02-lateral.' + ext), content, {
    flag: 'wx',
  });
