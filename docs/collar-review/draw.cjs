// Editable orthographic projection. Local coordinates measured from the collar
// corner on the cheek. Thickness and stations are in millimetres.
'use strict';
const fs = require('node:fs'),
  path = require('node:path'),
  crypto = require('node:crypto');
const raw = fs.readFileSync(path.join(__dirname, 'sections.json'));
const digest = crypto.createHash('sha256').update(raw).digest('hex');
if (
  digest !== 'a111c620c5ec3ec9719cf4a752bb35414deb35a8b77069fc865509bf790d111f'
)
  throw Error('Changed collar survey');
const data = JSON.parse(raw),
  c = data.C1A;
const plate = {
  size: [70, 68, 4],
  holes: [
    [9, 59],
    [61, 59],
  ],
  clearance: 3.2,
  pilot: [2, 9],
  leg_relief: 0.5,
  web_gap: 2.25,
};
const spec = {
  title: 'Maryport · C1A leg collar · Integral flange',
  source: data.cad.slice(0, 8),
  cad_sha256: data.cad,
  commit: data.commit,
  survey_sha256: digest,
  status: 'Design review',
  parts: { A: '04A-01', B: '03A-01', L: 'C1-02', P: 'C1-02' },
  details: ['plan', 'section'],
  excluded: ['E'],
  native: {
    A: 'Module_C1AUpperFormer',
    B: 'Module_C1ALowerFormer',
    L: 'Module_C1ALeg02',
    P: 'Module_C1ACollar02',
  },
  mirror: { leg: 'C2-04', A: '06A-01', B: '05A-01', cheek: '06D-10' },
  retained_cheek: '06D-09',
  remove: ['09D-02', 'C1-02 packing', '02D-02', 'C2-04 packing'],
  proposal_mm: plate,
  retained_mm: {
    leg: [40, 40],
    collar_height: 72,
    leg_bores: [6.2, 6.2],
    bolt_stations: [20, 50],
    cheek_stations: [14, 32, 50],
  },
  projection:
    'View from -X, +Y, +Z. Exploded along Z and X. Local sections only.',
  scope:
    'Review only. Retain the tip of the leg against A. Retire outboard wings and their fixing paths. Restore both former edges. Hardware and neighbouring framing omitted.',
  manufacturing: 'BLOCKED',
};
const {
  emit,
  pt,
  poly,
  path: shape,
  line,
  rect,
  dots,
  text,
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
  leader,
  label,
  detail,
  finish,
} = require('../drawing-standard/sheet.cjs')(spec, {
  description:
    'The leg still bears directly under the upper former. An integral L-shaped top flange replaces the curved support and its packer. Plan and section show the trial screw path and the open leg seat.',
  project: 'MARYPORT / CURVED PERIMETERS   ·   ITEM 4',
  heading: 'Flanged leg collar',
  subheadX: 560,
  scope: 'C1A  ·  C1-02     /     Mirror at C2A  ·  C2-04',
  caption: 'Design review   ·   Proposed dimensions in mm',
});
const honey = 'url(#honey)',
  cut = 'url(#honeyCut)',
  jade = 'url(#jade)',
  jadeCut = 'url(#jadeCut)',
  blue = 'url(#blue)',
  blueCut = 'url(#blueCut)';
const dash = 'stroke-dasharray="6 6"',
  axis = 'stroke-dasharray="14 5 3 5"';
const run = (arr) => 'M' + arr.map(pt).join('L');
const range = (n, f) => Array.from({ length: n + 1 }, (_, i) => f(i / n));
const circle = (centre, r, project) =>
  poly(
    range(32, (t) =>
      project(
        centre[0] + r * Math.cos(t * 2 * Math.PI),
        centre[1] + r * Math.sin(t * 2 * Math.PI),
      ),
    ),
  );
const scale = 4.3,
  sy = 0.296,
  cy = Math.sqrt(1 - sy * sy),
  az = 0.56,
  ca = Math.cos(az),
  sa = Math.sin(az);
const view = (x, y, z) => [
  801 - scale * (ca * x + sa * y),
  744 + scale * (sy * (-sa * x + ca * y) - cy * z),
];
const move = -98,
  collar = (x, y, z) => view(x + move, y, z);
const flat = (proj, outline, z) => outline.map(([x, y]) => proj(x, y, z));
const face = (arr, f, s = ink, w = 1.65) => shape(poly(arr), f, s, w);
const wall = (proj, arr, bottom, top, f, s = ink, w = 1.55) =>
  face(
    [...flat(proj, arr, bottom), ...flat(proj, [...arr].reverse(), top)],
    f,
    s,
    w,
  );
