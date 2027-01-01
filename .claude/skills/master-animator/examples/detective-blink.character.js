/* Detective Blink: reusable rig. Origin = between his feet, y is up-negative, about 645 units tall.
 * drawBlink(ctx, t, pose) where pose = {
 *   sx, sy          squash and stretch, anchored at the feet
 *   lean            body rotation (radians)
 *   head {x,y,rot}  offset from the neck; drive with K.follow so the head arrives late
 *   tail {x,y}      hem offset; drive with K.follow so the coat arrives last
 *   handL, handR    [x,y] hand targets in body space (IK solves elbows)
 *   flare           0..1 opens the coat like a parachute
 *   propL, propR    fn(ctx) drawn in that hand, origin at the wrist, unrotated
 *   legs            0 standing .. 1 tucked for a jump
 *   look [x,y]      -1..1, slides the cursor across the face like a pupil
 *   face            {from, to, u}: glyph morph; on: 0..1 cursor brightness } */
(() => {
const COAT = '#dc9b1f', COAT_D = '#b97a12', COAT_L = '#ecb645', INK = '#17130f', CREAM = '#f6ecd4';
const N = 40, line = (p) => K.resample(p, N);
const q = K.smooth([[-34, -22], [-26, -46], [0, -57], [27, -46], [35, -22], [24, 0], [6, 14], [2, 34]], false, 8);
const G = {                                   // main stroke + dot (dot radius 0 hides inside the stroke)
  '|': { p: line([[0, -52], [0, 52]]), d: [0, 50, 0] },
  '/': { p: line([[24, -50], [-24, 50]]), d: [-24, 50, 0] },
  '_': { p: line([[-40, 38], [40, 38]]), d: [0, 38, 0] },
  '!': { p: line([[0, -62], [0, 20]]), d: [0, 56, 14.5] },
  '?': { p: line(q), d: [2, 62, 14.5] },
  '^': { p: line([[-36, 14], [0, -26], [36, 14]]), d: [0, 14, 0] },
};
window.BLINK = { glyphs: Object.keys(G), COAT, INK, CREAM };
const limb = (ctx, sx, sy, hx, hy, dir, back) => { const k = K.ik(sx, sy, hx, hy, 98, 96, dir), ang = Math.atan2(k.hy - k.ey, k.hx - k.ex);
  const sleeve = (w0, w1) => { const pts = K.smooth([[sx, sy], [K.lerp(sx, k.ex, 0.6), K.lerp(sy, k.ey, 0.6)], [k.ex, k.ey], [K.lerp(k.ex, k.hx, 0.5), K.lerp(k.ey, k.hy, 0.5)], [k.hx, k.hy]], false, 5), L = [], R = [];
    pts.forEach(([x, y], i) => { const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)], m = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, w = K.lerp(w0, w1, i / (pts.length - 1)) / 2, nx = -(b[1] - a[1]) / m, ny = (b[0] - a[0]) / m; L.push([x + nx * w, y + ny * w]); R.unshift([x - nx * w, y - ny * w]); }); return [...L, ...R]; };
  ctx.save(); ctx.translate(k.hx, k.hy); ctx.rotate(ang); K.cut(ctx, K.ellipsePts(20, 0, 29, 25, 24), { fill: INK, edgeW: 4, shadow: [4, 7, 0.3], amp: 1, seed: 31 }); K.cut(ctx, K.ellipsePts(16, -24, 13, 10, 16), { fill: INK, edgeW: 0, shadow: null, amp: 0 }); ctx.restore();
  K.cut(ctx, sleeve(72, 70), { fill: back ? COAT_D : COAT, edgeW: 4, shadow: [6, 10, 0.34], seed: 12 });
  ctx.save(); ctx.translate(k.hx, k.hy); ctx.rotate(ang); K.cut(ctx, K.rectPts(-26, -40, 26, 80, 6), { fill: COAT_L, edgeW: 0, shadow: [3, 4, 0.22], seed: 14, amp: 1.2 }); ctx.restore(); };
