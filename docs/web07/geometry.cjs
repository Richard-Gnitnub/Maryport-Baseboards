// Flat drawing overlays only. Never write a CAD body, toolpath or source of acceptance limits.
'use strict';
const study = require('./study.json'),
  profiles = require('./sections.json');
if (profiles.native_sha256 !== study.native) throw Error('CAD identity');
const source = profiles.profiles;
const plus = (p, q) => p.map((n, i) => n + q[i]);
const lerp = (p, q, u) => p.map((n, i) => n + (q[i] - n) * u);
const norm = (u) => Math.hypot(...u);
const dir = (p, q) => {
  let v = q.map((n, i) => n - p[i]);
  return v.map((n) => n / norm(v));
};
const circle = (x, y, r) =>
  Array.from({ length: 40 }, (_, i) => [
    x + r * Math.cos((i * Math.PI) / 20),
    y + r * Math.sin((i * Math.PI) / 20),
  ]);
function roundChain(chain, radius) {
  const out = [chain[0]];
  for (let i = 1; i < chain.length - 1; i++) {
    const p = chain[i],
      a = dir(p, chain[i - 1]),
      b = dir(p, chain[i + 1]);
    const half = Math.acos(a[0] * b[0] + a[1] * b[1]) / 2;
    const dst = radius / Math.tan(half),
      bis = dir([0, 0], plus(a, b));
    const c = plus(
      p,
      bis.map((n) => (radius * n) / Math.sin(half)),
    );
    const u = dir(
        c,
        plus(
          p,
          a.map((n) => n * dst),
        ),
      ),
      v = dir(
        c,
        plus(
          p,
          b.map((n) => n * dst),
        ),
      );
    for (let j = 0; j <= 16; j++)
      out.push(
        plus(
          c,
          dir([0, 0], lerp(u, v, j / 16)).map((n) => n * radius),
        ),
      );
  }
  out.push(chain.at(-1));
  return out;
}
// Common plan for the crossed webs, using the W09 centreline and tip as the origin.
const centre = (key, n, t = 0) =>
  key === 'C1B03' ? [24.565922 - t, n - 13.440344] : [n, t];
function outline(key, layer) {
  const part = source[key][layer],
    p = part.edge;
  let edge = p,
    glue,
    holes = part.holes.slice();
  const a = layer === 'A';
  if (key === 'C1A07') {
    glue = p
      .slice(-1)
      .concat(p.slice(0, p.findIndex(([d, t]) => t === 76) + 1));
  } else if (key === 'C1B09') {
    // Proposed inner boundary stations, measured from the module's web axes.
    // Keep the original exposed edge, the outside of the crop and both front sockets.
    const chain = a
      ? [
          p[60],
          [-4.6, 20.66],
          [12.565922, 58.059656],
          [36.565922, 58.059656],
          [50.33, 28.09],
          [94, 12],
          [94, -12],
          [75.1, -18.96],
          p[298],
        ]
      : [
          p[59],
          [4.4, 43.01],
          [12.565922, 78.059656],
          [36.565922, 78.059656],
          [48.88, 25.27],
          [54.42, 22.4],
          [104, 12],
          [104, -1.7305],
          p[75],
        ];
    edge = p
      .slice(0, a ? 60 : 59)
      .concat(roundChain(chain, 4), p.slice(a ? 299 : 76));
    glue = [p.at(-1), ...p.slice(0, 57)];
  } else if (key === 'C3B02') {
    // A widens to enclose the second socket. The existing B land is already broad.
    if (a)
      edge = roundChain(
        [p[68], [64, 10.31], [64, -12], [-5.885, -25.977], p[8]],
        4,
      ).concat(p.slice(9, 68));
    glue = p.slice(a ? 10 : 6, a ? 67 : 63);
  }
  if (key !== 'C1A07') {
    for (const id of key === 'C1B09' ? [key, 'C1B03'] : [key]) {
      const [f, m, b] = study.stations[id][layer];
      const [x, y] = centre(id, f);
      const first = part.holes.find(
        (h) =>
          Math.hypot(
            ...h.reduce(
              (s, p) => plus(s, [(p[0] - x) / h.length, (p[1] - y) / h.length]),
              [0, 0],
            ),
          ) < 1,
      );
      if (!first) throw Error('First socket ' + id);
      holes.push(
        first.map((p) => plus(p, id === 'C1B03' ? [0, b - f] : [b - f, 0])),
      );
      holes.push(circle(...centre(id, m), 1.75));
    }
  }
  return { edge, glue, holes };
}
function web(key) {
  const p = source[key].face.edge;
  if (key === 'C1A07') return p;
  // Preserve the measured half-lap. Only propose replacement fingers and rebates.
  const st = study.stations[key],
    last = key === 'C1B09' ? 108 : source[key].frame[4];
  const [f, , a] = st.A,
    [, , b] = st.B;
  const mid =
    key === 'C1B03'
      ? p.filter(([d, z]) => d > 6 && d < 21 && z >= 45)
      : key === 'C1B09'
        ? p.filter(([d, z]) => d > 17 && d < 32 && z <= 55).reverse()
        : [];
  const upper = [
    [st.tip, 88],
    ...(key === 'C1B03' ? mid : []),
    [f - 6, 88],
    [f - 6, 100],
    [f + 6, 100],
    [f + 6, 88],
    [a - 6, 88],
    [a - 6, 100],
    [a + 6, 100],
    [a + 6, 88],
    [a + 16.15, 88],
    [a + 16.15, 100],
    [last, 100],
  ];
  const lower = [
    [st.tip, 12],
    ...(key === 'C1B09' ? mid : []),
    [f - 6, 12],
    [f - 6, 0],
    [f + 6, 0],
    [f + 6, 12],
    [b - 6, 12],
    [b - 6, 0],
    [b + 6, 0],
    [b + 6, 12],
  ];
  if (key === 'C3B02' || key === 'C1B09') lower.push([last, 12]);
  else {
    const rear = b + 16.15;
    lower.push([rear, 12], [rear, 0], [last, 0]);
  }
  return upper.concat(lower.reverse());
}
module.exports = { study, source, centre, outline, web, circle, plus, lerp };
