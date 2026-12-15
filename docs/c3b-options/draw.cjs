// Matched projections for the owner's C3B tip decision. No CAD writes.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
for (const [file, expected] of Object.entries({
  'web07/sections.json':
    '60b9453a47a17e6ce7192bdb7c6e728a3f2e2a1e61308775e24eff17848c0b9a',
  'web07/study.json':
    'a980cdc7cea2103c69ccf608e5d820187fb491e2456397a15c5493a7067f20eb',
  'web07/geometry.cjs':
    '19ec0bea86c5017a4c791ace8b68723675c145c749662878c01050ef32ae9e20',
  'drawing-standard/sheet.cjs':
    '50a240a7a582c5c429b9dbb39174138ee05c53ae06ffec2fdaf89ee971005f9f',
})) {
  if (
    createHash('sha256')
      .update(fs.readFileSync(path.join(__dirname, '..', file)))
      .digest('hex') !== expected
  )
    throw Error('Source changed: ' + file);
}
const { source, study, outline, web } = require('../web07/geometry.cjs');
const probes = require('../web07/sections.json').probes;
const id = 'C3B02',
  stations = study.stations[id],
  upper = outline(id, 'A');
const [centre, oldY] = source[id].frame;
const name = 'C3B-02-options';
const register = {
  title: 'Maryport · C3B Web 02 · Tip comparison',
  status: 'Design review',
  source: study.source,
  cad_sha256: study.native,
  commit: study.commit,
  parts: study.sheets[2].parts,
  excluded: ['E'],
  details: ['keep', 'trim'],
  web_axis_x_mm: centre,
  decision: 'OPEN',
  release: 'BLOCKED',
  stations:
    'First finger, fixing, second finger measured inward from each tip in mm.',
  options: {},
};
const {
  emit,
  r,
  pt,
  poly,
  path: paint,
  line,
  rect,
  text,
  dots,
  group,
  end,
  ink,
  sub,
  brown,
  teal,
  slate,
  front,
  paper,
  light,
  tag,
  leader,
  finish,
} = require('../drawing-standard/sheet.cjs')(register, {
  description:
    'Two proposals for the same paired joint. Keeping the original tip gives 2.000 mm to the curved edge. Trimming 2 mm gives 3.084 mm. Both retain the same fixing and finger centres.',
  project: 'MARYPORT    /    CURVED PERIMETERS',
  heading: 'C3B · Web 02',
  subheadX: 443,
  scope: 'Design review   /   Web end and formers',
  caption: 'Dimensions in mm',
});
const pine = '#135c52',
  warn = '#a6451a',
  dash = 'stroke-dasharray="9 8"',
  axis = 'stroke-dasharray="19 7 3 7"';
const trace = (points) => 'M' + points.map(pt).join('L');
const ident = (name) => 'id="' + name + '"';
const honey = 'url(#honey)',
  jade = 'url(#jade)';
group(
  'guides',
  'Plans and centreline sections share their registration across the page',
);
line('M1000 184V1154', light, 2);
end();

