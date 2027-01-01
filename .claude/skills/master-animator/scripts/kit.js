/* master-animator motion kit. Browser-side, zero dependencies, global `K`.
 * Everything is a pure function of time, so any frame can be rendered in any
 * order: that is what allows motion blur, parallel rendering and exact retakes. */
(() => {
const K = {};
const TAU = Math.PI * 2;
K.TAU = TAU;

/* ---------- maths ---------- */
K.clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
K.lerp = (a, b, u) => a + (b - a) * u;
K.inv = (a, b, x) => K.clamp((x - a) / (b - a));
K.remap = (x, a, b, c, d, e = (u) => u) => K.lerp(c, d, e(K.inv(a, b, x)));
K.rng = (seed = 1) => { let s = (seed * 2654435761) >>> 0 || 1; return () => {
  s = (s + 0x6d2b79f5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; };
const hash = (i, s) => { let h = Math.imul(i | 0, 374761393) + Math.imul(s | 0, 668265263);
  h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 2147483648 - 1; };
K.noise = (x, seed = 0) => { const i = Math.floor(x), f = x - i, u = f * f * f * (f * (f * 6 - 15) + 10);
  return K.lerp(hash(i, seed), hash(i + 1, seed), u); };           // smooth, -1..1
K.wiggle = (t, freq, amp, seed = 0) =>
  amp * (K.noise(t * freq, seed) * 0.7 + K.noise(t * freq * 2.1, seed + 9) * 0.3);

/* ---------- easing ---------- */
const E = K.ease = { linear: (u) => u, hold: (u) => (u < 1 ? 0 : 1) };
[['Quad', 2], ['Cubic', 3], ['Quart', 4], ['Quint', 5]].forEach(([n, p]) => {
  E['in' + n] = (u) => u ** p;
  E['out' + n] = (u) => 1 - (1 - u) ** p;
  E['inOut' + n] = (u) => (u < 0.5 ? (2 * u) ** p / 2 : 1 - (2 - 2 * u) ** p / 2);
});
E.inOutSine = (u) => (1 - Math.cos(Math.PI * u)) / 2;
E.outExpo = (u) => (u >= 1 ? 1 : 1 - 2 ** (-10 * u));
E.inExpo = (u) => (u <= 0 ? 0 : 2 ** (10 * u - 10));
E.outBack = (u, s = 1.7) => 1 + (s + 1) * (u - 1) ** 3 + s * (u - 1) ** 2;
E.inBack = (u, s = 1.7) => (s + 1) * u ** 3 - s * u ** 2;
K.bezier = (x1, y1, x2, y2) => { const f = (a, b, s) => 3 * a * s * (1 - s) ** 2 + 3 * b * s * s * (1 - s) + s ** 3;
  return (u) => { if (u <= 0) return 0; if (u >= 1) return 1; let lo = 0, hi = 1, s = u;
    for (let i = 0; i < 24; i++) { f(x1, x2, s) < u ? (lo = s) : (hi = s); s = (lo + hi) / 2; } return f(y1, y2, s); }; };
E.snappy = K.bezier(0.6, 0, 0.1, 1);     // slow out, very long settle: hero moves
E.whip = K.bezier(0.75, 0, 0.2, 1);      // camera whips

/* Step response of a real spring, 0 -> 1. damp < 1 overshoots. */
K.spring = (t, { freq = 2.5, damp = 0.45 } = {}) => { if (t <= 0) return 0; const w = TAU * freq;
  if (damp >= 1) return 1 - (1 + w * t) * Math.exp(-w * t);
  const wd = w * Math.sqrt(1 - damp * damp);
  return 1 - Math.exp(-damp * w * t) * (Math.cos(wd * t) + (damp * w / wd) * Math.sin(wd * t)); };
/* Impulse ring: 0 -> kick -> decays to 0. Wobbles, recoil, vibration. */
K.ring = (t, { freq = 4, decay = 5 } = {}) => (t <= 0 ? 0 : Math.sin(TAU * freq * t) * Math.exp(-decay * t));

/* ---------- animation curves ---------- */
const mixv = (a, b, u) => (Array.isArray(a) ? a.map((x, i) => K.lerp(x, b[i], u)) : K.lerp(a, b, u));
/* Pose-to-pose keys [[time, value, easeArrivingHere], ...]; value = number | array. */
K.track = (keys) => (t) => { if (t <= keys[0][0]) return keys[0][1];
  for (let i = 1; i < keys.length; i++) if (t < keys[i][0]) { const [a, va] = keys[i - 1], [b, vb, e = E.inOutCubic] = keys[i];
    return mixv(va, vb, e((t - a) / (b - a))); }
  return keys[keys.length - 1][1]; };
/* C1 curve through every key without stopping at any of them: cameras, travel. Never overshoots. */
K.flow = (keys) => { const dims = Array.isArray(keys[0][1]) ? keys[0][1].length : 0, n = keys.length;
  const get = (i, d) => (dims ? keys[i][1][d] : keys[i][1]); const M = [];
  for (let d = 0; d < (dims || 1); d++) { const s = [], m = new Array(n).fill(0);
    for (let i = 0; i < n - 1; i++) s.push((get(i + 1, d) - get(i, d)) / (keys[i + 1][0] - keys[i][0]));
    for (let i = 1; i < n - 1; i++) m[i] = s[i - 1] * s[i] <= 0 ? 0 : (2 * s[i - 1] * s[i]) / (s[i - 1] + s[i]);
    M.push(m); }
  return (t) => { t = K.clamp(t, keys[0][0], keys[n - 1][0]); let i = 0; while (i < n - 2 && t >= keys[i + 1][0]) i++;
    const h = keys[i + 1][0] - keys[i][0], u = (t - keys[i][0]) / h, u2 = u * u, u3 = u2 * u;
    const f = (d) => (2 * u3 - 3 * u2 + 1) * get(i, d) + (u3 - 2 * u2 + u) * h * M[d][i] + (3 * u2 - 2 * u3) * get(i + 1, d) + (u3 - u2) * h * M[d][i + 1];
    return dims ? Array.from({ length: dims }, (_, d) => f(d)) : f(0); }; };
/* Secondary motion: a spring that chases fn(t). Baked once, then random access.
 * Use for tails, hair, cloth, ears, antennae, heavy heads and handheld cameras. */
K.follow = (fn, { freq = 2.5, damp = 0.35, from = -1, to = 60 } = {}) => { const dt = 1 / 240, w = TAU * freq; let data = null, dims = 0, n = 0;
  const bake = () => { const x0 = fn(from); dims = Array.isArray(x0) ? x0.length : 0; const D = dims || 1; n = Math.ceil((to - from) / dt) + 2;
    data = new Float32Array(n * D); const x = dims ? [...x0] : [x0], v = new Array(D).fill(0);
    for (let i = 0; i < n; i++) { const g = fn(from + i * dt); for (let d = 0; d < D; d++) { data[i * D + d] = x[d];
      v[d] += (w * w * ((dims ? g[d] : g) - x[d]) - 2 * damp * w * v[d]) * dt; x[d] += v[d] * dt; } } };
  return (t) => { if (!data) { to = Math.min(to, (window.__duration || to) + 0.5); bake(); }
    const p = K.clamp((t - from) / dt, 0, n - 2), i = Math.floor(p), u = p - i, D = dims || 1;
    const f = (d) => K.lerp(data[i * D + d], data[(i + 1) * D + d], u); return dims ? Array.from({ length: dims }, (_, d) => f(d)) : f(0); }; };
K.vel = (fn, t, h = 1 / 120) => { const a = fn(t - h), b = fn(t + h);
  return Array.isArray(a) ? a.map((x, i) => (b[i] - x) / (2 * h)) : (b - a) / (2 * h); };
/* Volume-preserving stretch from speed (units/s): [along, across]. */
K.stretch = (speed, amount = 0.0002, max = 0.45) => { const s = 1 + Math.min(max, Math.abs(speed) * amount); return [s, 1 / s]; };
K.onTwos = (t, fps = 12) => Math.floor(t * fps + 1e-6) / fps;   // stepped time for handmade texture
/* Deterministic hop: height at time t for launch at t0 lasting d seconds. */
K.hop = (t, t0, d, h) => { const u = (t - t0) / d; return u <= 0 || u >= 1 ? 0 : 4 * h * u * (1 - u); };

/* ---------- rigging ---------- */
/* Two-bone IK. Returns the elbow/knee and clamped hand. dir = +1/-1 picks the bend side. */
K.ik = (ax, ay, bx, by, l1, l2, dir = 1) => { let dx = bx - ax, dy = by - ay, d = Math.hypot(dx, dy) || 1e-6; const m = K.clamp(d, Math.abs(l1 - l2) + 1e-3, (l1 + l2) * 0.999);
  dx /= d; dy /= d; const a = (l1 * l1 - l2 * l2 + m * m) / (2 * m), h = Math.sqrt(Math.max(0, l1 * l1 - a * a));
  return { ex: ax + dx * a - dy * h * dir, ey: ay + dy * a + dx * h * dir, hx: ax + dx * m, hy: ay + dy * m }; };

/* ---------- camera ---------- */
/* Zooming between framings feels right only if zoom moves in log space and pan is tied to 1/zoom. */
K.dolly = (a, b, u) => { const zoom = Math.exp(K.lerp(Math.log(a.zoom), Math.log(b.zoom), u));
  const w = Math.abs(Math.log(a.zoom / b.zoom)) < 0.02 ? u : (1 / zoom - 1 / a.zoom) / (1 / b.zoom - 1 / a.zoom);
  return { x: K.lerp(a.x, b.x, w), y: K.lerp(a.y, b.y, w), zoom, rot: K.lerp(a.rot || 0, b.rot || 0, u) }; };
/* depth 1 = subject plane, <1 = background (moves less), >1 = foreground (moves more). */
K.view = (ctx, cam, depth, fn) => { const W = ctx.canvas.width / K.ss, H = ctx.canvas.height / K.ss; ctx.save();
  ctx.translate(W / 2 + (cam.sx || 0) * depth, H / 2 + (cam.sy || 0) * depth); ctx.rotate(cam.rot || 0);
  ctx.scale(cam.zoom, cam.zoom); ctx.translate(-cam.x * depth, -cam.y * depth); fn(ctx); ctx.restore(); };
/* Impact shake: hits = [[time, pixels], ...]. Decays fast, so it reads as weight and not as wobble. */
K.shake = (t, hits, decay = 9) => { let x = 0, y = 0, r = 0; hits.forEach(([h, a], i) => { if (t < h) return; const k = a * Math.exp(-decay * (t - h));
  const on = K.inv(0, 0.025, t - h); x += k * on * K.noise((t - h) * 26 + 0.5, i * 7 + 1); y += k * Math.sin((t - h) * 62); r += k * on * 0.0004 * K.noise((t - h) * 20 + 0.5, i * 7 + 3); }); return { sx: x, sy: y, rot: r }; };

/* ---------- shapes: every shape is a list of [x,y] so it can morph, tear and boil ---------- */
K.canvas = (w, h) => { const c = document.createElement('canvas'); c.width = Math.ceil(w); c.height = Math.ceil(h); return c; };
K.rectPts = (x, y, w, h, r = 0) => { if (!r) return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]; const o = [];
  [[x + w - r, y + r, -90], [x + w - r, y + h - r, 0], [x + r, y + h - r, 90], [x + r, y + r, 180]].forEach(([cx, cy, a]) => {
    for (let i = 0; i <= 8; i++) { const q = ((a + (i * 90) / 8) * Math.PI) / 180; o.push([cx + r * Math.cos(q), cy + r * Math.sin(q)]); } }); return o; };
K.ellipsePts = (x, y, rx, ry = rx, n = 48) => Array.from({ length: n }, (_, i) => [x + rx * Math.cos((i / n) * TAU), y + ry * Math.sin((i / n) * TAU)]);
K.smooth = (p, closed = true, sub = 8) => { const n = p.length, o = [], g = (i) => (closed ? p[(i + n) % n] : p[K.clamp(i, 0, n - 1)]);
  for (let i = 0; i < (closed ? n : n - 1); i++) { const [a, b, c, d] = [g(i - 1), g(i), g(i + 1), g(i + 2)];
    for (let j = 0; j < sub; j++) { const u = j / sub, u2 = u * u, u3 = u2 * u; o.push([0, 1].map((k) => 0.5 * (2 * b[k] + (c[k] - a[k]) * u + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * u2 + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * u3))); } }
  if (!closed) o.push(p[n - 1]); return o; };
K.resample = (p, n, closed = false) => { const q = closed ? [...p, p[0]] : p, L = [0]; for (let i = 1; i < q.length; i++) L.push(L[i - 1] + Math.hypot(q[i][0] - q[i - 1][0], q[i][1] - q[i - 1][1]));
  const T = L[L.length - 1] || 1, o = []; let j = 1; for (let i = 0; i < n; i++) { const s = (T * i) / (closed ? n : n - 1); while (j < q.length - 1 && L[j] < s) j++;
    const u = K.clamp((s - L[j - 1]) / (L[j] - L[j - 1] || 1)); o.push([K.lerp(q[j - 1][0], q[j][0], u), K.lerp(q[j - 1][1], q[j][1], u)]); } return o; };
K.morph = (a, b, u) => a.map((p, i) => [K.lerp(p[0], b[i][0], u), K.lerp(p[1], b[i][1], u)]);   // resample both to the same count first
K.trace = (ctx, p, closed = true) => { ctx.beginPath(); p.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); if (closed) ctx.closePath(); };
/* Rough up an outline so it looks scissored or torn. Noise is tied to edge length, so it never swims. */
K.torn = (p, amp = 2, seed = 0, grain = 12) => { const o = []; let s = 0; for (let i = 0; i < p.length; i++) { const a = p[i], b = p[(i + 1) % p.length], L = Math.hypot(b[0] - a[0], b[1] - a[1]); if (L < 1e-6) continue;
  const n = Math.max(1, Math.round(L / grain)), nx = -(b[1] - a[1]) / L, ny = (b[0] - a[0]) / L; for (let j = 0; j < n; j++) { const u = j / n, k = amp * (K.noise((s + L * u) / grain, seed) + 0.5 * K.noise((s + L * u) / (grain * 5), seed + 5)); o.push([K.lerp(a[0], b[0], u) + nx * k, K.lerp(a[1], b[1], u) + ny * k]); } s += L; } return o; };

/* ---------- materials ---------- */
const tex = {};
K.paperTexture = (name = 'paper') => { if (tex[name]) return tex[name]; const S = 512, c = K.canvas(S, S), g = c.getContext('2d'), r = K.rng(name.length * 77), im = g.createImageData(S, S);
  const oct = [[64, 0.5], [128, 0.3], [256, 0.2]].map(([n, a]) => ({ n, a, v: Float32Array.from({ length: n * n }, () => r() * 2 - 1) }));
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) { let k = (r() * 2 - 1) * 0.35; for (const { n, a, v } of oct) { const fx = (x / S) * n, fy = (y / S) * n, ix = fx | 0, iy = fy | 0, u = fx - ix, w = fy - iy, jx = (ix + 1) % n, jy = (iy + 1) % n;
    k += a * K.lerp(K.lerp(v[iy * n + ix], v[iy * n + jx], u), K.lerp(v[jy * n + ix], v[jy * n + jx], u), w); }
    const q = (y * S + x) * 4; im.data[q] = im.data[q + 1] = im.data[q + 2] = k > 0 ? 255 : 0; im.data[q + 3] = Math.min(255, Math.abs(k) * 110); }
  g.putImageData(im, 0, 0); g.lineCap = 'round';
  for (let i = 0; i < 260; i++) { const x = r() * S, y = r() * S, a = r() * TAU, l = 6 + r() * 26, b = (r() - 0.5) * 16; g.strokeStyle = r() < 0.55 ? `rgba(255,255,255,${0.1 + r() * 0.2})` : `rgba(40,20,0,${0.08 + r() * 0.16})`; g.lineWidth = 0.6 + r();
    for (const ox of [-S, 0, S]) for (const oy of [-S, 0, S]) { if (x + ox < -40 || x + ox > S + 40 || y + oy < -40 || y + oy > S + 40) continue; g.beginPath(); g.moveTo(x + ox, y + oy); g.quadraticCurveTo(x + ox + Math.cos(a) * l * 0.5 - Math.sin(a) * b, y + oy + Math.sin(a) * l * 0.5 + Math.cos(a) * b, x + ox + Math.cos(a) * l, y + oy + Math.sin(a) * l); g.stroke(); } }
  return (tex[name] = c.getContext('2d').createPattern(c, 'repeat')); };
/* One piece of cut paper: contact shadow, exposed core edge, colour, fibre. */
K.cut = (ctx, p, { fill = '#eee', edge = '#f6ecd4', edgeW = 4, shadow = [7, 10, 0.3], fibre = 0.5, amp = 1.6, seed = 1, grain = 12 } = {}) => { K.trace(ctx, amp ? K.torn(p, amp, seed, grain) : p); ctx.lineJoin = 'round';
  if (shadow) for (let i = 3; i >= 1; i--) { ctx.save(); ctx.translate((shadow[0] * i) / 3, (shadow[1] * i) / 3); ctx.fillStyle = `rgba(20,10,4,${shadow[2] / 2.2})`; ctx.fill(); ctx.restore(); }
  if (edgeW) { ctx.strokeStyle = edge; ctx.lineWidth = edgeW * 2; ctx.stroke(); } ctx.fillStyle = fill; ctx.fill();
  if (fibre) { ctx.save(); ctx.globalAlpha *= fibre; ctx.fillStyle = K.paperTexture(); ctx.fill(); ctx.restore(); } };
/* Light that reads as emitted: wide faint strokes under a hot core. */
K.glow = (ctx, draw, { color = '255,190,96', width = 20, radius = 80, power = 1 } = {}) => { ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.lineCap = ctx.lineJoin = 'round';
  const n = 22; for (let i = n; i >= 1; i--) { ctx.strokeStyle = `rgba(${color},${0.024 * power})`; ctx.lineWidth = width + radius * 2 * (i / n) ** 1.5; draw(ctx); ctx.stroke(); } ctx.restore(); };
/* Ballistic burst with air drag. Returns particles {x,y,a,s,k,life} at time t since the burst. */
K.burst = (t, { n = 40, seed = 1, speed = [300, 1200], angle = [0, TAU], drag = 3, gravity = 900, life = [0.6, 1.4] } = {}) => { if (t < 0) return []; const r = K.rng(seed), o = [];
  for (let i = 0; i < n; i++) { const a = K.lerp(angle[0], angle[1], r()), v = K.lerp(speed[0], speed[1], r() ** 1.5), L = K.lerp(life[0], life[1], r()), sp = (r() - 0.5) * 22, s = r(), k = r(); if (t > L) continue;
    const f = (1 - Math.exp(-drag * t)) / drag; o.push({ x: Math.cos(a) * v * f, y: Math.sin(a) * v * f + (gravity / drag) * (t - f), a: sp * f * 2 + k * 6, s, k, life: t / L }); } return o; };

/* ---------- frame pipeline ---------- */
K.ss = 1;
let S = null, main, acc, grain, probe;
/* Spend blur samples where there is motion: compare the two ends of the shutter on a thumbnail. */
const autoSamples = (t, fps) => { const k = 90 / S.width, w = 90, h = Math.round(S.height * k), keep = K.ss; probe = probe || K.canvas(w, h); const g = probe.getContext('2d', { willReadFrequently: true }); K.ss = k;
  const shot = (q) => { g.setTransform(k, 0, 0, k, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = 'source-over'; g.fillStyle = S.background || '#000'; g.fillRect(0, 0, S.width, S.height); g.save(); S.draw(g, Math.max(0, q), K); g.restore(); return g.getImageData(0, 0, w, h).data; };
  const a = shot(t - S.shutter / fps / 2), b = shot(t + S.shutter / fps / 2), hist = new Uint32Array(256); K.ss = keep; for (let i = 1; i < a.length; i += 4) hist[Math.abs(a[i] - b[i])]++;
  let n = 0, d = 255; const top = w * h * 0.004; while (d > 0 && (n += hist[d]) < top) d--; return d < 2 ? 2 : Math.min(14, 3 + Math.round(d / 12)); };   // a 12 px smear needs about 10 samples, a 3 px drift only 4
window.defineScene = (s) => { S = window.__scene = { width: 1080, height: 1920, fps: 60, shutter: 0.5, samples: 'auto', grain: 0.05, vignette: 0.35, cues: [], cuts: [], ...s }; window.__duration = S.duration; };
window.__setup = async (scale) => { K.ss = scale; const w = Math.round(S.width * scale), h = Math.round(S.height * scale); main = K.canvas(w, h); acc = K.canvas(w, h);
  await document.fonts.ready; if (S.setup) await S.setup(K); const c = K.canvas(256, 256), g = c.getContext('2d'), im = g.createImageData(256, 256), r = K.rng(5);
  for (let i = 0; i < im.data.length; i += 4) { const v = r() + r() + r() - 1.5; im.data[i] = im.data[i + 1] = im.data[i + 2] = v > 0 ? 255 : 0; im.data[i + 3] = Math.min(255, Math.abs(v) * 170); } g.putImageData(im, 0, 0); grain = c; };
window.__frame = async (i, { samples, fps, quality = 0.95, raw = false }) => { const m = main.getContext('2d'), a = acc.getContext('2d'), base = i / fps, want = samples ?? (typeof S.samples === 'function' ? S.samples(base) : S.samples), n = want === 'auto' ? autoSamples(base, fps) : Math.max(1, want);
  for (let s = 0; s < n; s++) { const t = base + (n > 1 ? ((s + 0.5) / n - 0.5) * (S.shutter / fps) : 0); m.setTransform(K.ss, 0, 0, K.ss, 0, 0); m.globalAlpha = 1; m.globalCompositeOperation = 'source-over'; m.fillStyle = S.background || '#000'; m.fillRect(0, 0, S.width, S.height);
    m.save(); S.draw(m, Math.max(0, t), K); m.restore(); a.setTransform(1, 0, 0, 1, 0, 0); a.globalAlpha = 1 / (s + 1); a.drawImage(main, 0, 0); }   // running mean = true shutter integration
  a.globalAlpha = 1; a.setTransform(K.ss, 0, 0, K.ss, 0, 0);
  if (!raw) { if (S.post) { a.save(); S.post(a, base, K); a.restore(); }
    if (S.vignette) { const g = a.createRadialGradient(S.width / 2, S.height * 0.48, S.width * 0.45, S.width / 2, S.height / 2, S.height * 0.68); g.addColorStop(0, 'rgba(12,6,2,0)'); g.addColorStop(1, `rgba(12,6,2,${S.vignette})`); a.fillStyle = g; a.fillRect(0, 0, S.width, S.height); }
    if (S.grain) { const f = Math.floor(base * 24), r = K.rng(f + 1); a.save(); a.globalAlpha = S.grain; const ox = r() * 256, oy = r() * 256; a.translate(-ox, -oy); a.fillStyle = a.createPattern(grain, 'repeat'); a.fillRect(ox, oy, S.width, S.height); a.restore(); } }
  const b = await new Promise((ok) => acc.toBlob(ok, 'image/jpeg', quality)), u = new Uint8Array(await b.arrayBuffer()); let o = ''; for (let j = 0; j < u.length; j += 32768) o += String.fromCharCode.apply(null, u.subarray(j, j + 32768)); return btoa(o); };
window.K = K;
})();
