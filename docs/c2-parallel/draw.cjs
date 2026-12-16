// Matched plan projections of the C2 web stock and mating cheek envelopes.
// Positions come from FreeCAD. No path on this sheet is a cutting profile.
'use strict';
const fs = require('node:fs'),
  path = require('node:path'),
  crypto = require('node:crypto');
const raw = fs.readFileSync(
  path.join(__dirname, '../c2-clearance/positions.json'),
);
const digest = crypto.createHash('sha256').update(raw).digest('hex');
if (
  digest !== '1678915a2206fe9ca587eb3a876f2c1856e5cdfea0d9fbbbb2dc16b8a43406d6'
)
  throw Error('Changed native survey');
// Use only native measurements for Web 03. The superseded two-web trial
// remains in the historical input for replay and is never drawn here.
const data = JSON.parse(raw);
const a = data.parts.C2A;
const {
  web,
  id: part,
  cheek,
  cheek_end,
  current,
  glue,
  layers,
  gaps,
} = data.parts.C2B;
const b = {
  web,
  id: part,
  cheek,
  cheek_end,
  current,
  glue,
  proposed: [...current],
  shift: 0,
  trim: 0,
  gaps: [gaps[0], gaps[0]],
  layers: Object.fromEntries(
    Object.entries(layers).map(([layer, old]) => [
      layer,
      { tip: [...current], setbacks: [old.setbacks[0], old.setbacks[0]] },
    ]),
  ),
};

const spec = {
  title: 'Maryport · C2A Web 08 · Parallel clearance',
  source: data.cad.slice(0, 8),
  cad_sha256: data.cad,
  commit: data.commit,
  status: 'Design review',
  parts: { W: a.id, X: b.id },
  excluded: ['E'],
  details: ['current', 'proposed'],
  profiles_sha256: digest,
  survey_revision: '1ad8d1b4634718e2143b48d4c89b98f045186145',
  applies_to: 'Parallel webs only',
  changed: ['C2A08'],
  fixed: ['C2B03'],
  minimum_mm: data.minimum,
  target_mm: data.target,
  webs: [a, b].map(({ glue, ...record }) => record),
  projection:
    'Plan from above. Web and cheek stock envelopes. Positive X right, positive Y up.',
  scope:
    'Position study only. No revised shoulders, joint details, risers or fabrication geometry.',
  decision:
    'Parallel clearance rule agreed. Only C2A Web 08 is proposed for movement.',
  manufacturing: 'BLOCKED',
};
const {
  emit,
  group,
  end,
  rect,
  path: shape,
  line,
  poly,
  pt,
  text,
  dots,
  tag,
  label,
  ink,
  sub,
  slate,
  teal,
  light,
  leader,
  front,
  paper,
  finish,
} = require('../drawing-standard/sheet.cjs')(spec, {
  project: 'MARYPORT    /    CURVED PERIMETERS',
  heading: 'C2A · Web 08',
  subheadX: 448,
  description:
    'Matched plans. Only C2A Web 08 moves up 35.12 mm. Its parallel gap increases from 14.88 mm to 50.00 mm. C2B Web 03 stays in place with the same 18.36 mm corner gap. Both glue edges stay fixed.',
  scope: 'Design review   /   Plan from above',
  caption: 'Matched views   ·   10 mm grid',
});
const pine = '#115c51',
  bad = '#a23e25',
  gold = '#bc7a21',
  motion = '#554798';
const trace = (ps) => 'M' + ps.map(pt).join('L');
const id = (k) => 'id="' + k + '"';
const dashed = 'stroke-dasharray="9 7"';
const [xEnd, seam, upper] = a.cheek_end,
  lower = b.cheek_end[1];
const scale = 3.6,
  origin = 495,
  top = 735,
  bottom = 510;
const mm = (n) => n.toFixed(2) + ' mm';
const halo = 'stroke="' + paper + '" stroke-width="7" paint-order="stroke"';
emit(
  '<defs><pattern id="zone" width="15" height="15" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><path d="M0 0V15" stroke="#c58831" stroke-opacity=".3" stroke-width="2.4"/></pattern></defs>',
);
group('guides', 'Plan grid at 10 mm centres, X to the right and Y upwards');
line('M1000 183V1080', light, 2);
for (const x of [60, 1040]) {
  rect(x, 270, 900, 810, '#f7faf9');
  for (let i = 0; i <= 25; i++)
    line('M' + (x + 36 * i) + ' 270v810', '#e3ebe8', 1);
  for (let j = 0; j <= 22; j++)
    line('M' + x + ' ' + (270 + 36 * j) + 'h900', '#e3ebe8', 1);
}
end();