const stock = (layer) => {
  const outline = layer.outline,
    start = outline.findIndex(([x, y]) => x === 82 && y === 0);
  const arcs = layer.arcs;
  const arc = (i, y) => {
    const [x0, y0, r] = arcs[i];
    return x0 + (i === 0 ? -1 : 1) * Math.sqrt(r * r - (y - y0) ** 2);
  };
  const slope = (i, y) => (arcs[i][1] - y) / (arc(i, y) - arcs[i][0]);
  const y1 = outline[start + 1][1];
  // Tangent cubic confined to the old 50 mm support interruption.
  const bridge = (t) =>
    (2 * t ** 3 - 3 * t * t + 1) * arc(1, 31) +
    (t ** 3 - 2 * t * t + t) * 50 * slope(1, 31) +
    (-2 * t ** 3 + 3 * t * t) * arc(2, 81) +
    (t ** 3 - t * t) * 50 * slope(2, 81);
  const rim = [
    ...range(8, (t) => [arc(0, t * y1), t * y1]),
    ...range(8, (t) => {
      const y = y1 + t * (31 - y1);
      return [arc(1, y), y];
    }).slice(1),
    ...range(20, (t) => [bridge(t), 31 + 50 * t]).slice(1),
    ...range(5, (t) => [arc(2, 81 + 9 * t), 81 + 9 * t]).slice(1),
  ];
  return { arr: [...outline.slice(0, start), ...rim, outline.at(-1)], rim };
};
const upper = stock(c.upper),
  lower = stock(c.lower);
const zA = 124,
  zB = -41;
const notch = plate.leg_relief;
const flange = [
  [0, 0],
  [29.9 - notch, 0],
  [29.9 - notch, 40.1 + notch],
  [70, 40.1 + notch],
  [70, 68],
  [0, 68],
];
group(
  'guides',
  'Exploded assembly axes. Vertical separation is exaggerated. The collar slides to the leg along X.',
);
for (const [x, y] of [
  [10, 90],
  [-13.128, 0],
  [89.352, 90],
]) {
  line(run([view(x, y, zA - 12), view(x, y, zB)]), '#8fa6ae', 1.55, dash);
}
for (const z of [20, 50]) {
  line(run([collar(29.9, 20.1, z), view(29.9, 20.1, z)]), teal, 1.8, dash);
}
for (const [x, y] of plate.holes) {
  line(
    run([collar(x, y, 76), view(x, y, 76), view(x, y, zA - 12)]),
    '#519989',
    1.7,
    dash,
  );
}
end();
function former(key, layer, s, z, top) {
  group(
    key,
    (top ? 'Upper' : 'Lower') +
      ' former · ' +
      spec.parts[key] +
      ' · cropped, proposed continuous rim',
  );
  const p = (x, y) => view(x, y, z),
    stone = '#855122';
  // Visible side faces for -X and +Y only. Top face masks the hidden stock.
  const a = s.arr;
  if (!top) {
    // B passes behind the upper length of the leg. Preserve the open notch.
    const legMask = [
      view(69.9, 40.1, z),
      view(29.9, 40.1, z),
      view(29.9, 0.1, z),
      view(29.9, 0.1, 76),
      view(69.9, 40.1, 76),
    ];
    emit(
      '<defs><clipPath id="leg-mask"><path clip-rule="evenodd" d="M0 0H1200V1100H0Z' +
        poly(legMask) +
        '"/></clipPath></defs><g clip-path="url(#leg-mask)">',
    );
  }
  for (let i = 0; i < a.length; i++) {
    const b = a[i],
      d = a[(i + 1) % a.length];
    if ((d[0] - b[0]) * ca + (d[1] - b[1]) * sa >= -1e-6) continue;
    wall(view, [b, d], z - 12, z, cut, stone);
    for (let j of [3, 6, 9]) line(run(flat(view, [b, d], z - j)), '#e5b376', 1);
  }
  const slot = poly(flat(view, layer.slot, z));
  shape(
    poly(flat(view, a, z)) + slot,
    honey,
    stone,
    1.65,
    'fill-rule="evenodd"',
  );
  shape(slot, '#86521f', stone, 1.5);
  line(run(flat(view, s.rim, z)), front, 4);
  const [cx, yy] = layer.cheek;
  if (top) shape(circle([cx, yy], 3.1, p), '#c78a43', stone, 1);
  shape(circle([cx, yy], 1.75, p), '#70471f', stone, 1);
  if (top)
    for (const q of plate.holes) {
      shape(circle(q, 1, p), 'none', teal, 1.5, 'stroke-dasharray="2 2"');
      const [x, y] = p(...q);
      line('M' + pt([x - 7, y]) + 'h14M' + pt([x, y - 5]) + 'v10', teal, 1.25);
    }
  if (!top) end();
  end();
}
former('A', c.upper, upper, zA, true);
group('L', '4040 slotted leg · C1-02 · cropped length');
const legTop = 76,
  legBottom = -80;