// d increases inboard from the original tip. Transverse t = 2250 - X.
// Each witness point lies on the actual curved face, away from the centreline.
const nearest = [
  [2242.32797745, 620.86827653],
  [2241.39458244, 619.42043077],
];
function panel(index) {
  const key = register.details[index],
    off = index * 980,
    left = off + 60,
    right = off + 960;
  const trim = index ? 2 : 0,
    accent = index ? warn : teal;
  const face = probes.C3B02Upper['setback_at_' + trim];
  const [xm, ym] = nearest[index],
    corner = [trim, 6],
    rim = [oldY - ym, centre - xm];
  if (
    Math.abs(Math.hypot(rim[0] - trim, rim[1] - 6) - face) > 0.000001 ||
    face !== probes.C3B02Lower['setback_at_' + trim]
  )
    throw Error('Rim witness');
  const status =
    face >= 1.95 && face <= 2.05
      ? 'Within current range'
      : 'Outside current range';
  register.options[key] = {
    trim_mm: trim,
    tip_y_mm: oldY - trim,
    nearest_xy_mm: [xm, ym],
    minimum_gap_mm: face,
    A: stations.A.map((d) => d - trim),
    B: stations.B.map((d) => d - trim),
  };
  const title = index ? 'Trim 2 mm inboard' : 'Keep the existing tip';
  group(key, title);
  tag(
    left,
    199,
    index ? '02    /    SHORTER TIP' : '01    /    ORIGINAL TIP',
    accent,
  );
  text(left - 1, 251, title, 40, 700, ink);
  text(right, 209, face.toFixed(3) + ' mm', 39, 700, accent, 'end');
  text(right, 248, status, 23, 600, accent, 'end');
  const x = off + 735,
    y = 500,
    s = 19;
  const plan = ([d, t]) => [x - s * d, y + s * t];
  const tip = x - s * trim,
    first = x - 6 * s;
  const clip = 'crop-' + key;
  emit(
    '<defs><clipPath id="' +
      clip +
      '"><rect x="' +
      left +
      '" y="287" width="900" height="430"/></clipPath></defs>',
  );
  emit('<g clip-path="url(#' + clip + ')">');
  rect(left, 287, 900, 430, '#f4f7f5');
  paint(poly(upper.edge.map(plan)), honey, brown, 2);
  // Transparent view through A. Draw exposed flush finger over its native socket.
  const body = poly(
    [
      [38, -6],
      [trim, -6],
      [trim, 6],
      [38, 6],
    ].map(plan),
  );
  paint(body, '#b7dcd0', pine, 2.6, ident('plan-' + key) + ' ' + dash);
  if (index) {
    paint(
      poly(
        [
          [2, -6],
          [0, -6],
          [0, 6],
          [2, 6],
        ].map(plan),
      ),
      'url(#hatch)',
      slate,
      2.5,
      ident('removed') + ' ' + dash,
    );
  }
  paint(
    poly(upper.holes[0].map(plan)),
    paper,
    brown,
    1.8,
    ident('socket-' + key),
  );
  paint(
    poly(
      [
        [18, -6],
        [6, -6],
        [6, 6],
        [18, 6],
      ].map(plan),
    ),
    jade,
    pine,
    2.5,
    ident('finger-' + key),
  );
  dots(x - 30 * s, y, s * 3.1, 'url(#honeyCut)', brown, 2);
  dots(x - 30 * s, y, s * 1.75, paper, ink, 2.2);
  line('M' + left + ' 500H' + (x + 98), slate, 1.5, axis);
  line(
    'M' + (x - 30 * s) + ' 424v152M' + (x - 12 * s) + ' 365v68m0 44v47m0 46v65',
    slate,
    1.5,
    axis,
  );
  line('M' + tip + ' 386V614', pine, 4, ident('end-' + key));
  line(trace(upper.glue.map(plan)), front, 7, ident('rim-' + key));
  end();
  tag(left + 23, 330, 'PLAN    /    UPPER FORMER', brown);
  text(x - 12 * s, 465, 'First finger', 24, 700, pine, 'middle');
  text(x - 12 * s, 554, '12 × 12 mm', 22, 400, pine, 'middle');
  text(left + 23, 673, 'Web below', 23, 700, pine);
  leader(
    [
      [left + 150, 665],
      [left + 190, 665],
      [left + 238, 577],
    ],
    pine,
  );
  // The axial wood beyond the finger is different from the shortest setback.
  line('M' + first + ' 378V317M' + tip + ' 378V317', ink, 1.5);
  line('M' + first + ' 361H' + tip, ink, 2.2, ident('nose-' + key));
  for (const p of [first, tip]) line('M' + (p - 6) + ' 368l12 -14', ink, 2.3);
  text((first + tip) / 2, 342, 6 - trim + ' mm', 24, 700, ink, 'middle');
  const a = plan(corner),
    b = plan(rim),
    mid = a.map((n, i) => (n + b[i]) / 2);
  line(trace([a, b]), paper, 10);
  line(trace([a, b]), ink, 3.5, ident('gap-' + key));
  for (const p of [a, b]) dots(...p.map(r), 5, ink, paper, 1.7);
  line(trace([mid, [off + 787, 662], [off + 809, 662]]), ink, 1.8);
  text(off + 823, 653, 'Min. gap', 22, 700, ink);
  text(off + 823, 685, face.toFixed(3) + ' mm', 22, 700, accent);
  if (index) {
    leader(
      [
        [off + 864, 431],
        [off + 809, 431],
        [x, 456],
      ],
      slate,
    );
    text(off + 862, 412, 'Old tip', 23, 700, slate, 'middle');
  }
  line('M' + left + ' 717h900', light, 1.5);
  tag(left, 781, 'SECTION    /    WEB CENTRELINE');
  text(
    right,
    781,
    'First finger centre ' + (12 - trim) + ' mm from tip',
    24,
    600,
    ink,
    'end',
  );
  section(index, key, off, trim);
  end();
}

