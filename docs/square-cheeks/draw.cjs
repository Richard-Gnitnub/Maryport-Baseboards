// Paired plan sections in assembly coordinates. The filled patches are local
// design envelopes only. No manufacturing or replacement CAD is generated.
'use strict';
const fs = require('node:fs'),
  path = require('node:path'),
  crypto = require('node:crypto');
const digest = (b) => crypto.createHash('sha256').update(b).digest('hex');
const raw = fs.readFileSync(path.join(__dirname, 'sections.json'));
if (
  digest(raw) !==
  'a6a41e99c84211a18b0cb2e998b78bf0bf646f59f3dead7387b596fc724af075'
)
  throw Error('Changed end survey');
const model = JSON.parse(raw);
const name = 'C2A-square-cheeks';
const spec = {
  title: 'Maryport · C2A 05D-05 and C2B 06D-01 · Square cheek ends',
  status: 'Design review',
  source: model.cad.slice(0, 8),
  cad_sha256: model.cad,
  commit: model.commit,
  parts: { J: '05D-05', K: '06D-01' },
  details: ['current', 'proposed'],
  excluded: ['E'],
  survey_sha256: digest(raw),
  projection:
    'Plan, positive X right, positive Y up. Both views extend 90 mm back from the 76 mm centre end face. Former outlines cropped at the outer end and 12 mm either side of the seam.',
  scope:
    'Trim both tongues on each cheek and extend the matching former shoulders. The 0.012 mm nominal end gap is below line weight. No tolerance, tool or stock approval.',
  trial_mm: Object.fromEntries(
    Object.entries(model.ends).map(([k, v]) => [k, v.setback]),
  ),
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
  tag,
  label,
  ink,
  sub,
  slate,
  teal,
  light,
  brown,
  front,
  paper,
  finish,
} = require('../drawing-standard/sheet.cjs')(spec, {
  project: 'MARYPORT    /    CURVED PERIMETERS',
  heading: 'Square cheek ends',
  subheadX: 610,
  description:
    'Paired upper and lower plan sections of C2A and C2B. Sloping ends give way to square shoulders 38 and 67 mm behind the existing exposed end. Both matching formers gain stock.',
  scope: 'Design review   /   C2A and C2B',
  caption: 'Matched plans   ·   Viewed from above',
});
const trace = (ps) => 'M' + ps.map(pt).join('L'),
  id = (k) => 'id="' + k + '"',
  dash = 'stroke-dasharray="8 6"';
