// Owner review only. Two separate collars, one location per type.
// The SVGs contain only local vectors and editable text.
'use strict';
const fs = require('node:fs'),
  path = require('node:path');
const sheet = require('../drawing-standard/sheet.cjs');
const {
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
} = require('./projection.cjs');
const lSha = '6e16be895327afe07b25522e6a49035b422dddbc9820c56fc4513c888fc271e2';
const old = source('supported.json', lSha);
const probeSha =
  'a6cd23c3576b48d361805d54865162d68f4ddfb861ff63488836dd30ee953e30';
const probes = source('probes.json', probeSha);
const assert = require('node:assert/strict');
assert.equal(probes.cad, old.cad);
assert.equal(probes.commit, old.commit);
assert.deepEqual(probes.proposal, {
  centre: trial.centre,
  bore: trial.bore,
  wall: trial.wall,
  sleeve_width: trial.body[0],
  flange: trial.flange,
  opening_B: trial.B_opening,
  leg_bores: trial.leg_holes,
});
assert.deepEqual(probes.trial_pilot, trial.pilot);
assert.equal(probes.clearance, trial.flange_bore);
for (const [k, sign] of [
  ['C1A', 1],
  ['C2A', -1],
]) {
  const data = probes[k];
  assert.equal(data.flange_to_web, trial.clearance_web);
  assert.equal(data.flange_to_cheek, trial.clearance_cheek);
  assert.deepEqual(data.shift, [trial.shift[0], sign * trial.shift[1]]);
  assert.deepEqual(
    data.pilot_stations.map(({ uv }) => uv).sort(),
    [...trial.stations].sort(),
  );
}
const proof = {
  '01-Collar-types': {
    svg_sha256:
      '7fd5e347b92316399ff40ef10be9210f555822ebb54c63cda0717e3e131732de',
    png_sha256:
      'f8cdf653b6cf0f9af1c5baa074b93c553219abdc984d1e64c11306d8a46df0e7',
  },
  '02-Square-collar-exploded': {
    svg_sha256:
      '433473989697eadaaa3d4eb5c04c4c45e44fdbae763c284b1995deb19d742e70',
    png_sha256:
      'c8668289460fecc5946bf5166b31567ca80a2989bb4c85ee31e36530cf747710',
  },
};
const common = {
  source: old.cad.slice(0, 8),
  cad_sha256: old.cad,
  commit: old.commit,
  status: 'Design review',
  reference_sha256: lSha,
  native_probe_sha256: probeSha,
  sections_sha256: probes.sections,
  proposal_mm: trial,
  location: { 'C1-02': 'Module_C1ACollar02', 'C2-04': 'Module_C2ACollar04' },
  assembly:
    'Centre the 40 mm leg in the square sleeve. The leg bears directly on the underside of A. Fit the four flange screws before B.',
  remove: ['09D-02', 'C1-02 packing', '02D-02', 'C2-04 packing'],
  scope:
    'Square sleeve on both curved corners for review. Existing L collars retained at supported corners.',
  excluded: ['E'],
  manufacturing: 'BLOCKED',
};
function save(name, spec, svg) {
  const dir = process.argv[2];
  if (proof[name]) Object.assign(spec, proof[name]);
  for (const [ext, raw] of [
    ['svg', svg],
    ['json', JSON.stringify(spec, null, 2) + '\n'],
  ])
    fs.writeFileSync(path.join(dir, name + '.' + ext), raw, { flag: 'wx' });
}
const header = {
  project: 'MARYPORT   /   CURVED PERIMETERS   ·   ITEM 4',
  caption: 'Design review   ·   Dimensions in mm',
};
const jade = 'url(#coolLight)',
  dk = 'url(#coolDark)',
  cut = 'url(#honeyCut)',
  honey = 'url(#honey)';
