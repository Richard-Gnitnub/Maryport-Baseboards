'use strict';
const fs = require('node:fs'),
  join = require('node:path').join;
const {
  study,
  source,
  centre,
  outline,
  web,
  circle,
  plus,
  lerp,
} = require('./geometry.cjs');
const output = process.argv[2];
if (!output) throw Error('Supply a fresh review output directory');
const dashed = 'stroke-dasharray="7 7"',
  axis = 'stroke-dasharray="9 5 2 5"';
const wax = '#855624',
  pine = '#1b5952',
  jade = 'url(#jade)',
  honey = 'url(#honey)';
const notes = [
  [
    'C1A   /   07     •     Reference joint',
    'Use the original fingers, socket reliefs and pilot positions as the reference for curved web ends.',
    'The standard',
    'Keep two flush fingers and one centred screw on each face. Preserve the full bearing under riser 19.',
    'Trial setback',
    '2.00 mm minimum to the curved glue edge. The fascia is a future addition.',
  ],
  [
    'C1B   /   03 + 09     •     Proposal',
    'Enlarge both shoulders past the crossing. Leave the half-lap and the front fingers in place.',
    'Web 03',
    'Shorten the upper pitch to 26 mm. The 36 mm pattern would cut 7.12 mm into the bearing length under riser 10.',
    'Web 09',
    'Use a new blank for the lower finger. The existing rebate has already removed the required stock.',
  ],
  [
    'C3B   /   02     •     Proposal',
    'Shorten the tip by 2 mm along the web. Retain its centreline, both crossing joints and the two risers.',
    'Decision needed',
    'The 2 mm trim increases the minimum setback to 3.084 mm. This fails the current 1.95–2.05 mm digital check.',
    'Alternative',
    'Keep the tip and first socket fixed. Use the same pitches with a 12 mm first station.',
  ],
];