emit(
  '<defs><pattern id="added" width="11" height="11" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><path d="M0 0V11" stroke="#904714" stroke-width="3.3"/></pattern></defs>',
);
group('guides', 'Two matched plans. Both use ten pixels per millimetre.');
line('M1000 176V1070', light, 2);
line('M60 675H960M1040 675H1940', light, 2);
end();
function dim(left, right, y, txt) {
  line(
    'M' +
      left +
      ' ' +
      (y - 7) +
      'v30M' +
      right +
      ' ' +
      (y - 7) +
      'v30M' +
      left +
      ' ' +
      y +
      'H' +
      right,
    ink,
    1.6,
  );
  for (const [x, k] of [
    [left, 1],
    [right, -1],
  ])
    shape(
      poly([
        [x, y],
        [x + k * 12, y - 4],
        [x + k * 12, y + 4],
      ]),
      ink,
    );
  text((left + right) / 2, y - 15, txt, 23, 700, ink, 'middle');
}
for (const trial of [false, true]) {
  const side = trial ? 'proposed' : 'current',
    x0 = trial ? 1040 : 60,
    edge = x0 + 900;
  group(
    side,
    trial
      ? 'Proposed square stops on both levels'
      : 'Measured angular cheek ends',
  );
  tag(
    x0,
    194,
    trial ? '02    /    PROPOSED' : '01    /    CURRENT',
    trial ? teal : slate,
  );
  text(
    x0,
    242,
    trial ? 'One square stop per pair' : 'Angled ends on both cheeks',
    38,
    700,
    ink,
  );
  for (const [layer, y] of [
    ['Upper', 485],
    ['Lower', 906],
  ]) {
    const upper = layer === 'Upper',
      base = y - 120;
    const a = model.ends['C2A' + layer];
    const d = a.current.map((p) => p[0]),
      span = Math.max(...d) - Math.min(...d);
    text(x0, base - 40, layer + ' plan', 26, 700, ink);
    text(x0, base - 10, 'Z ' + (upper ? '1444' : '1356') + ' mm', 20, 400, sub);
    if (trial) dim(edge - 10 * a.setback, edge, base - 29, a.setback + ' mm');
    else
      dim(
        edge - 10 * Math.max(...d),
        edge - 10 * Math.min(...d),
        base - 29,
        span.toFixed(2) + ' mm',
      );
    for (const [mod, k, sign] of [
      ['C2A', 'J', 1],
      ['C2B', 'K', -1],
    ]) {
      const entry = model.ends[mod + layer],
        key = side + '-' + layer + '-' + k;
      const P = ([s, h]) => [edge - s * 10, y - sign * h * 10];
      const stop = entry.setback;
      const tongue = trial
        ? [
            [stop, 0],
            [stop, 12],
          ]
        : entry.current;
      const notch = trial
        ? [
            [entry.former_setback, 0],
            [entry.former_setback, 12],
          ]
        : entry.mating.map(([s, h]) => [s, Math.min(12, Math.max(0, h))]);
      if (!trial && upper) group(k, mod + ' mating cheek · ' + entry.part);
      shape(
        poly([[90, 0], ...tongue, [90, 12]].map(P)),
        'url(#blue)',
        slate,
        2,
        id('cheek-' + key),
      );
      if (!trial && upper) end();
      shape(
        poly([[0, 0], ...notch, [0, 12]].map(P)),
        'url(#honey)',
        brown,
        2,
        id('former-' + key),
      );
      if (trial) {
        const old = entry.mating.map(([s, h]) => [
          s,
          Math.min(12, Math.max(0, h)),
        ]);
        shape(
          poly([...old, ...notch.toReversed()].map(P)),
          'url(#added)',
          'none',
          0,
          id('gain-' + key),
        );
        line(trace(old.map(P)), brown, 1.6, dash);
        line(
          trace(
            [
              [stop, 12],
              [stop, 0],
            ].map(P),
          ),
          teal,
          4,
          id('square-' + key),
        );
        if (sign === 1)
          line(
            trace(
              [
                [stop + 2.4, 0],
                [stop + 2.4, 2.4],
                [stop, 2.4],
              ].map(P),
            ),
            teal,
            2.5,
          );
      } else line(trace(entry.current.map(P)), front, 4, id('angle-' + key));
      if (trial || !upper)
        text(x0 + 33, y - 60 * sign + 9, mod + '   ·   ' + k, 24, 700, slate);
    }
    line('M' + x0 + ' ' + y + 'H' + edge, ink, 2);
    const note = trial
      ? upper
        ? 'Both upper tongues end at 90°, 38 mm behind the end face.'
        : 'Both lower tongues end at 90°, 67 mm behind the end face.'
      : 'C2A tapers by ' + span.toFixed(2) + ' mm across the 12 mm thickness.';
    text(x0, y + 160, note, 24, 400, sub);
  }
  if (!trial) {
    label(
      'J',
      88,
      393,
      'C2A mating cheek',
      '05D-05',
      [[238, 393]],
      [295, 445],
      slate,
    );
    label(
      'K',
      88,
      513,
      'C2B mating cheek',
      '06D-01',
      [[238, 513]],
      [295, 565],
      slate,
    );
  }
  end();
}
group('edge-key', 'Cheek and former material in plan');
line('M60 1090H1940', light, 2);
for (const [x, color, t] of [
  [60, 'blue', 'Cheek'],
  [280, 'honey', 'Former'],
  [510, 'added', 'Extra former stock'],
]) {
  rect(x, 1121, 43, 23, 'url(#' + color + ')');
  text(x + 58, 1141, t, 23, 700, ink);
}
text(
  1940,
  1141,
  'Cropped at the end face and 12 mm either side of the seam.',
  23,
  400,
  sub,
  'end',
);
end();
const svg = finish({
  first: [
    'Trial',
    'Square the tongues and extend the matching formers. Keep the 76 mm centre faces and outside curves.',
    200,
  ],
  second: [
    'Fit',
    'The nominal 0.012 mm gap is too small to show. Cutter relief, stock and assembly fit still need review.',
    200,
  ],
  stamp: 'CAD   ' + spec.source + '   /   C2',
}).replace('>Exploded view</text>', '>Upper and lower plans</text>');
const out = process.argv[2];
fs.mkdirSync(out);
const write = (ext, b) =>
  fs.writeFileSync(path.join(out, name + ext), b, { flag: 'wx' });
write('.svg', svg);
write(
  '.json',
  JSON.stringify(
    {
      ...spec,
      svg_sha256:
        'db28f491f87aaeb071d3fab5565608e2afbbfa79054297a059c3d402a0249ab4',
      png_sha256:
        'd12d67effd8f381607e245216c618a449d842d668c517ff132088826842e4c6d',
    },
    null,
    2,
  ) + '\n',
);