function arrow(key, start, stop, col, width, heads) {
  const [x, y] = start,
    [x2, y2] = stop,
    len = Math.hypot(x2 - x, y2 - y),
    u = (x2 - x) / len,
    v = (y2 - y) / len;
  const size = heads ? 12 : 19;
  const tip = ([a, b], sign) =>
    shape(
      poly([
        [a, b],
        [
          a - sign * u * size - v * size * 0.43,
          b - sign * v * size + u * size * 0.43,
        ],
        [
          a - sign * u * size + v * size * 0.43,
          b - sign * v * size - u * size * 0.43,
        ],
      ]),
      col,
      col,
      1,
    );
  group(
    key,
    heads
      ? 'Shortest edge-to-edge clearance'
      : 'Parallel shift of the web centreline',
  );
  line(trace([start, stop]), paper, width + 4);
  line(trace([start, stop]), col, width);
  if (heads) tip(start, -1);
  else dots(...start, 5, col, paper, 1.3);
  tip(stop, 1);
  end();
}

function panel(trial) {
  const off = trial ? 980 : 0,
    side = trial ? 'proposed' : 'current',
    index = trial ? 1 : 0;
  const col = trial ? teal : bad;
  const [ax, ay] = a[side],
    [bx, by] = b[side];
  const P = ([x, y]) => [
    off + 60 + (x - origin) * scale,
    270 + (top - y) * scale,
  ];
  const box = (l, lo, r, hi) =>
    poly(
      [
        [l, hi],
        [r, hi],
        [r, lo],
        [l, lo],
      ].map(P),
    );
  const webA = ([x, y]) => box(origin, y - 6, x, y + 6);
  const webB = ([x, y]) => box(x - 6, bottom, x + 6, y);
  const curve = [...a.glue.slice(1).reverse(), ...b.glue].map(P);
  const inside = poly([
    [off + 60, 80],
    ...curve,
    [off + 1100, 1200],
    [off + 60, 1200],
  ]);
  group(
    side,
    trial
      ? 'C2A Web 08 at 50 mm clearance, C2B Web 03 unchanged'
      : 'Present positions in the Web 07 assembly',
  );
  tag(
    off + 60,
    194,
    trial ? '02    /    PROPOSED POSITION' : '01    /    CURRENT POSITION',
    trial ? teal : slate,
  );
  text(
    off + 58,
    245,
    trial ? 'Web 08 at the 50 mm target' : 'Web 08 below the 40 mm minimum',
    39,
    700,
    ink,
  );
  emit(
    '<defs><clipPath id="window-' +
      side +
      '"><rect x="' +
      (off + 60) +
      '" y="270" width="900" height="810"/></clipPath><clipPath id="inside-' +
      side +
      '"><path d="' +
      inside +
      '"/></clipPath></defs>',
  );
  emit('<g clip-path="url(#window-' + side + ')">');
  // Show the fixed material edge as one curve, without implying new lands.
  shape(
    poly([...curve, [off + 1180, 1100], [off + 1180, 45], [off + 370, 45]]),
    '#fffaf1',
  );
  emit('<g clip-path="url(#inside-' + side + ')">');
  // Clearance applies only on the parallel side. No radial limit at the end.
  const edge = upper + data.minimum;
  const band = box(origin, upper, xEnd, edge);
  shape(band, '#fff1d6', 'none', 0, id('band-' + side));
  shape(band, 'url(#zone)');
  line(
    trace([P([origin, edge]), P([xEnd, edge])]),
    gold,
    2.5,
    id('limit-' + side) + ' ' + dashed,
  );
  end();
  group('cheeks-' + side, 'Fixed cheek envelopes · 05D-05 and 06D-01');
  shape(
    box(origin, seam, xEnd, upper),
    'url(#blue)',
    slate,
    2,
    id('cheek-A-' + side),
  );
  shape(
    box(origin, lower, xEnd, seam),
    'url(#blue)',
    slate,
    2,
    id('cheek-B-' + side),
  );
  text(off + 82, 617, 'C2A   ·   Mating cheek   05D-05', 22, 700, '#304e68');
  text(off + 82, 660, 'C2B   ·   Mating cheek   06D-01', 22, 700, '#304e68');
  end();
  if (trial) {
    group('prior', 'Previous C2A Web 08 position');
    shape(webA(a.current), '#eef0f6', slate, 2.1, id('old-08') + ' ' + dashed);
    end();
  }
  group(trial ? 'proposal-W' : 'W', 'C2A Web 08 · 01A-05');
  shape(webA([ax, ay]), 'url(#jade)', pine, 2.4, id('web-08-' + side));
  end();
  group(trial ? 'fixed-X' : 'X', 'C2B Web 03 · 02A-03');
  shape(webB([bx, by]), 'url(#jade)', pine, 2.4, id('web-03-' + side));
  end();
  line(trace(curve), front, 4.5, id('glue-' + side));
  end();
  line('M' + (off + 60) + ' 270h900M' + (off + 60) + ' 1080h900', light, 1.5);

  if (!trial) {
    label(
      'W',
      111,
      329,
      'C2A · Web 08',
      a.id,
      [[276, 329]],
      P([561, ay]),
      pine,
    );
    label(
      'X',
      111,
      934,
      'C2B · Web 03',
      b.id,
      [[422, 934]],
      P([bx, 542]),
      pine,
    );
  } else {
    text(off + 85, 334, 'C2A · Web 08', 25, 700, pine);
    leader([[off + 411, 934], [off + 485, 934], P([bx, 542])], slate);
    text(off + 85, 942, 'C2B · Web 03 unchanged', 26, 700, ink);
    text(
      off + 85,
      980,
      'The 40 mm rule applies only to parallel webs.',
      22,
      400,
      sub,
    );
    arrow('move-08', P([517, a.current[1]]), P([517, ay]), motion, 5, false);
    text(off + 162, 434, mm(a.shift) + ' up', 24, 700, motion, 'start', halo);
  }

  // A is face to face. B is the shortest line between two corners.
  group('axes-' + side, 'Web centrelines in assembly coordinates');
  tag(off + 619, 337, 'WEB CENTRELINES', slate);
  line('M' + (off + 619) + ' 356h301', light, 1.8);
  for (const [name, axis, value, y] of [
    ['C2A · 08', 'Y', ay, 397],
    ['C2B · 03', 'X', bx, 441],
  ]) {
    text(off + 619, y, name, 23, 700, ink);
    text(off + 739, y, axis, 21, 700, slate);
    text(
      off + 920,
      y,
      mm(value),
      24,
      700,
      trial && axis === 'Y' ? teal : ink,
      'end',
    );
  }
  end();
  const xDim = 575;
  const s = P([xDim, upper]),
    t = P([xDim, ay - 6]);
  arrow('gap-08-' + side, s, t, col, 3, true);
  const labelX = trial ? off + 369 : off + 318;
  text(
    labelX,
    (s[1] + t[1]) / 2 + (trial ? -21 : 9),
    mm(a.gaps[index]),
    28,
    700,
    col,
    trial ? 'start' : 'end',
    halo,
  );
  const start = P([xEnd, lower]),
    stop = P([bx - 6, by]);
  arrow('gap-03-' + side, start, stop, slate, 3, true);
  const mid = [(start[0] + stop[0]) / 2, (start[1] + stop[1]) / 2];
  const reach = 80;
  const turn = [
    mid[0] - reach,
    mid[1] + ((stop[0] - start[0]) * reach) / (stop[1] - start[1]),
  ];
  const bump = off + 431;
  const callout = trace([[bump, turn[1]], turn, mid]);
  line(callout, paper, 6);
  line(callout, slate, 2);
  dots(...mid, 3.4, slate);
  text(bump - 12, turn[1] + 9, mm(b.gaps[index]), 28, 700, slate, 'end', halo);
  text(bump - 12, turn[1] + 40, 'Corner to corner', 20, 400, sub, 'end', halo);
  end();
}
panel(false);
panel(true);
group(
  'edge-key',
  'Web footprints, 40 mm parallel clearance, fixed curve and previous Web 08 outline',
);
shape('M60 1121h48v26H60Z', 'url(#jade)', pine, 1.8);
text(124, 1143, 'Web footprint', 23, 700, ink);
shape('M397 1121h48v26H397Z', '#fff1d6', gold, 1.5);
shape('M397 1121h48v26H397Z', 'url(#zone)');
text(461, 1143, '40 mm parallel clearance', 23, 700, ink);
line('M908 1134h55', front, 4.5);
text(981, 1143, 'Fixed glue edge', 23, 700, ink);
shape('M1283 1121h48v26h-48Z', '#eef0f6', slate, 2, dashed);
text(1348, 1143, 'Previous Web 08', 23, 700, ink);
line('M1672 1134h45', motion, 4);
shape('M1713 1126l16 8 -16 8Z', motion);
text(1740, 1143, 'Web 08 shift', 23, 700, ink);
end();
const svg = finish({
  first: [
    'Web 08',
    'Move ' +
      mm(a.shift) +
      ' up and shorten by ' +
      mm(a.trim) +
      ' to keep the tip 2.00 mm inside both curves.',
    230,
  ],
  second: [
    'Scope',
    'Position review only. The upper and lower C2A formers need wider shoulders for the relocated sockets.',
    230,
  ],
  stamp: 'CAD   ' + spec.source + '   /   C2',
}).replace(
  '>Exploded view</text>',
  '>Parallel webs only   ·   40 mm minimum / 50 mm target</text>',
);
// Lock the reviewed sheet and proof independently of any replay.
spec.svg_sha256 = 'a6297b48029454b79a3820efe58004a275414318d39eed3e7c8bbfeaf4ba73fe';
spec.png_sha256 = '13db4168db5dc9413d0668243d8c30eb1a0c4bd70417820003fd15fec0b3afb7';
const dir = process.argv[2];
fs.mkdirSync(dir);
for (const [ext, content] of [
  ['svg', svg],
  ['json', JSON.stringify(spec, null, 2) + '\n'],
])
  fs.writeFileSync(path.join(dir, 'C2A-Web08-parallel.' + ext), content, {
    flag: 'wx',
  });