function draw(reg, i) {
  const k = reg.webs[0],
    cross = i === 1,
    c3 = i === 2;
  const N = notes[i],
    st = study.stations[k];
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
    brown,
    teal,
    slate,
    violet,
    front,
    paper,
    light,
    tag,
    leader,
    label,
    detail,
    finish,
  } = require('../drawing-standard/sheet.cjs')(reg, {
    project:
      'MARYPORT    /    CURVED PERIMETERS     •     0' + (i + 1) + '  OF  03',
    heading: reg.heading,
    subheadX: [546, 493, 531][i],
    scope: N[0],
    caption: 'Design review   ·   Dimensions in mm',
    description: N[1] + ' ' + N[3] + ' ' + N[5],
  });
  const linepts = (p) => 'M' + p.map(pt).join('L');
  const P = ([d, t], z) => [
    [827, 838, 787][i] - [5.74, 3.88, 4.78][i] * d + [3.89, 3.13, -3.67][i] * t,
    [657, 684, 664][i] -
      [0.68, 0.76, 0.79][i] * d +
      [-1.0, -0.88, 1.18][i] * t -
      [3.49, 3.78, 3.92][i] * (z - 50),
  ];
  const za = [284, 320, 305][i],
    zb = [974, 1015, 1002][i];
  const F = (l, v) => [
    P(v, 50)[0],
    P(v, 50)[1] - [657, 684, 664][i] + (l === 'A' ? za : zb),
  ];
  const storeys = { A: outline(k, 'A'), B: outline(k, 'B') };
  const faceFill = 'url(#honeyCut)',
    step = [0, [3.49, 3.78, 3.92][i] * 12];
  const mark = (id, d, f, s, width = 1.5, more = '') =>
    path(d, f, s, width, 'id="' + id + '" ' + more);
  function walls(pp, offset, fill, col, veneer = false) {
    const a = pp.reduce((t, p, j) => {
      let q = pp[(j + 1) % pp.length];
      return t + p[0] * q[1] - p[1] * q[0];
    }, 0);
    let seg = [];
    const flush = () => {
      if (seg.length < 2) return;
      path(
        poly(seg.concat(seg.map((v) => plus(v, offset)).reverse())),
        fill,
        col,
        1.6,
      );
      if (veneer)
        for (const u of [0.31, 0.68])
          line(
            linepts(
              seg.map((v) =>
                plus(
                  v,
                  offset.map((n) => u * n),
                ),
              ),
            ),
            '#f9daa8',
            1,
          );
      seg = [];
    };
    for (let j = 0; j < pp.length; j++) {
      const p = pp[j],
        q = pp[(j + 1) % pp.length];
      if (((q[0] - p[0]) * offset[1] - (q[1] - p[1]) * offset[0]) * a < 0) {
        if (!seg.length) seg.push(p);
        seg.push(q);
      } else flush();
    }
    flush();
  }
  const pilot = (proj, l, id) => {
    const m = study.stations[id][l][1];
    const hole = (r) =>
      poly(circle(0, 0, r).map(([d, t]) => proj(centre(id, m + d, t))));
    if (l === 'A') mark('seat-' + id + '-' + l, hole(3.1), '#cf9550', wax, 1.7);
    mark('bore-' + id + '-' + l, hole(1.75), '#573a21', wax, 1.2);
  };
  function former(l) {
    const row = storeys[l],
      project = (v) => F(l, v),
      top = row.edge.map(project);
    group(
      l,
      l + ' · ' + (l === 'A' ? 'Upper' : 'Lower') + ' former ' + reg.parts[l],
    );
    walls(top, step, faceFill, wax, true);
    mark(l + '-outline', poly(top), honey, wax, 1.9);
    const edge = row.glue.map(project);
    path(
      poly(edge.concat(edge.map((v) => plus(v, step)).reverse())),
      front,
      '#944816',
      1.5,
    );
    for (const u of [0.3, 0.7])
      line(
        linepts(
          edge.map((v) =>
            plus(
              v,
              step.map((n) => n * u),
            ),
          ),
        ),
        '#ffe6b8',
        1.35,
      );
    for (const [j, h] of row.holes.entries()) {
      if (Math.max(...h.map((p) => p[0])) - Math.min(...h.map((p) => p[0])) < 8)
        continue;
      const pts = h.map(project);
      mark(l + '-socket-' + j, poly(pts), '#684521', '#73411b', 1.45);
      const clip = 'clip-' + l + '-' + j;
      emit(
        '<defs><clipPath id="' +
          clip +
          '"><path d="' +
          poly(pts) +
          '"/></clipPath></defs>',
      );
      for (const o of [4, 9])
        line(
          linepts(pts.map((v) => plus(v, [0, o]))),
          '#b98043',
          1.1,
          'clip-path="url(#' + clip + ')"',
        );
    }
    for (const site of reg.webs) pilot(project, l, site);
    end();
  }
  function board(id, j) {
    const letter = j ? 'X' : 'W',
      near = c3 || j ? 6 : -6;
    const project = ([d, z], t = near) => P(centre(id, d, t), z);
    const side = web(id),
      pts = side.map((p) => project(p));
    const offset = project([0, 0], -near).map((n, h) => n - project([0, 0])[h]);
    group(
      letter,
      letter + ' · Web ' + id.slice(-2) + ' · ' + reg.parts[letter],
    );
    walls(pts, offset, 'url(#jadeCut)', pine);
    mark('face-' + id, poly(pts), jade, pine, 1.95);
    for (let j = 0; j < pts.length; j++) {
      const a = pts[j],
        b = pts[(j + 1) % pts.length],
        e = side[j],
        f = side[(j + 1) % pts.length];
      if (e[1] >= 87.99 && e[1] === f[1] && Math.abs(f[0] - e[0]) > 1.1) {
        path(
          poly([a, b, plus(b, offset), plus(a, offset)]),
          '#bde7dd',
          pine,
          1.35,
        );
      }
    }
    const mid = study.stations[id].A[1];
    path(
      poly(circle(0, 0, 1).map(([u, t]) => project([mid + u, 88], t))),
      pine,
      pine,
    );
    if (j) {
      // The projecting end of Web 03 is in front of Web 09 below the lap.
      const nose = ([t, z]) => P([18.565922, t], z),
        q = [
          [-13.440344, 12],
          [-13.440344, 88],
          [-6, 88],
          [-6, 12],
        ].map(nose);
      const off = P([30.565922, 0], 0).map(
        (n, h) => n - P([18.565922, 0], 0)[h],
      );
      const faces =
        poly(q) +
        poly([q[0], q[1], plus(q[1], off), plus(q[0], off)]) +
        poly([q[1], q[2], plus(q[2], off), plus(q[1], off)]);
      emit(
        '<defs><clipPath id="nose-clip"><path d="' +
          faces +
          '"/></clipPath></defs>',
      );
    }
    end();
  }
  former('B');
  group(
    'guides',
    'Dashed guides register the finger centres with their sockets.',
  );
  for (const id of reg.webs)
    for (const l of ['A', 'B'])
      for (const m of [0, 2]) {
        const u = centre(id, study.stations[id][l][m]);
        line(
          linepts([F(l, u), P(u, l === 'A' ? 100 : 0)]),
          '#428577',
          1.95,
          dashed,
        );
      }
  end();
  if (cross) board('C1B03', 1);
  board(k, 0);
  if (cross) {
    emit('<g clip-path="url(#nose-clip)"><use href="#X"/></g>');
  }
  former('A');
  const place = (l, y, x, t) =>
    label(
      l,
      86,
      y,
      l === 'A' ? 'Upper former' : 'Lower former',
      reg.parts[l],
      [[223, y]],
      F(l, [x, t]),
      brown,
    );
  if (i === 0) {
    place('A', 215, 18, -60);
    place('B', 888, 38, -63);
    label(
      'W',
      86,
      529,
      'Web 07',
      reg.parts.W,
      [[300, 529]],
      P([71, -6], 68),
      teal,
    );
  } else if (cross) {
    place('A', 214, 80, -26);
    place('B', 897, 92, -24);
    label(
      'W',
      86,
      541,
      'Web 09',
      reg.parts.W,
      [[187, 541]],
      P([103, -6], 65),
      teal,
    );
    label(
      'X',
      1080,
      459,
      'Web 03',
      reg.parts.X,
      [[1005, 459]],
      P(centre('C1B03', 75, 6), 72),
      teal,
      true,
    );
  } else {
    place('A', 201, 76, 23);
    place('B', 896, 74, 17);
    label(
      'W',
      86,
      540,
      'Web 02',
      reg.parts.W,
      [[294, 540]],
      P([76, 6], 66),
      teal,
    );
  }
  function call(x, y, title, second, elbow, target, col) {
    leader([[x - 15, y - 8], elbow, target], col);
    text(x, y, title, 23, 700, col);
    text(x, y + 29, second, 20, 400, sub);
  }
  if (!cross) {
    call(
      960,
      526,
      c3 ? 'First finger' : '12 × 12 mm',
      c3 ? 'Socket stays fixed' : 'Flush finger',
      [906, 518],
      P([st.A[0], 0], 100),
      teal,
    );
    call(
      960,
      711,
      c3 ? '2 mm inboard' : '12 mm web',
      c3 ? 'Tip only, along −Y' : 'End face',
      [900, 703],
      P([st.tip, 0], 47),
      teal,
    );
    if (c3) {
      leader([[942, 898], [760, 898], P([58, 6], 4)], teal);
      text(959, 899, 'New lower finger', 23, 700, teal);
      text(959, 927, 'New blank needed', 20, 400, sub);
    } else
      call(
        960,
        836,
        'Lower fixing',
        '33 mm from end',
        [911, 828],
        F('B', [33, 0]),
        brown,
      );
  } else {
    leader([[212, 862], [352, 862], P([30.565922, -6], 49)], teal);
    text(60, 866, 'Half-lap', 23, 700, teal);
  }
  group('edge-key', 'Orange glue edges and dashed assembly guides');
  rect(60, 1139, 33, 13, front, 2);
  text(107, 1153, 'Glue edge', 22, 700);
  line('M275 1146h52', teal, 2, dashed);
  text(342, 1153, 'Alignment', 22, 700);
  text(
    1192,
    1153,
    'Local crop   ·   Gaps enlarged   ·   Other framing and screws omitted',
    20,
    400,
    sub,
    'end',
  );
  end();
  const dim = (x1, x2, y, y0, caption, side = false) => {
    for (const x of [x1, x2])
      line('M' + r(x) + ' ' + r(y0) + 'V' + r(y + (side ? 6 : -6)), sub, 1.2);
    line('M' + r(x1) + ' ' + r(y) + 'H' + r(x2), ink, 1.45);
    for (const [x, sign] of [
      [x1, 1],
      [x2, -1],
    ])
      path(
        poly([
          [x, y],
          [x + 9 * sign, y - 3.6],
          [x + 9 * sign, y + 3.6],
        ]),
        ink,
      );
    text(
      r((x1 + x2) / 2),
      y + (side ? 23 : -8),
      caption,
      20,
      700,
      ink,
      'middle',
    );
  };
  function plan(layer, x, y, scale, labeltext, old = false) {
    const row = old ? source[k][layer] : storeys[layer],
      ref = source[k][layer];
    const p = ([d, t]) => [x - d * scale, y - t * scale * (c3 ? -1 : 1)];
    const clip = 'plan-' + labeltext[0];
    const start = x > 1700 ? 1609 : 1274;
    emit(
      '<defs><clipPath id="' +
        clip +
        '"><rect x="' +
        start +
        '" y="377" width="317" height="182"/></clipPath></defs><g clip-path="url(#' +
        clip +
        ')">',
    );
    const d = poly(row.edge.map(p));
    path(d, honey, wax, 1.65);
    if (!old && i > 0)
      line(poly(ref.edge.map(p)), slate, 1.7, 'stroke-dasharray="5 5"');
    const g = storeys[layer].glue.map(p);
    line(linepts(g), front, 4.6);
    if (!cross && !c3)
      line(linepts(g.map((v) => plus(v, [6, 0]))), violet, 2, dashed);
    for (const h of row.holes) path(poly(h.map(p)), '#654529', wax, 1);
    for (const id of reg.webs) {
      const [a, m, b] = study.stations[id][layer];
      const pt0 = (u, v) => p(centre(id, u, v));

      line(linepts([pt0(-1, 0), pt0(b + 27, 0)]), slate, 1.2, axis);
      for (const f of old ? [a] : [a, b]) {
        const h = [
          [f - 6, -6],
          [f + 6, -6],
          [f + 6, 6],
          [f - 6, 6],
        ].map((v) => pt0(...v));
        path(poly(h), jade, pine, 1.6);
        const [cx, cy] = pt0(f, 0);
        line(
          'M' +
            r(cx - 4) +
            ' ' +
            r(cy) +
            'h8M' +
            r(cx) +
            ' ' +
            r(cy - 4) +
            'v8',
          pine,
          1.3,
        );
      }
      if (!old) {
        const [cx, cy] = pt0(m, 0);
        dots(r(cx), r(cy), r(3.1 * scale), paper, brown, 1.8);
        dots(r(cx), r(cy), r(1.75 * scale), brown);
      }
    }
    end();
    text(start + 158, 367, labeltext, 21, 700, i ? teal : ink, 'middle');
    if (!i) {
      const [a, m, b] = st[layer];
      dim(x - b * scale, x - a * scale, 570, y + 24, b - a + ' mm', true);
    }
  }
  if (!i) {
    detail(
      'plan',
      'Upper and lower shoulders in plan',
      'PLAN   /   BOTH LAYERS',
      'Two fingers, one screw',
      'Keep the first finger centre 10 mm from the web end.',
      'R4 shoulders surround the 12.2 mm square sockets.',
    );
    plan('A', 1555, 475, 3.66, 'A   ·   Upper');
    plan('B', 1903, 475, 3.66, 'B   ·   Lower');
    text(
      1274,
      616,
      'Pitch between centres. Violet dashes show the fascia line.',
      20,
      400,
      sub,
    );
  } else {
    detail(
      'plan',
      'Original and proposed upper former',
      'PLAN   /   UPPER FORMER',
      cross ? 'Keep the crossing intact' : 'Widen the upper shoulder',
      cross
        ? 'Keep both first fingers beyond the half-lap.'
        : 'The new shoulder surrounds the second socket.',
      cross
        ? 'Join the two new shoulders into one land.'
        : 'The lower former has room for both sockets.',
    );
    for (const old of [true, false])
      plan(
        'A',
        (old ? 1274 : 1609) + (cross ? 251 : 203),
        cross ? 507 : 486,
        cross ? 2.06 : 2.23,
        old ? 'Existing' : 'Proposed',
        old,
      );
    text(
      1274,
      613,
      'Dashed outline shows the original shoulder.',
      20,
      400,
      sub,
    );
  }
  end();
  function section(id, x, y, sx, sy, small = false) {
    const row = study.stations[id],
      endD = source[id].frame[4];
    const pro = ([d, z]) => [x - sx * d, y + sy * (100 - z)];
    const shape = poly(web(id).map(pro));
    mark('section-' + id, shape, jade, pine, 1.6);
    path(shape, 'url(#hatch)');
    for (const l of ['A', 'B']) {
      const upper = l === 'A',
        [a, m, b] = row[l];
      const loc = (d, h) => pro([d, upper ? 100 - h : h]);
      const wallEnd =
        id === 'C3B02' && !upper
          ? endD
          : id === 'C1B09' && !upper
            ? 104.715
            : b + 16;
      const outside = {
        C1A07: -2.226,
        C1B03: -4.741,
        C1B09: -8,
        C3B02: -13.243,
      }[id];
      for (const [d, e] of [
        [outside, a - 6.1],
        [a + 6.1, b - 6.1],
        [b + 6.1, wallEnd],
      ]) {
        path(
          poly([loc(d, 0), loc(e, 0), loc(e, 12), loc(d, 12)]),
          honey,
          wax,
          1.5,
        );
      }
      if (id !== 'C1B09')
        line(linepts([loc(outside, 0), loc(outside, 12)]), front, 4);
      const profile = [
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
      mark(
        'pilot-' + id + '-' + l,
        poly(profile.map(([d, h]) => loc(m + d, h))),
        paper,
        ink,
        1.35,
      );
      line(linepts([loc(m, -3), loc(m, 30)]), slate, 1.15, axis);
      if (!small)
        text(
          r(loc(0, 0)[0] + (c3 ? 66 : 32)),
          r(loc(0, 6)[1] + 7),
          l,
          22,
          700,
          brown,
        );
    }
    if (!small)
      text(r(x - sx * 42), r(y + sy * 50 + 8), 'W', 23, 700, pine, 'middle');
  }
  if (!cross) {
    detail(
      'section',
      'Longitudinal section on the web axis',
      'SECTION   /   THROUGH THE WEB',
      c3 ? 'Shorten the tip only' : 'Offset the two pilots',
      c3
        ? 'Keep X at 2250 mm to support risers 09 and 11.'
        : 'The shorter upper pitch preserves riser 19.',
      c3
        ? 'Measure both pilot positions from the new tip.'
        : 'Measure each screw axis from the web end.',
    );
    section(k, 1617, 847, 3.68, 2.64);
    if (c3) {
      line('M1617 881V1078', violet, 2, dashed);
      leader(
        [
          [1698, 1043],
          [1665, 1043],
          [1617, 993],
        ],
        violet,
      );
    }
    const x = c3 ? 1723 : 1712;
    for (const [j, [a, b]] of (c3
      ? [
          ['A   ·   36 mm pitch', 'Pilot at 28 mm'],
          ['B   ·   46 mm pitch', 'Pilot at 33 mm'],
          ['Old tip', '2 mm beyond cut'],
        ]
      : [
          ['A   ·   28 mm', 'Upper screw axis'],
          ['B   ·   33 mm', 'Lower screw axis'],
          ['Ø2 × 14 mm', 'Pilot, including point'],
        ]
    ).entries()) {
      text(x, 874 + j * 93, a, 23, 700, teal);
      text(x, 903 + j * 93, b, 21, 400, sub);
    }
    text(
      1274,
      1152,
      c3
        ? 'Violet dashes mark the old tip. The minimum gap is off axis.'
        : 'Ø3.5 mm clearance bore with a Ø6.2 mm × 90° seat outside.',
      21,
      400,
      sub,
    );
  } else {
    detail(
      'section',
      'Sections through both webs',
      'SECTIONS   /   BOTH WEB AXES',
      'Clear the half-lap',
      'Each screw sits midway between the fingers.',
      'Stations run inward from each original tip.',
    );
    for (const [j, id] of ['C1B03', 'C1B09'].entries()) {
      const x = 1429 + j * 336;
      text(x, 863, 'Web ' + id.slice(3), 23, 700, teal, 'middle');
      section(id, x + 130, 878, 2.26, 1.47, true);
      for (const [n, l] of ['A', 'B'].entries()) {
        const [a, m, b] = study.stations[id][l];
        text(
          x,
          1066 + n * 31,
          l + '    ' + a + '   /   ' + m + '   /   ' + b,
          22,
          700,
          ink,
          'middle',
        );
      }
    }
    text(
      1274,
      1152,
      'First finger   /   Pilot   /   Second finger     ·     Other web omitted',
      21,
      400,
      sub,
    );
  }
  end();
  return finish({
    first: [N[2], N[3], [264, 190, 302][i]],
    second: [N[4], N[5], [228, 190, 216][i]],
    stamp:
      '0' + (i + 1) + '   /   CAD ' + study.source + '   /   DESIGN REVIEW',
  });
}
for (const [i, s] of study.sheets.entries()) {
  const reg = {
    ...s,
    title: 'Maryport · ' + s.heading,
    source: study.source,
    cad_sha256: study.native,
    commit: study.commit,
    excluded: ['E'],
    details: ['plan', 'section'],
    stations_mm: Object.fromEntries(
      s.webs.map((id) => [id, study.stations[id]]),
    ),
  };
  const name = join(output, s.name + '-exploded');
  fs.writeFileSync(name + '.svg', draw(reg, i), { flag: 'wx' });
  fs.writeFileSync(name + '.json', JSON.stringify(reg, null, 2) + '\n', {
    flag: 'wx',
  });
}