const planMap = (y) => (x, v) => [1320 + 3 * x, y - 3 * v];
function arc(arr, r) {
  return [
    ...arr.slice(0, 7),
    ...range(24, (u) => [
      36.1 + r * Math.cos((u * Math.PI) / 2),
      36.1 + r * Math.sin((u * Math.PI) / 2),
    ]),
    ...arr.slice(9),
  ];
}
function compare() {
  const spec = {
    ...common,
    title: 'Maryport · L-shaped and square leg collars',
    parts: { Q: 'C1-03', P: 'C1-02' },
    details: ['supported', 'curved'],
    reference: old.objects,
    projection:
      'Isolated collars seen from the open corner and from the two leg bolt faces. Matched scale. Both plan sections at Z 1405 mm. Flange footprint projected onto the curved section.',
  };
  const s = sheet(spec, {
    ...header,
    heading: 'Leg collars',
    subheadX: 408,
    scope: 'C1A   /   Two corner types',
    description:
      'The open collar sits against two walls. The curved corner uses a full square sleeve with an integral top flange, leaving the leg in direct contact with the upper former.',
  });
  const {
    line,
    text,
    leader,
    label,
    detail,
    group,
    end,
    finish,
    ink,
    teal,
    sub,
    slate,
    front,
    light,
  } = s;
  const { side, surface, paint, hole, plan, run, dark, squareBody } =
    helpers(s);
  const a = 0.7,
    cs = Math.cos(a),
    sn = Math.sin(a),
    el = 0.51,
    co = Math.sqrt(1 - el * el),
    scale = 5.48;
  const left = (u, v, z) => [
    341 + scale * ((u - 35) * cs - (v - 35) * sn),
    638 - scale * ((u - 35) * sn * el + (v - 35) * cs * el + (z - 36) * co),
  ];
  const right = (u, v, z) => [
    912 - scale * ((u - 47) * cs + (v - 35) * sn),
    638 + scale * ((-(u - 47) * sn + (v - 35) * cs) * el - (z - 36) * co),
  ];
  group(
    'guides',
    'Both collars shown at the same scale, isolated from the frame',
  );
  line('M623 188V1080', light, 1.7);
  line('M61 963H588M657 963H1186', light, 1.6);
  end();
  group('Q', 'L-shaped collar · C1-03 · existing two-wall support');
  // The camera faces the inside corner. The wing fronts mask the outside blend.
  const head = arc(old.head, 26);
  side(left, [old.body[0], old.body[1]], 0, 72, dk);
  side(left, [old.body[1], old.body[2]], 0, 72, jade);
  for (const z of [20, 50]) {
    hole((u, h) => left(u, 40.1, h), 20.1, z, 3.1);
    hole((v, h) => left(40.1, v, h), 20.1, z, 3.1);
  }
  side(left, [old.body[12], old.body[0]], 0, 72, jade);
  side(left, [old.body[2], old.body[3]], 0, 72, dk);
  for (const z of [14, 32, 50]) {
    hole((u, h) => left(u, 0, h), 61, z, 1.6);
    hole((v, h) => left(0, v, h), 61, z, 1.6);
  }
  surface(left, head, 72, 'url(#rimTop)', dark, 1.8, id('supported-top'));
  for (const [a, b] of [
    [0, 1],
    [1, 2],
  ])
    line(run([left(...old.head[a], 72), left(...old.head[b], 72)]), front, 3.1);
  end();
  group(
    'P',
    'Square collar · C1-02 · four walls with a 40.4 mm through opening',
  );
  squareBody(right);
  end();
  label(
    'Q',
    86,
    213,
    'L-shaped collar',
    'C1-03 · Existing',
    [
      [294, 213],
      [357, 274],
    ],
    left(46, 49, 72),
    slate,
  );
  label(
    'P',
    681,
    213,
    'Square collar',
    'C1-02 · Proposed',
    [
      [912, 213],
      [982, 286],
    ],
    right(21, 20, 76),
    teal,
  );
  text(61, 1008, 'Two walls support the corner', 29, 700);
  text(61, 1047, 'The leg sits against the two inner faces.', 23, 400, sub);
  text(61, 1080, 'Each wing fixes to a wall.', 23, 400, sub);
  text(660, 1008, 'Four sides surround the leg', 29, 700);
  text(660, 1047, 'The 4 mm flange fixes to the upper former.', 23, 400, sub);
  text(660, 1080, 'The leg passes through the centre.', 23, 400, sub);
  group(
    'edge-key',
    'Orange marks the open seat and the flange rim. The plan shows the fitted leg.',
  );
  line('M62 1141h38', front, 5);
  text(114, 1148, 'Seat or flange edge', 21, 700);
  line('M380 1141h38', '#59809d', 11);
  text(432, 1148, 'Wall or cheek', 21, 700);
  text(1186, 1148, 'Same scale   ·   Fixings omitted', 21, 400, sub, 'end');
  end();
  detail(
    'supported',
    'C1-03 · existing right-angle corner',
    'PLAN   /   SUPPORTED CORNER',
    'L-shaped collar',
    'Two straight walls meet at the leg.',
    'The collar fits the other two faces.',
  );
  const lp = (x, y) => [1345 + 3 * x, 571 - 3 * y];
  paint(lp, old.wall, 'url(#blue)', slate);
  paint(lp, old.cheek, 'url(#blue)', slate);
  paint(lp, arc(old.body, 14), jade, dark, 1.8, id('l-section'));
  paint(lp, old.extrusion, '#f1f6fa', '#3d5f77', 1.7, id('supported-leg'));
  paint(lp, old.core, '#6a8ba4', slate);
  for (const x of [0, 1]) {
    const points = [
      [0, 40.1],
      [40.1, 40.1],
      [40.1, 0],
    ];
    line(run([lp(...points[x]), lp(...points[x + 1])]), front, 3);
  }
  leader([[1642, 399], [1572, 399], lp(37, 44)], teal);
  text(1657, 407, 'Two inner faces', 23, 700, teal);
  leader([[1642, 483], [1567, 483], lp(21, 21)], slate);
  text(1657, 491, '40 × 40 mm leg', 23, 700, slate);
  leader([[1642, 567], [1599, 567], lp(67, -6)], slate);
  text(1657, 575, 'Cheek 06D-09', 23, 700, slate);
  end();
  detail(
    'curved',
    'C1-02 · trial sleeve and projected flange',
    'PLAN   /   CURVED CORNER',
    'Square collar',
    'Only the cheek remains beside the leg.',
    'The sleeve replaces the support and packer.',
  );
  const p = planMap(1087);
  plan(p, false);
  leader([[1642, 879], [1595, 879], p(62, 57.2)], teal);
  text(1657, 887, '4 mm sleeve wall', 23, 700, teal);
  leader([[1642, 953], [1595, 953], p(76, 37)], teal);
  text(1657, 961, '66 × 66 mm flange', 23, 700, teal);
  leader([[1642, 1027], [1598, 1027], p(75, 7)], ink);
  text(1657, 1035, 'Four screw holes', 23, 700);
  leader([[1642, 1101], [1608, 1101], p(84.38, 5)], '#594a91');
  text(1657, 1109, 'Fascia line', 23, 700, '#594a91');
  end();
  const svg = finish({
    first: [
      'Proposal',
      'Keep the L at C1-03. Use a square collar at C1-02 and mirror it at C2-04.',
      231,
    ],
    second: [
      'Scope',
      'Remove supports 09D-02 and 02D-02 and their packers. See sheet 2 for flange clearances.',
      231,
    ],
    stamp: 'CAD  ' + spec.source + '    /    1 OF 2',
  }).replace('>Exploded view</text>', '>Side by side</text>');
  save('01-Collar-types', spec, svg);
}