function section(index, key, off, trim) {
  const project = ([d, z]) => [off + 618 - 6 * d, 832 + 2.62 * (100 - z)];
  const named = (mark, name) =>
    group(index ? mark + '-trim' : mark, name + ' · ' + register.parts[mark]);
  named('W', 'Web 02');
  const profile = web(id).map(([d, z]) =>
    project([d === stations.tip ? trim : d, z]),
  );
  paint(poly(profile), jade, pine, 2, ident('web-' + key));
  paint(poly(profile), 'url(#hatch)');
  if (index)
    line(
      trace(
        [
          [trim, 88],
          [0, 88],
          [0, 12],
          [trim, 12],
        ].map(project),
      ),
      slate,
      2,
      dash,
    );
  end();
  for (const layer of ['A', 'B']) {
    const top = layer === 'A';
    named(layer, top ? 'Upper former' : 'Lower former');
    const loc = (d, h) => project([d, top ? 100 - h : h]);
    const [a, m, b] = stations[layer],
      outside = -13.235403;
    const spans = [
      [outside, a - 6.1],
      [a + 6.1, b - 6.1],
      [b + 6.1, top ? 64 : 93],
    ];
    for (const [i, [d, e]] of spans.entries()) {
      const block = poly([loc(d, 0), loc(e, 0), loc(e, 12), loc(d, 12)]);
      paint(block, honey, brown, 1.6, ident(key + '-' + layer + '-' + i));
    }
    line(trace([loc(outside, 0), loc(outside, 12)]), front, 5);
    const seat = [
      [-3.1, 0],
      [-1.75, 1.35],
      [-1.75, 12],
      [-1, 12],
      [-1, 25.4],
      [0, 26],
      [1, 25.4],
      [1, 12],
      [1.75, 12],
      [1.75, 1.35],
      [3.1, 0],
    ];
    paint(
      poly(seat.map(([d, h]) => loc(m + d, h))),
      paper,
      ink,
      1.5,
      ident('pilot-' + layer + '-' + key),
    );
    line(trace([loc(m, -4), loc(m, 31)]), slate, 1.1, axis);
    end();
  }
  for (const [mark, name, color, y, tx, ty] of [
    ['A', 'Upper former', brown, 845, 664, 848],
    ['W', 'Web 02', pine, 960, 562, 964],
    ['B', 'Lower former', brown, 1076, 664, 1078],
  ]) {
    group(
      (index ? 'label-' : 'key-') + mark,
      name + ' · ' + register.parts[mark],
    );
    const x = off + 761;
    leader(
      [
        [x - 28, y],
        [x - 45, y],
        [off + tx, ty],
      ],
      color,
    );
    dots(x, y, 21, color);
    text(x, y + 8, mark, 24, 700, paper, 'middle');
    text(x + 34, y - 1, name, 22, 700, ink);
    text(x + 34, y + 28, register.parts[mark], 21, 400, sub);
    end();
  }
  text(
    off + 60,
    1150,
    index
      ? 'The trim fails the current end position and gap checks.'
      : 'The original end position preserves the 2 mm gap.',
    25,
    600,
    index ? warn : teal,
  );
}
panel(0);
panel(1);
group('edge-key', 'Orange line marks the glue edge on each former');
for (const off of [0, 980]) {
  line('M' + (off + 393) + ' 668h48', front, 6);
  text(off + 454, 676, 'Glue edge', 22, 700, brown);
}
end();
const svg = finish({
  first: [
    'Both options',
    'Wider upper shoulder, paired fingers and a new web blank. The web stays at X = 2250 mm.',
    252,
  ],
  second: [
    'Minimum gap',
    'Current range 1.95–2.05 mm. Measured from the web corner to the curved glue edge on both formers.',
    252,
  ],
  stamp: 'CAD   a028fa95   /   C3B',
}).replace('>Exploded view</text>', '>Tip comparison</text>');
const dir = process.argv[2];
fs.mkdirSync(dir);
for (const [ext, contents] of [
  ['svg', svg],
  ['json', JSON.stringify(register, null, 2) + '\n'],
])
  fs.writeFileSync(path.join(dir, name + '.' + ext), contents, { flag: 'wx' });
