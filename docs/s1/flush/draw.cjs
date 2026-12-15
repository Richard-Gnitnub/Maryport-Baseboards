const fs = require('fs'),
  surface = JSON.parse(fs.readFileSync(process.argv[2]));

const register = require('./S1-exploded.json');
if (surface.sha256 !== register.cad_sha256) throw Error('Wrong native source');
const {
  emit,
  r,
  pt,
  poly,
  path,
  line,
  rect,
  text,
  dots,
  group,
  end,
  ink,
  sub,
  gold,
  brown,
  teal,
  sea,
  slate,
  mist,
  violet,
  front,
  paper,
  light,
  tag,
  leader,
  label,
  detail,
  finish,
} = require('../../drawing-standard/sheet.cjs')(register, {
  description:
    'Part E is removed. Upper and lower formers A and B meet the front ends of mating cheeks K and J without a step. Both cheek tips are continuous. The ends of webs C and D finish just inside the outside curve. Their fingers still finish flush with the upper and lower faces. The fascia will be glued directly to the former edges and adjoining front walls.',
  project: 'MARYPORT    /    S1     •     DESIGN REVIEW',
  heading: 'Curved perimeter',
  scope: 'S1 only   /   E removed',
  caption: 'Trial geometry',
});
const P = (x, y, z) => [
  180 + 1.025 * y + 0.55 * x,
  673 + 0.324 * x - 0.174 * y - 1.07 * z,
];
const join = (p, q) => [p[0] + q[0], p[1] + q[1]];
const closed = (p) =>
  p.length > 2 &&
  Math.hypot(p[0][0] - p.at(-1)[0], p[0][1] - p.at(-1)[1]) < 0.06
    ? p.slice(0, -1)
    : p;
const mapd = (p, d) => p.map((v) => join(v, d));
const face = (n) => surface['Frame_S1' + n];
const paint = (kind) =>
  ({
    frame: ['url(#honey)', 'url(#honeyCut)', '#835826', '#ebc78e'],
    web: ['url(#jade)', 'url(#jadeCut)', '#215f58', '#bce6d9'],
    cheek: ['url(#blue)', 'url(#blueCut)', '#435f79', '#e5f0f9'],
  })[kind];