// Render all visible T-slot walls from the measured CCW extrusion,
// back to front. The top face uses the same polygon.
const walls = c.extrusion
  .map((a, i) => {
    const b = c.extrusion[(i + 1) % c.extrusion.length];
    const x = (a[0] + b[0]) / 2,
      y = (a[1] + b[1]) / 2;
    const visible = (b[0] - a[0]) * ca + (b[1] - a[1]) * sa < 0;
    const f =
      x === 29.9
        ? blue
        : y === 40.1
          ? blueCut
          : a[0] === b[0]
            ? '#869cab'
            : '#546c7c';
    return { a, b, visible, f, depth: -sa * x + ca * y };
  })
  .filter((w) => w.visible)
  .sort((a, b) => a.depth - b.depth);
for (const w of walls)
  wall(view, [w.a, w.b], legBottom, legTop, w.f, '#39566a', 1.4);
face(flat(view, c.extrusion, legTop), '#edf3f8', '#314d64', 1.5);
shape(
  circle([49.9, 20.1], 3.6, (x, y) => view(x, y, legTop)),
  '#425971',
  ink,
  1,
);
end();
former('B', c.lower, lower, zB, false);
group(
  'P',
  'Adapted leg collar · C1-02 · integral L flange, cheek wing and original leg holes',
);
const buildBody = (r) => {
  const t = r - 14;
  const bend = range(16, (u) => [
    33.9 - r * Math.cos((Math.PI * u) / 2),
    36.1 + r * Math.sin((Math.PI * u) / 2),
  ]);
  return [
    [0, 0],
    [0, 5 + t],
    [18.9 - t, 5 + t],
    [19.9 - t, 6 + t],
    ...bend,
    [53, 50.1 + t],
  ];
};
const low = buildBody(14),
  hi = buildBody(26);
const behind = (pts, a, b, f) => wall(collar, pts, a, b, f, '#12584e', 1.55);
behind(
  [
    [53, 50.1],
    [70, 50.1],
  ],
  0,
  72,
  '#6db5a7',
);
behind(low.slice(-2), 0, 56, '#79c2b5');
behind(low.slice(0, 2), 0, 56, jadeCut);
behind(low.slice(1, 3), 0, 56, jade);
behind(low.slice(2, 4), 0, 56, '#5ba395');
behind(low.slice(3, 5), 0, 56, '#a3ddcf');
behind(low.slice(4, -1), 0, 56, jade);
const sideHole = (p, centre, r) => {
  shape(
    circle(centre, r, p),
    '#184941',
    '#12534c',
    1.4,
    'data-bore-mm="' + 2 * r + '"',
  );
  shape(circle([centre[0], centre[1] - 0.45], r * 0.72, p), '#2a655e', 'none');
};
for (const z of spec.retained_mm.cheek_stations)
  sideHole((x, h) => collar(x, 5, h), [9, z], 1.6);
for (const z of spec.retained_mm.bolt_stations) {
  sideHole((y, h) => collar(19.9, y, h), [20.1, z], 3.1);
  sideHole((x, h) => collar(x, 50.1, h), [49.9, z], 3.1);
}
for (const [i, j, fill] of [
  [0, 2, jadeCut],
  [1, 3, '#83c6b9'],
  [2, 4, jadeCut],
  [3, 5, '#72b9ac'],
  [4, -1, jadeCut],
  [-2, undefined, '#408f82'],
]) {
  face(
    [
      ...flat(collar, low.slice(i, j), 56),
      ...flat(collar, hi.slice(i, j).reverse(), 68),
    ],
    fill,
    '#155c52',
    1.25,
  );
  behind(hi.slice(i, j), 68, 72, '#72bdaf');
}
behind([flange[0], flange[5]], 72, 76, jadeCut);
behind(flange.slice(4, 6), 72, 76, '#398c7d');
behind(flange.slice(2, 4), 72, 76, '#7acaba');
face(flat(collar, flange, 76), jade, '#12584e', 1.9);
for (const q of plate.holes)
  shape(
    circle(q, plate.clearance / 2, (x, y) => collar(x, y, 76)),
    '#174c46',
    '#0c5549',
    1.35,
  );