window.drawFace = (ctx, { face = { from: '|', to: '|', u: 1 }, look = [0, 0], on = 1 }) => { const a = G[face.from], b = G[face.to], u = face.u, p = K.morph(a.p, b.p, u), d = [0, 1, 2].map((i) => K.lerp(a.d[i], b.d[i], u)); ctx.save(); ctx.translate(look[0] * 52, look[1] * 40); ctx.scale(1 - Math.abs(look[0]) * 0.12, 1);
  const main = (c) => K.trace(c, p, false); ctx.globalAlpha = 0.05; ctx.strokeStyle = '#fff'; ctx.lineWidth = 25; ctx.lineCap = ctx.lineJoin = 'round'; main(ctx); ctx.stroke(); ctx.globalAlpha = on;
  K.glow(ctx, main, { width: 26, radius: 62, power: on }); ctx.strokeStyle = '#ffeec2'; ctx.lineWidth = 25; main(ctx); ctx.stroke(); ctx.strokeStyle = '#fffaf0'; ctx.lineWidth = 14; ctx.stroke();
  if (d[2] > 0.3) { ctx.beginPath(); ctx.arc(d[0], d[1], d[2], 0, K.TAU); ctx.fillStyle = '#ffeec2'; ctx.fill(); ctx.beginPath(); ctx.arc(d[0], d[1], d[2] * 0.6, 0, K.TAU); ctx.fillStyle = '#fffaf0'; ctx.fill(); } ctx.restore(); };