function wall(points, d, kind, inside = false) {
  const p = closed(points),
    [top, side, edge, hi] = paint(kind);
  let area = p.reduce((a, [x, y], i) => {
    let [u, v] = p[(i + 1) % p.length];
    return a + x * v - y * u;
  }, 0);
  let groups = [],
    segment = [];
  for (let i = 0; i < p.length; i++) {
    let a = p[i],
      b = p[(i + 1) % p.length],
      cross = (b[0] - a[0]) * d[1] - (b[1] - a[1]) * d[0];
    if ((inside ? 1 : -1) * cross * area > 1e-4) {
      if (!segment.length) segment.push(a);
      segment.push(b);
    } else if (segment.length) {
      groups.push(segment);
      segment = [];
    }
  }
  if (segment.length) groups.push(segment);
  for (const arr of groups) {
    const q = mapd(arr, d).reverse();
    path(poly(arr.concat(q)), side, edge, 1.4);
    if (kind === 'frame')
      for (const t of [0.34, 0.7])
        line(
          'M' +
            mapd(
              arr,
              d.map((v) => t * v),
            )
              .map(pt)
              .join('L'),
          hi,
          0.85,
          'opacity=".82"',
        );
  }
}
const former = (key, z) => {
  group(
    key,
    key === 'A' ? 'A · Upper former 06B-02' : 'B · Lower former 06B-01',
  );
  const f = face(key === 'A' ? 'UpperFormer' : 'LowerFormer'),
    d = [0, 12.84];
  const a = f.outer.findIndex(([x, y]) => x > 480 && y === 12),
    b = f.outer.findIndex(([x, y]) => x > 480 && y === 658);
  if (a < 0 || b < a) throw Error('Former registration');
  const project = ([x, y]) => P(x, y, z);
  const arc = f.outer.slice(a, b + 1).map(project);
  const box = f.outer.map(project);
  const span = (h) =>
    Math.max(...h.map((p) => p[0])) - Math.min(...h.map((p) => p[0]));
  const openings = f.holes.filter((h) => span(h) > 100);
  const slots = f.holes.filter((h) => span(h) > 12 && span(h) < 14);
  const bores = f.holes.filter((h) => span(h) < 7);
  if (
    openings.length !== 1 ||
    slots.length !== 4 ||
    bores.length !== 12 ||
    f.holes.length !== 17
  )
    throw Error('Unregistered cut');
  const opening = openings[0].map(project);
  wall(box, d, 'frame');
  wall(opening, d, 'frame', true);
  path(
    poly(box) + poly(opening),
    'url(#honey)',
    '#895b29',
    1.65,
    'fill-rule="evenodd"',
  );
  path(
    slots.map((h) => poly(h.map(project))).join(''),
    '#684723',
    '#885627',
    1.2,
  );
  path(
    bores.map((h) => poly(h.map(project))).join(''),
    '#795330',
    '#795330',
    1,
  );
  const rim = poly(arc.concat(mapd(arc, d).reverse()));
  path(rim, front, '#8f471c', 1.6);
  for (const t of [0.33, 0.68])
    line(
      'M' +
        mapd(
          arc,
          d.map((v) => t * v),
        )
          .map(pt)
          .join('L'),
      '#ffe1ab',
      0.95,
      'opacity=".73"',
    );
  end();
};
function board(k, nweb) {
  const cheek = 'KJ'.includes(k),
    kind = cheek ? 'cheek' : 'web';
  group(
    k,
    {
      C: 'C · Y web 09B-03',
      D: 'D · Y web 01C-02',
      J: 'J · Mating cheek 06D-11',
      K: 'K · Mating cheek 07D-01',
    }[k],
  );
  const f = face(nweb),
    p = f.outer.map((v) => P(...v)),
    d = [12.3, -2.088];
  const [fg, bg, stroke, top] = paint(kind);
  wall(p, d, kind);
  const holes = f.holes.map((h) => h.map((v) => P(...v)));
  for (const h of holes) {
    let large =
      Math.max(...h.map((p) => p[1])) - Math.min(...h.map((p) => p[1])) > 9;
    if (large) {
      path(poly(h), paper);
      wall(h, d, kind, true);
    } else path(poly(h), stroke);
  }
  path(
    poly(p) + holes.map(poly).join(''),
    fg,
    stroke,
    1.55,
    'fill-rule="evenodd"',
  );
  // Show the exposed upper veneer and finger tips.
  for (let i = 1; i < f.outer.length; i++) {
    let a = f.outer[i - 1],
      b = f.outer[i];
    if (a[2] === b[2] && a[2] >= 85 && Math.abs(a[0] - b[0]) > 5) {
      let l = P(...a),
        r = P(...b);
      path(poly([l, r, join(r, d), join(l, d)]), top, stroke, 1.3);
    }
  }
  end();
}
former('B', -204);
group('guides', 'Registration lines between the parts');
for (const [x, y, depth] of [
  [502.4135, 12, 0],
  [502.4135, 658, 0],
  [431.5966, 223.333, 0],
  [471.5966, 223.333, 0],
  [431.5965, 446.667, 0],
  [471.5965, 446.667, 0],
]) {
  for (const [a, b] of [
    [304, 100],
    [0, -204],
  ]) {
    const col = x > 500 ? slate : '#438d82';
    const guide = 'M' + pt(P(x, y, a)) + 'L' + pt(P(x, y, b));
    line(
      y === 658 && a === 304
        ? 'M' + pt(P(x, y, a)) + 'V473 M' + pt(P(x, y, b)) + 'V555'
        : guide,
      col,
      1.8,
      'stroke-dasharray="6 7" opacity=".7"',
    );
  }
}
end();
board('J', 'JoinC1_S1');
board('D', 'Web03');
board('C', 'Web02');
board('K', 'JoinS1_C2');
former('A', 316);
label(
  'A',
  87,
  237,
  'Upper former',
  '06B-02',
  [[264, 237]],
  P(25, 156, 316),
  brown,
);
label(
  'K',
  87,
  470,
  'Mating cheek',
  '07D-01 · C2',
  [[259, 470]],
  P(149, 0, 64),
  slate,
);
label(
  'B',
  87,
  977,
  'Lower former',
  '06B-01',
  [[242, 977]],
  P(219, 31, -204),
  brown,
);
label(
  'C',
  490,
  352,
  'Y web',
  '09B-03',
  [[600, 352]],
  P(361, 217.333, 72),
  teal,
);
label(
  'D',
  724,
  313,
  'Y web',
  '01C-02',
  [[829, 313]],
  P(361, 440.667, 72),
  teal,
);
label(
  'J',
  1074,
  457,
  'Mating cheek',
  '06D-11 · C1',
  [[1000, 457]],
  P(250, 658, 78),
  slate,
  true,
);
group('edge-key', 'The orange faces are the fascia glue surfaces');
rect(59, 1137, 33, 14, front, 2);
text(108, 1152, 'Fascia glue edge', 23, 700);
line('M388 1145h68', teal, 2, 'stroke-dasharray="7 6"');
text(470, 1152, 'Assembly alignment', 23, 700);
text(1191, 1152, 'Other framing omitted for clarity', 20, 400, sub, 'end');
end();
detail(
  'flush',
  'Cheek joint in plan',
  'PLAN AT THE CHEEK',
  'Flush at both ends',
  'A and B meet the front tips of J and K.',
  'The curve continues without a step.',
);
path('M1334 363H1422V525L1334 531Z', 'url(#blue)', '#435f79', 2);
path(
  'M1422 400H1584V367H1674V400H1886V469C1688 470 1546 513 1422 525Z',
  'url(#honey)',
  '#865728',
  2,
);
path(
  'M1334 531L1422 525C1546 513 1688 470 1886 469V479C1688 480 1546 523 1423 535L1334 541Z',
  '#e7e2f8',
  'none',
);
line('M1422 525C1546 513 1688 470 1886 469', front, 7);
line('M1334 531L1422 525', slate, 7);
line(
  'M1305 543L1423 535C1546 523 1688 480 1912 479',
  violet,
  3,
  'stroke-dasharray="11 8"',
);
text(1378, 447, 'K', 26, 700, ink, 'middle');
text(1551, 455, 'A', 27, 700, ink, 'middle');
dots(1422, 525, 11, '#fff', teal, 4);
dots(1422, 525, 4, teal);
line('M1378 589H1392L1422 559V537', teal, 2.25);
text(1293, 598, 'Flush', 23, 700, teal);
text(1887, 551, 'Fascia line', 23, 700, violet, 'end');
leader(
  [
    [1756, 542],
    [1702, 542],
    [1702, 489],
  ],
  violet,
);
end();
detail(
  'inset',
  'Section through the web end',
  'SECTION THROUGH THE WEB',
  'Web ends sit just inside',
  'C and D stop short of the outer curve.',
  'The fingers still sit flush top and bottom.',
);
const webD =
  'M1320 918H1407V859H1466V918H1596V859H1655V918H1679V1042H1655V1101H1596V1042H1466V1101H1407V1042H1320Z';