line(run(flat(collar, flange.slice(4, 6), 76)), front, 3.2);
end();
label(
  'A',
  84,
  226,
  'Upper former',
  '04A-01 · 12 mm',
  [[237, 226]],
  view(78, 54, zA),
  brown,
);
label(
  'B',
  84,
  945,
  'Lower former',
  '03A-01 · 12 mm',
  [[230, 945]],
  view(78, 59, zB),
  brown,
);
label(
  'L',
  84,
  570,
  'Slotted leg',
  'C1-02 · 40 × 40 mm',
  [[327, 570]],
  view(58, 40.1, 25),
  slate,
);
label(
  'P',
  1055,
  280,
  'Flanged collar',
  'C1-02 · proposal',
  [
    [995, 280],
    [995, 425],
  ],
  collar(35, 57, 76),
  teal,
  true,
);
group('edge-key', 'Line key and scope');
text(874, 940, 'Four Ø6.2 mm leg holes', 23, 700, teal);
text(874, 970, 'Two per face at 30 mm pitch.', 22, 400, sub);
text(874, 1013, 'Keep the three cheek fixings', 23, 700, teal);
text(874, 1043, 'Remove the outer wing.', 22, 400, sub);
line('M60 1122h40', front, 6);
text(113, 1130, 'Glue edge / contact', 22, 700);
line('M365 1122h55', teal, 2, dash);
text(432, 1130, 'Alignment', 22, 700);
text(
  1190,
  1130,
  'Local views. Assembly gaps exaggerated.',
  21,
  400,
  sub,
  'end',
);
text(
  60,
  1163,
  'Cheek, neighbouring framing and hardware omitted from the exploded view. Crosses locate blind pilots beneath A.',
  20,
  400,
  sub,
);
end();
detail(
  'plan',
  'Plan under the upper former',
  'PLAN   /   A LIFTED OFF',
  'Keep the leg seat open',
  'The flange wraps two sides of the 40 mm leg.',
  'The two new holes sit 52 mm apart under A.',
);
const plan = (x, y) => [1315 + 2.55 * x, 574 - 2.55 * y];
const outline = (a, proj, f, s, w = 1.6, more = '') =>
  shape(poly(a.map((q) => proj(...q))), f, s, w, more);
const box = (x, y, u, v) => [
  [x, y],
  [u, y],
  [u, v],
  [x, v],
];
const id = (k) => 'id="' + k + '"';
outline(upper.arr, plan, '#fcf3e4', '#d8b579');
outline(box(-13, 0, 82, -12), plan, blue, slate);
outline(box(17.872, 70.25, 29.872, 90), plan, '#c3e0d9', teal);
outline(c.old_block, plan, 'url(#hatch)', slate, 1.8, dash);
outline(c.old_packer, plan, '#dee0e4', slate, 1.8, dash);
line(run(upper.rim.map((q) => plan(...q))), front, 3.5);
line(run(upper.rim.map(([x, y]) => plan(x + 2.8, y))), violet, 2.3, dash);
outline(flange, plan, jade, teal, 2, id('plate-outline'));
outline(c.extrusion, plan, blue, slate);
dots(...plan(49.9, 20.1), 3.6 * 2.55, paper, slate, 1.5);
for (const [i, q] of plate.holes.entries()) {
  shape(circle(q, 1.6, plan), paper, teal, 1.7, id('flange-hole-' + i));
}
line(run([plan(61, 78), plan(61, -12)]), ink, 1.45, axis);
text(1470.5, 367, 'X', 19, 700, ink, 'middle');
text(1470.5, 625, 'X', 19, 700, ink, 'middle');
text(1422, 368, 'Web 02', 18, 700, teal, 'middle');