function exploded() {
  const spec = {
    ...common,
    title: 'Maryport · Square leg collar · Curved corner',
    parts: { A: '04A-01', P: 'C1-02', B: '03A-01', L: 'C1-02' },
    details: ['plan', 'section'],
    native: {
      A: 'Module_C1AUpperFormer',
      B: 'Module_C1ALowerFormer',
      L: 'Module_C1ALeg02',
      P: 'Module_C1ACollar02',
    },
    mirror: { leg: 'C2-04', A: '06A-01', B: '05A-01', cheek: '06D-10' },
    projection:
      'From −X, +Y and +Z. All four exploded parts share an axis. Plan from above and section along local depth at u = 47. Section omits extrusion slots and fastening hardware.',
  };
  const s = sheet(spec, {
    ...header,
    heading: 'Square leg collar',
    subheadX: 565,
    scope: 'C1A · C1-02   /   Mirror at C2A · C2-04',
    description:
      'A square sleeve with four walls and a top flange. Fit the sleeve under A and close B before sliding the leg upwards through the lower opening to seat on A.',
  });
  const {
    emit,
    group,
    end,
    text,
    line,
    path: shape,
    poly,
    pt,
    label,
    detail,
    leader,
    teal,
    front,
    ink,
    sub,
    slate,
    violet,
    finish,
  } = s;
  const {
    run,
    flat,
    side,
    surface,
    paint,
    plan,
    dash,
    wood,
    dark,
    metal,
    squareBody,
  } = helpers(s);
  const a = 0.605,
    ca = Math.cos(a),
    sa = Math.sin(a),
    sy = 0.335,
    cy = Math.sqrt(1 - sy ** 2),
    scale = 3.54;
  const at =
    (level) =>
    (u, v, z = 0) => [
      591 - scale * (ca * (u - 47) + sa * (v - 35)),
      level + scale * (sy * (-sa * (u - 47) + ca * (v - 35)) - cy * z),
    ];
  const up = at(244),
    body = at(684),
    down = at(795),
    foot = at(988);
  group('guides', 'Axial registration. Exploded gaps exaggerated.');
  for (const [u, v] of trial.stations) {
    line(run([up(u, v, -12), body(u, v, 76)]), '#548e85', 1.8, dash);
  }
  for (const [u, v] of square(48.4)) {
    line(run([body(u, v, 0), down(u, v, 0)]), '#548e85', 1.65, dash);
  }
  for (const [u, v] of square(40)) {
    line(run([down(u, v, -12), foot(u, v, 0)]), '#778d9d', 1.7, dash);
  }
  end();

  function former(key, layer, proj) {
    const top = key === 'A',
      profile = rim(layer),
      contour = ccw(profile.outline);
    group(
      key,
      (top ? 'Upper' : 'Lower') +
        ' former · ' +
        spec.parts[key] +
        ' · restored local rim',
    );
    for (let i = 0; i < contour.length; i++) {
      const b = contour[i],
        d = contour[(i + 1) % contour.length];
      if ((d[0] - b[0]) * ca + (d[1] - b[1]) * sa >= -1e-6) continue;
      side(proj, [b, d], -12, 0, cut, wood, 1.45);
      for (const zz of [-3, -6, -9])
        line(run(flat(proj, [b, d], zz)), '#ecbc85', 1.2);
    }
    const slot = poly(flat(proj, layer.slot, 0));
    const opening = square(41.2),
      cutout = poly(flat(proj, opening, 0));
    const outline = poly(flat(proj, contour, 0));
    // There is a through opening in B, not a second dark solid.
    shape(
      outline + slot + (top ? '' : cutout),
      honey,
      wood,
      1.8,
      'fill-rule="evenodd" id="stock-' + key + '"',
    );
    shape(slot, '#8b511f', wood, 1.4);
    if (!top) {
      emit(
        '<defs><clipPath id="wall-opening"><path d="' +
          cutout +
          '"/></clipPath></defs><g clip-path="url(#wall-opening)">',
      );
      side(proj, [opening[0], opening[1]], -12, 0, 'url(#tunnel)', wood, 1.55);
      side(proj, [opening[1], opening[2]], -12, 0, '#a06128', wood, 1.55);
      end();
      shape(cutout, 'none', wood, 1.55, id('leg-opening'));
    }
    if (top)
      shape(poly(circle(...layer.cheek, 3.1, proj)), '#c98d45', wood, 1.2);
    shape(poly(circle(...layer.cheek, 1.75, proj)), '#6d3b17', wood, 1.2);
    line(run(flat(proj, profile.edge, 0)), front, 3.6);
    if (top)
      for (const [u, v] of trial.stations) {
        const [x, y] = proj(u, v);
        line(
          run([
            [x - 7, y],
            [x + 7, y],
          ]) +
            'M' +
            pt([x, y - 5]) +
            'v10',
          teal,
          1.7,
        );
        shape(poly(circle(u, v, 1, proj)), 'none', teal, 1.25, dash);
      }
    end();
  }
  former('A', c.upper, up);
  group('P', 'Square sleeve with integral flange · C1-02 · proposed');
  squareBody(body);
  end();
  former('B', c.lower, down);
  group('L', '4040 extrusion · C1-02 · proposed position, cropped');
  const extrusion = ccw(leg(47, 35));
  const walls = extrusion
    .map((u, i) => {
      const v = extrusion[(i + 1) % extrusion.length],
        x = (u[0] + v[0]) / 2,
        y = (u[1] + v[1]) / 2;
      return {
        u,
        v,
        d: -sa * x + ca * y,
        visible: (v[0] - u[0]) * ca + (v[1] - u[1]) * sa < 0,
        fill:
          Math.abs(x - 27) < 0.0001
            ? 'url(#darkSteel)'
            : Math.abs(y - 55) < 0.0001
              ? 'url(#steel)'
              : u[0] === v[0]
                ? '#748da2'
                : '#476173',
      };
    })
    .filter((w) => w.visible)
    .sort((a, b) => a.d - b.d);
  for (const w of walls) side(foot, [w.u, w.v], -27, 0, w.fill, metal, 1.5);
  surface(foot, extrusion, 0, '#eaf2f7', metal, 1.6, id('leg-top'));
  shape(poly(circle(47, 35, 3.6, foot)), metal, ink, 1);
  end();

  label(
    'A',
    84,
    216,
    'Upper former',
    '04A-01 · 12 mm',
    [[236, 216]],
    up(73, 23),
    '#ae591e',
  );
  label(
    'P',
    84,
    485,
    'Square collar',
    'C1-02 · Proposed',
    [
      [265, 485],
      [363, 525],
    ],
    body(60, 59.2, 37),
    teal,
  );
  label(
    'B',
    84,
    771,
    'Lower former',
    '03A-01 · 12 mm',
    [[241, 771]],
    down(77, 23),
    '#ae591e',
  );
  label(
    'L',
    84,
    977,
    'Slotted leg',
    'C1-02 · 40 × 40 mm',
    [
      [265, 977],
      [365, 1008],
    ],
    foot(60, 55, -14),
    slate,
  );

  const note = (y, head, a, b, col = ink) => {
    text(895, y, head, 24, 700, col);
    text(895, y + 33, a, 22, 400, sub);
    if (b) text(895, y + 62, b, 22, 400, sub);
  };
  leader([[877, 213], [808, 213], up(19, 7)], teal);
  note(
    219,
    'Four underside pilots',
    'Ø2 × 9 mm trial.',
    'Crosses mark centres.',
    teal,
  );
  leader([[877, 409], [810, 409], body(22, 42, 76)], teal);
  note(
    416,
    '66 × 66 × 4 mm flange',
    'Four Ø3.2 mm holes',
    'on a 56 mm square.',
    teal,
  );
  leader([[877, 572], [807, 572], body(22.8, 35, 50)], teal);
  note(
    579,
    'Four Ø6.2 mm holes',
    'Two per accessible face',
    'at 30 mm pitch.',
    teal,
  );
  leader([[877, 797], [813, 797], down(26.4, 32)], '#ae591e');
  note(
    803,
    '41.2 mm square opening',
    'Replace the open notch.',
    'Leave 0.6 mm per side.',
    '#ae591e',
  );
  leader([[877, 986], [796, 986], foot(30, 29)], slate);
  note(
    993,
    'Slide the leg up',
    'Pass through B and',
    'the sleeve to reach A.',
    slate,
  );
  group('edge-key', 'Edge and assembly axis conventions');
  line('M61 1146h38', front, 5);
  text(112, 1153, 'Glue or contact edge', 21, 700);
  line('M380 1146h43', '#548e85', 2, dash);
  text(435, 1153, 'Alignment', 21, 700);
  text(
    1195,
    1153,
    'Cropped parts   ·   Gaps exaggerated   ·   Fixings omitted',
    20,
    400,
    sub,
    'end',
  );
  end();

  detail(
    'plan',
    'C1A pilot stations and local leg position',
    'PLAN   /   UPPER FORMER REMOVED',
    'Flange clearances',
    'Move the leg 14.9 mm away from the cheek',
    'and 2.9 mm inboard at both curved corners.',
  );
  const p = planMap(595);
  plan(p, true);
  leader([[1640, 388], [1582, 388], [1541, 389], p(25, 69.125)], teal);
  text(1655, 396, '2.25 mm to Web 02', 23, 700, teal);
  leader([[1640, 475], [1599, 475], p(85.89, 44)], violet);
  text(1655, 483, 'Restored edge', 23, 700, violet);
  text(1655, 514, 'Both former layers', 21, 400, sub);
  leader([[1640, 578], [1602, 578], p(70, 1)], slate);
  text(1655, 584, '2 mm to cheek', 23, 700, slate);
  text(1655, 614, '06D-09 retained', 21, 400, sub);
  end();
  detail(
    'section',
    'Assembled axial section through the leg',
    'SECTION X–X   /   ASSEMBLED',
    'The leg bears directly on A',
    'Allow 0.2 mm per side around the leg.',
    'Fit the flange screws from below before B.',
  );
  const cutMap = (v, z) => [1315 + v * 2.73, 1086 - z * 2.73];
  const block = (name, u, y, w, h, col, edge, hatch = true) => {
    const arr = rect(u, y, w, h);
    paint(cutMap, arr, col, edge, 1.5, id(name));
    if (hatch) paint(cutMap, arr, 'url(#hatch)', 'none', 0);
  };
  block('A-section', 0, 76, 84, 88, honey, wood);
  block('B-front', 0, -12, 14.4, 0, cut, wood);
  block('B-back', 55.6, -12, 84, 0, honey, wood);
  block('section-leg', 15, -17, 55, 76, 'url(#steel)', slate, false);
  for (const [i, [lo, hi]] of [
    [10.8, 14.8],
    [55.2, 59.2],
  ].entries()) {
    block('sleeve-' + i, lo, 0, hi, 72, jade, dark);
  }
  block('flange-0', 2, 72, 14.8, 76, jade, dark);
  block('flange-1', 55.2, 72, 68, 76, jade, dark);
  for (const z of [20, 50]) {
    block(
      'clearance-' + z,
      55.2,
      z - 3.1,
      59.2,
      z + 3.1,
      '#fffefa',
      teal,
      false,
    );
    line(
      run([cutMap(51, z), cutMap(62, z)]),
      teal,
      1.3,
      'stroke-dasharray="5 4"',
    );
  }
  line(run([cutMap(14, 76), cutMap(54, 76)]), front, 4.1);
  text(1352, 869, 'A', 20, 700, ink, 'middle');
  text(1521, 1109, 'B', 20, 700, ink, 'middle');
  text(1411, 991, 'Leg', 24, 700, ink, 'middle');
  for (const [y, kind, endpoint, col] of [
    [861, 'Leg seat', cutMap(44, 76), '#b55917'],
    [917, '4 mm flange', cutMap(63, 74), teal],
    [990, '72 mm sleeve', cutMap(57.2, 38), teal],
    [1074, '40.4 mm bore', cutMap(55.2, 9), dark],
  ]) {
    leader([[1640, y], [1593, y], endpoint], col);
    text(1655, y + 8, kind, 23, 700, col);
  }
  text(
    1274,
    1157,
    'Leg slots omitted. Flange screws lie outside this section.',
    21,
    400,
    sub,
  );
  end();
  const svg = finish({
    first: [
      'Proposal',
      'Use the square collar at C1-02 and C2-04. Remove both curved supports and packers.',
      228,
    ],
    second: [
      'Review',
      'Trial dimensions only. Check tolerances, fasteners and strength before manufacture.',
      228,
    ],
    stamp: 'CAD  ' + spec.source + '    /    2 OF 2',
  });
  save('02-Square-collar-exploded', spec, svg);
}
fs.mkdirSync(process.argv[2]);
compare();
exploded();