for (const [y, key] of [
  [859, 'A'],
  [1042, 'B'],
]) {
  path(
    'M1320 ' + y + 'h85v59h-85Z m148 0h126v59h-126Z m189 0h50v59h-50Z',
    'url(#honey)',
    '#865728',
    1.8,
  );
  rect(1700, y, 7, 59, front);
  text(1360, y + 38, key, 25, 700, ink, 'middle');
}
path(webD, 'url(#jade)', '#215f58', 2);
path(webD, 'url(#hatch)');
path(
  'M1516 859L1523 866V918H1527V959L1531 962L1535 959V918H1539V866L1546 859Z',
  paper,
  ink,
  1.4,
);
path(
  'M1516 1101L1523 1094V1042H1527V1001L1531 998L1535 1001V1042H1539V1094L1546 1101Z',
  paper,
  ink,
  1.4,
);
line('M1531 848V1112', sub, 1.3, 'stroke-dasharray="9 5 2 5"');
text(1404, 989, 'C', 28, 700, ink, 'middle');
line('M1707 843V1122', violet, 3, 'stroke-dasharray="10 8"');
line('M1679 986H1707', teal, 2);
path('M1679 986l9 -6v12Z M1707 986l-9 -6v12Z', teal);
leader(
  [
    [1741, 933],
    [1693, 960],
    [1693, 977],
  ],
  teal,
);
text(1754, 926, '2.00 mm', 23, 700, teal);
text(1754, 955, 'trial gap', 23, 700, teal);
text(1755, 1060, 'Outside', 22, 700, violet);
text(1755, 1088, 'edge', 22, 700, violet);
line('M1709 1074H1740', violet, 2);
text(
  1274,
  1151,
  'Trial minimum 2.00 mm. Gap enlarged for clarity.',
  21,
  400,
  sub,
);
end();
const svg = finish({
  first: [
    'Fascia',
    'Glue directly to both curved formers and the adjoining straight front walls.',
    171,
  ],
  second: [
    'Cheeks J and K',
    'Both front notches and their pilot holes are removed. The rear joints stay unchanged.',
    255,
  ],
  stamp: 'S1   /   CAD ' + register.source + '   /   DESIGN REVIEW',
});
fs.writeFileSync(process.argv[3], svg, { flag: 'wx' });