leader([[1622, 369], [1565, 369], plan(55, 64)], teal);
text(1635, 376, '70 × 68 mm flange', 23, 700, teal);
leader([[1622, 435], [1581, 435], plan(81, 59)], slate);
leader([[1622, 462], [1560, 462], plan(72.3, 60)], slate);
text(1635, 441, 'Remove support', 22, 700, slate);
text(1635, 468, 'and tapered packer', 22, 400, sub);
leader([[1622, 519], [1590, 519], plan(86.9, 23)], violet);
text(1635, 525, 'Future fascia', 22, 700, violet);
leader([[1622, 587], [1580, 587], plan(74, -6)], slate);
text(1635, 593, 'Cheek 06D-09', 22, 700, slate);
end();
detail(
  'section',
  'Section X–X through the outer flange hole',
  'SECTION X–X   /   ASSEMBLED',
  'The flange fills the 4 mm gap',
  'The leg still bears directly on A. Fit the two',
  'screws from below before closing the frame.',
);
const sec = (y, z) => [1322 + 2.67 * y, 1088 - 2.67 * z];
const cutout = (name, pts, f, s) => {
  outline(pts, sec, f, s, 1.7, id(name));
  outline(pts, sec, 'url(#hatch)', 'none');
};
cutout(
  'A-section',
  [
    [0, 76],
    [58, 76],
    [58, 85],
    [60, 85],
    [60, 76],
    [90, 76],
    [90, 88],
    [0, 88],
  ],
  honey,
  brown,
);
cutout('B-section', box(41.2, -12, 90, 0), honey, brown);
cutout('collar-section', box(40.1, 0, 50.1, 72), jade, teal);
cutout('flange-in', box(40.6, 72, 57.4, 76), jade, teal);
cutout('flange-out', box(60.6, 72, 68, 76), jade, teal);
cutout('leg-section', box(0.1, -18, 40.1, 76), blue, slate);
line(run([sec(0.1, 76), sec(40.1, 76)]), front, 4);
line(run([sec(41, 76), sec(57, 76)]), front, 3);
line(run([sec(61, 76), sec(68, 76)]), front, 3);
line(run([sec(59, 88), sec(59, 48)]), slate, 1.4, axis);
const screw = [
  [57.7, 72],
  [57.7, 82],
  [59, 84],
  [60.3, 82],
  [60.3, 72],
  [62.2, 72],
  [62.2, 70.4],
  [61, 69.8],
  [57, 69.8],
  [55.8, 70.4],
  [55.8, 72],
];
outline(screw, sec, '#6e7f8d', ink, 1.3, id('trial-screw'));
for (let i = 76.8; i < 82; i += 1.65)
  line(run([sec(57.3, i), sec(60.7, i + 1)]), ink, 1);
line(run([sec(59, 52), sec(59, 65)]), teal, 2.2);
outline(
  [
    [56.8, 63.6],
    [59, 68],
    [61.2, 63.6],
  ],
  sec,
  teal,
  teal,
);
text(...sec(8, 79), 'A', 20, 700);
text(...sec(75, -9), 'B', 20, 700);
text(...sec(20, 31), 'Leg', 21, 700, slate, 'middle');
leader([[1623, 872], [1583, 872], sec(59, 82)], brown);
text(1635, 879, 'Ø2 × 9 mm pilot', 22, 700, brown);
leader([[1623, 930], [1580, 930], sec(65, 74)], teal);
text(1635, 936, '4 mm integral flange', 22, 700, teal);
leader([[1623, 984], [1530, 984], sec(59, 70)], slate);
text(1635, 990, 'Ø3.2 mm clearance', 22, 700, slate);
text(1635, 1017, 'Trial screw shown', 20, 400, sub);
leader([[1623, 1078], [1550, 1078], sec(45, 16)], teal);
text(1635, 1085, '72 mm collar body', 22, 700, teal);
text(
  1274,
  1162,
  'Leg slots omitted here. Screw type and material to agree.',
  20,
  400,
  sub,
);
end();
const svg = finish({
  first: [
    'Proposal',
    'Replace each curved support and its packer with a flange on the existing leg collar. Restore both glue edges.',
    237,
  ],
  second: [
    'Scope',
    'Trial only for 09D-02 and 02D-02. Keep straight walls. Fit and strength unverified. Manufacturing blocked.',
    237,
  ],
  stamp: 'CAD   ' + spec.source + '   /   ITEM 4',
});
spec.svg_sha256 = '528b1d48f63e91c6d6d44cae10cc283b40455e8ff4689753483d421319b1536f';
spec.png_sha256 = '47d962b2510bea47ef85b1a762e2583625d40d360973ff4e09ca3a85177f2960';
const dir = process.argv[2];
fs.mkdirSync(dir);
for (const [ext, value] of [
  ['svg', svg],
  ['json', JSON.stringify(spec, null, 2) + '\n'],
])
  fs.writeFileSync(path.join(dir, 'C1A-collar.' + ext), value, { flag: 'wx' });
