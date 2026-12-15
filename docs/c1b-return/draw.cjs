// Draw a separate sheet using the checked Web 07 renderer and source sections.
'use strict';
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');
const { createHash } = require('node:crypto');

function checked(file, digest) {
  const data = fs.readFileSync(path.join(__dirname, '..', file));
  if (createHash('sha256').update(data).digest('hex') !== digest)
    throw Error('Changed source: ' + file);
  return data;
}

checked(
  'web07/sections.json',
  '60b9453a47a17e6ce7192bdb7c6e728a3f2e2a1e61308775e24eff17848c0b9a',
);
checked(
  'web07/study.json',
  'a980cdc7cea2103c69ccf608e5d820187fb491e2456397a15c5493a7067f20eb',
);
checked(
  'web07/geometry.cjs',
  '19ec0bea86c5017a4c791ace8b68723675c145c749662878c01050ef32ae9e20',
);
const base = require('../web07/geometry.cjs');

function outline(key, layer) {
  const row = base.outline(key, layer);
  if (key !== 'C1B09' || layer !== 'A') return row;
  // d is distance in from Web 09's tip and t is offset from its axis.
  // Carry the straight shoulder to the return measured on 02B-01.
  const d = base.study.stations[key].A[2] + 16;
  const radius = base.study.joint.radius;
  const edge = row.edge;
  const start = edge.findIndex(([x, t]) => x === d && t > 0);
  const [end, land] = base.source[key].A.edge.at(-3);
  const stop = edge.findIndex(([x, t]) => x === end && t === land);
  if (start < 0 || stop <= start || end <= d + radius)
    throw Error('Missing return datum');
  const blend = Array.from({ length: 17 }, (_, j) => {
    const a = (Math.PI * j) / 32;
    return [d + radius * (1 - Math.cos(a)), land + radius * (1 - Math.sin(a))];
  });
  return {
    ...row,
    edge: [...edge.slice(0, start + 1), ...blend, ...edge.slice(stop)],
  };
}
module.exports = { ...base, outline };

if (require.main === module) {
  const dir = process.argv[2];
  if (!dir) throw Error('Supply a fresh output folder');
  const work = fs.mkdtempSync(path.join(os.tmpdir(), 'maryport-return-'));
  try {
    // Stage the unchanged renderer outside the checkout. Its geometry import
    // selects this revision. Neither the earlier record nor its exports change.
    const app = path.join(work, 'web07');
    const standard = path.join(work, 'drawing-standard');
    fs.mkdirSync(app);
    fs.mkdirSync(standard);
    const renderer = path.join(app, 'draw.cjs');
    fs.writeFileSync(
      renderer,
      checked(
        'web07/draw.cjs',
        'c2d537871d77a9df3585bb5b60a6ace0ed16fc71adcb99140faa0a7ebdc6f81d',
      ),
    );
    fs.writeFileSync(
      path.join(standard, 'sheet.cjs'),
      checked(
        'drawing-standard/sheet.cjs',
        '50a240a7a582c5c429b9dbb39174138ee05c53ae06ffec2fdaf89ee971005f9f',
      ),
    );
    fs.writeFileSync(
      path.join(app, 'geometry.cjs'),
      'module.exports = require(' + JSON.stringify(__filename) + ');\n',
    );
    execFileSync(process.execPath, [renderer, work], { timeout: 15000 });
    for (const name of ['01-C1A-07', '03-C3B-02']) {
      const p = name + '-exploded.svg';
      if (
        !fs
          .readFileSync(path.join(work, p))
          .equals(fs.readFileSync(path.join(__dirname, '../web07', p)))
      )
        throw Error('Unexpected change outside sheet 02');
    }
    const src = path.join(work, '02-C1B-03-09-exploded');
    const out = path.join(dir, '02-C1B-03-09-R2-exploded');
    const data = JSON.parse(fs.readFileSync(src + '.json'));
    data.name += '-R2';
    data.revision = 'R2';
    data.change =
      'Retain stock on the upper former beside leader A. Continue the shoulder to the existing return with an R4 blend.';
    data.previous_review = 'f401d39c75ae566380370b84e336d5506bd5e9f8';
    // Open both plan windows enough to see the full R4 and its straight run.
    const drawing = fs.readFileSync(src + '.svg', 'utf8');
    const crop = 'y="377" width="317" height="182"';
    if (drawing.split(crop).length !== 3) throw Error('Plan windows');
    fs.writeFileSync(
      out + '.svg',
      drawing.replaceAll(crop, 'y="377" width="317" height="204"'),
      { flag: 'wx' },
    );
    fs.writeFileSync(out + '.json', JSON.stringify(data, null, 2) + '\n', {
      flag: 'wx',
    });
  } finally {
    fs.rmSync(work, { recursive: true, force: true });
  }
}