window.drawBlink = (ctx, t, P = {}) => { const { sx = 1, sy = 1, lean = 0, head = { x: 0, y: 0, rot: 0 }, tail = { x: 0, y: 0 }, handL = [-150, -215], handR = [150, -215], legs = 0, flare = 0 } = P; ctx.save(); ctx.scale(sx, sy);
  for (const s of [-1, 1]) { const fx = s * K.lerp(56, 40, legs) - tail.x * 0.12, fy = -legs * 34; K.cut(ctx, K.rectPts(fx - 25, -130, 50, 118 + fy, 8), { fill: INK, edgeW: 4, seed: 40 + s, amp: 1 }); ctx.save(); ctx.translate(fx + s * 12, fy - 18); ctx.rotate(s * legs * 0.5); K.cut(ctx, K.smooth([[-44, 16], [-40, -10], [-8, -22], [26, -16], [48, 4], [46, 17]].map(([x, y]) => [x * s, y]), true, 5), { fill: INK, edgeW: 4, seed: 44 + s, amp: 1 }); ctx.restore(); }
  ctx.translate(0, -100); ctx.rotate(lean); ctx.translate(0, 100);
  const h = (x, y, w) => [x * (1 + 0.55 * flare * w * w) + tail.x * w, y - flare * 92 * w * (Math.abs(x) / 186) ** 1.5 + tail.y * w * (0.6 + 0.4 * Math.abs(x) / 180) + 7 * K.noise(x * 0.02 + tail.x * 0.03, 3)];
  const L = K.smooth([[-92, -412], [-124, -372], [-126, -300], [-122, -245], h(-146, -170, 0.45), h(-186, -82, 1)], false, 7), R = K.smooth([[92, -412], [124, -372], [126, -300], [122, -245], h(146, -170, 0.45), h(186, -82, 1)], false, 7).reverse();
  const hem = K.smooth([h(-186, -82, 1), h(-120, -68, 1.06), h(-50, -76, 1.05), h(-6, -64, 1.08), h(60, -76, 1.05), h(125, -66, 1.04), h(186, -82, 1)], false, 6);
  K.cut(ctx, [...L, ...hem, ...R], { fill: COAT, seed: 11, shadow: [10, 16, 0.4], edgeW: 5, amp: 2 });
  ctx.lineCap = 'round'; const seam = K.smooth([[14, -330], [16, -240], h(12, -160, 0.5), h(-4, -70, 1)], false, 6); ctx.strokeStyle = 'rgba(70,38,0,.55)'; ctx.lineWidth = 5; K.trace(ctx, seam, false); ctx.stroke(); ctx.strokeStyle = 'rgba(255,226,150,.5)'; ctx.lineWidth = 2; ctx.save(); ctx.translate(-5, 0); K.trace(ctx, seam, false); ctx.stroke(); ctx.restore();
  for (const s of [-1, 1]) { const c = h(s * 92, -185, 0.4); ctx.save(); ctx.translate(...c); ctx.rotate(s * -0.12); K.cut(ctx, K.rectPts(-34, -14, 68, 30, 5), { fill: COAT_D, edgeW: 0, shadow: [3, 5, 0.3], seed: 21 + s, amp: 1.2 }); ctx.restore(); }
  K.cut(ctx, [[-126, -272], [126, -272], [125, -236], [-125, -236]], { fill: COAT_D, edgeW: 0, shadow: [2, 6, 0.35], seed: 17 }); K.cut(ctx, K.rectPts(-20, -282, 50, 56, 8), { fill: INK, edgeW: 0, shadow: [3, 4, 0.3], amp: 1 }); K.cut(ctx, K.rectPts(-7, -270, 24, 32, 4), { fill: COAT_D, edgeW: 0, shadow: null, amp: 0.6 });
  for (const [x, y] of [[-30, -322], [44, -322], [-30, -205], [44, -205]]) { ctx.beginPath(); ctx.arc(x + 2, y + 3, 9, 0, K.TAU); ctx.fillStyle = 'rgba(50,25,0,.4)'; ctx.fill(); ctx.beginPath(); ctx.arc(x, y, 9, 0, K.TAU); ctx.fillStyle = INK; ctx.fill(); ctx.beginPath(); ctx.arc(x - 2.5, y - 2.5, 2.4, 0, K.TAU); ctx.fillStyle = 'rgba(255,240,210,.7)'; ctx.fill(); }
  for (const s of [-1, 1]) K.cut(ctx, [[s * 14, -300], [s * 88, -352], [s * 70, -372], [s * 100, -392], [s * 60, -424], [s * 10, -420]], { fill: COAT_L, edgeW: 2.5, shadow: [4, 7, 0.32], seed: 25 + s });
  if (P.behindHead) P.behindHead(ctx);
  ctx.save(); ctx.translate(head.x, -408 + head.y); ctx.rotate(head.rot); K.cut(ctx, K.rectPts(-137, -236, 274, 240, 66), { fill: INK, edgeW: 6, seed: 51, shadow: [10, 16, 0.42], fibre: 0.2, amp: 1.6 });
  const g = ctx.createRadialGradient((P.look?.[0] || 0) * 52, -118, 10, 0, -118, 150); g.addColorStop(0, `rgba(255,205,120,${0.2 * (P.on ?? 1)})`); g.addColorStop(1, 'rgba(255,205,120,0)'); ctx.save(); K.trace(ctx, K.rectPts(-135, -234, 270, 236, 64)); ctx.clip(); ctx.fillStyle = g; ctx.fillRect(-140, -240, 280, 250); ctx.translate(0, -118); drawFace(ctx, P); ctx.restore(); ctx.restore();
  for (const s of [-1, 1]) K.cut(ctx, K.smooth([[s * 20, -388], [s * 70, -402], [s * 132, -452 + head.y * 0.3], [s * 146, -416], [s * 122, -368], [s * 62, -352]], true, 5), { fill: COAT, edgeW: 4, shadow: [4, 8, 0.36], seed: 61 + s });
  for (const [s, hand, prop] of [[1, handR, P.propR], [-1, handL, P.propL]]) { if (prop) { const k = K.ik(s * 112, -368, hand[0], hand[1], 98, 96, -s); ctx.save(); ctx.translate(k.hx, k.hy); prop(ctx); ctx.restore(); } limb(ctx, s * 112, -368, hand[0], hand[1], -s); } ctx.restore(); };
})();
