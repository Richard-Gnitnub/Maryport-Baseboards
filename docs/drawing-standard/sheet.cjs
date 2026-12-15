// Editable technical review sheet. Supply trusted local geometry and a part register.
'use strict';
const escape = (s) =>
  String(s)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;');
module.exports = function sheet(
  register,
  { description, project, heading, scope, caption, subheadX = 552 },
) {
  const out = [],
    emit = (x) => out.push(x),
    r = (n) => Math.round(n * 10) / 10,
    pt = (p) => p.map(r).join(','),
    poly = (pts) => 'M' + pts.map(pt).join('L') + 'Z';
  const path = (d, fill = 'none', stroke = 'none', w = 1, more = '') =>
    emit(
      '<path d="' +
        d +
        '" fill="' +
        fill +
        '" stroke="' +
        stroke +
        '" stroke-width="' +
        w +
        '" ' +
        more +
        '/>',
    );
  const line = (d, stroke = '#53707b', w = 2, opt = '') =>
    path(d, 'none', stroke, w, opt);
  const rect = (x, y, w, h, f, rad = 0) =>
    emit(
      '<rect x="' +
        x +
        '" y="' +
        y +
        '" width="' +
        w +
        '" height="' +
        h +
        '" fill="' +
        f +
        '" rx="' +
        rad +
        '"/>',
    );
  const text = (
    x,
    y,
    t,
    s = 24,
    weight = 400,
    c = '#193743',
    a = 'start',
    extra = '',
  ) =>
    emit(
      '<text x="' +
        x +
        '" y="' +
        y +
        '" font-size="' +
        s +
        '" font-weight="' +
        weight +
        '" fill="' +
        c +
        '" text-anchor="' +
        a +
        '" ' +
        extra +
        '>' +
        escape(t) +
        '</text>',
    );
  const dots = (x, y, r, f, s = 'none', w = 1) =>
    emit(
      '<circle cx="' +
        x +
        '" cy="' +
        y +
        '" r="' +
        r +
        '" fill="' +
        f +
        '" stroke="' +
        s +
        '" stroke-width="' +
        w +
        '"/>',
    );
  const group = (id, label) =>
      emit('<g id="' + id + '"><title>' + escape(label) + '</title>'),
    end = () => emit('</g>');
  const ink = '#173844',
    sub = '#455f6a',
    gold = '#edc27e',
    brown = '#ab5c1a',
    teal = '#107765',
    sea = '#89cbbf',
    slate = '#506b86',
    mist = '#ced9e6',
    violet = '#594a91',
    front = '#d5722b',
    paper = '#fffefa',
    light = '#d0dcd9';
  const tag = (x, y, t, c = teal) =>
    text(x, y, t, 18, 700, c, 'start', 'letter-spacing="2.2"');
  const grad = (id, a, b) =>
    emit(
      '<linearGradient id="' +
        id +
        '" x1="0" y1="0" x2=".65" y2="1"><stop stop-color="' +
        a +
        '"/><stop offset="1" stop-color="' +
        b +
        '"/></linearGradient>',
    );
  emit(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2000 1300" width="2000" height="1300" font-family="Liberation Sans, Arial, sans-serif" stroke-linejoin="round" stroke-linecap="round" role="img" aria-labelledby="name desc">',
  );
  emit(
    '<title id="name">' +
      escape(register.title) +
      '</title><desc id="desc">' +
      escape(description) +
      '</desc><defs>',
  );
  grad('honey', '#fbe6bc', '#eac181');
  grad('honeyCut', '#d7a05d', '#bd7b39');
  grad('jade', '#b0e3d7', '#6fbdaf');
  grad('jadeCut', '#509888', '#247066');
  grad('blue', '#e3ebf3', '#b8c8da');
  grad('blueCut', '#a9bed2', '#758faa');
  emit(
    '<pattern id="hatch" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><path d="M0 0V12" stroke="#154b49" stroke-opacity=".19" stroke-width="2"/></pattern></defs>',
  );
  rect(0, 0, 2000, 1300, paper);
  rect(0, 0, 2000, 10, teal);

  tag(60, 55, project);
  text(58, 118, heading, 54, 700, ink);
  text(subheadX, 114, 'Exploded view', 32, 400, sub);
  text(1940, 62, scope, 25, 700, ink, 'end');
  text(1940, 104, caption + '   ·   Not to scale', 22, 400, sub, 'end');
  line('M60 148H1940', light);
  const leader = (a, col = ink) => {
    const d = 'M' + a.map(pt).join('L');
    line(d, paper, 5);
    line(d, col, 1.85);
    dots(...a.at(-1).map(r), 4.8, col, paper, 1.6);
  };
  function label(key, x, y, t, part, bend, point, color, right = false) {
    if (!register.parts[key] || register.parts[key] !== part.split(' · ')[0])
      throw Error('Unknown part ' + key);
    group('key-' + key, t + ' · ' + part);
    const start = [x + (right ? -30 : 30), y];
    leader([start, ...bend, point], color);
    dots(x, y, 23, color);
    text(x, y + 8, key, 25, 700, '#fff', 'middle');
    text(x - 22, y + 53, t, 23, 700);
    text(x - 22, y + 81, part, 20, 400, sub);
    end();
  }

  function detail(key, title, tagline, headline, first, second) {
    const n = register.details.indexOf(key);
    if (n < 0 || n > 1) throw Error('Unknown detail ' + key);
    if (n === 0) line('M1230 181V1162', light, 1.8);
    else line('M1274 633H1936', light, 1.8);
    const delta = n === 0 ? 0 : 492;
    group(key, title);
    tag(1274, n === 0 ? 201 : 690, '0' + (n + 1) + '     /     ' + tagline);
    text(1273, 247 + delta, headline, 37, 700);
    text(1274, 288 + delta + n, first, 25, 400, sub);
    text(1274, 322 + delta + n, second, 25, 400, sub);
  }
  function finish({ first, second, stamp }) {
    line('M60 1184H1940', light, 2);
    text(60, 1234, first[0], 26, 700, teal);
    text(first[2], 1234, first[1], 25, 400, ink);
    text(60, 1274, second[0], 23, 700, slate);
    text(second[2], 1274, second[1], 22, 400, sub);
    text(1940, 1254, stamp, 18, 700, sub, 'end', 'letter-spacing="1.8"');
    emit('</svg>');
    return out.join('\n');
  }
  return {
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
  };
};
