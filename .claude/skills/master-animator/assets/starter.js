/* Starter: a complete tiny film in 5 s. Copy it, then replace everything but the structure.
 * Idea: the viewer watches a drop fall, then realises it was the seed of a sunrise.
 * It shows the core pattern: anticipate -> accelerate -> contact -> overshoot -> settle -> reveal -> loop. */
(() => {
const E = K.ease, NIGHT = '#0d1b2a', DEEP = '#13293d', SUN = '#ff8a3d', PALE = '#ffe3c2', HIT = 1.5, D = 5, CX = 540, SEA = 1120;

/* performance curves live at top level, so they are easy to find and retime */
const hang = K.track([[0, 0], [0.5, 0], [0.85, -46, E.inOutCubic], [1.0, -50, E.linear]]);       // anticipation: up before down
const fall = (t) => (t < 1 ? 380 + hang(t) : K.lerp(330, SEA, K.inv(1, HIT, t) ** 2.2));            // accelerates, no ease-out
const day = K.track([[HIT + 0.3, 0], [3.1, 1, E.inOutCubic], [4.2, 1], [D, 0, E.inOutCubic]]);
const sunY = (t) => K.lerp(SEA + 330, SEA - 300, K.spring(t - HIT - 0.15, { freq: 0.75, damp: 0.5 })) + 1010 * E.inCubic(K.inv(4.05, 4.85, t));
const surface = (x, t) => { const k = t - HIT, d = Math.abs(x - CX); let y = 7 * Math.sin(x * 0.011 + (t * K.TAU) / 2.5) ; const w = k - d / 900;
  if (w > 0) y += -88 * Math.sin(w * 15) * Math.exp(-w * 3.4) * Math.exp(-d / 620) * K.inv(0, 0.06, w) * (1 - K.inv(4, 4.8, t)); return SEA + y; };
let stars;

defineScene({ width: 1080, height: 1920, fps: 60, duration: D, background: NIGHT, vignette: 0.4,
  cues: [{ t: 0, sfx: 'pad', note: 110, dur: 5, gain: 0.7 }, { t: 0.9, sfx: 'pop', pitch: 0.7, gain: 0.4 }, { t: HIT, sfx: 'whoosh', dur: 0.5, gain: 0.5, pitch: 1.4 }, { t: HIT, sfx: 'thud', gain: 0.9, pitch: 1.3 }, { t: HIT + 0.01, sfx: 'pop', pitch: 1.6, gain: 0.7 },
    ...[440, 554, 659, 880, 1108].map((note, i) => ({ t: 1.9 + i * 0.16, sfx: 'bell', note, gain: 0.4, pan: (i - 2) / 4 })), { t: 4.5, sfx: 'whoosh', dur: 0.8, gain: 0.4, pitch: 0.7 }],
  setup() { const r = K.rng(3); stars = Array.from({ length: 90 }, () => [r() * 1080, r() * 1000, 1 + r() * 2.6, r() * 9]); },
  draw(ctx, t) { const u = day(t), y = fall(t), v = t > 1 && t < HIT ? K.vel(fall, Math.min(t, HIT - 0.01)) : 0;
    const cam = { x: 540, y: 960, zoom: 1 + 0.035 * Math.sin(Math.PI * t / D) ** 2, rot: 0, ...K.shake(t, [[HIT, 13]]) };
    K.view(ctx, cam, 1, () => {
      const sky = ctx.createLinearGradient(0, 0, 0, SEA); const mix = (a, b) => `rgb(${a.map((c, i) => Math.round(K.lerp(c, b[i], u))).join()})`; sky.addColorStop(0, mix([13, 27, 42], [38, 48, 92])); sky.addColorStop(1, mix([20, 42, 62], [255, 158, 92])); ctx.fillStyle = sky; ctx.fillRect(-100, -100, 1280, 2120);
      for (const [x, sy, s, p] of stars) { ctx.globalAlpha = (1 - u) * (0.45 + 0.35 * Math.sin(t * K.TAU / 2.5 + p)); ctx.fillStyle = PALE; ctx.beginPath(); ctx.arc(x, sy, s, 0, K.TAU); ctx.fill(); } ctx.globalAlpha = 1;
      const sy = sunY(t), g = ctx.createRadialGradient(CX, sy, 120, CX, sy, 760); g.addColorStop(0, `rgba(255,190,110,${0.62 * u})`); g.addColorStop(1, 'rgba(255,170,90,0)'); ctx.fillStyle = g; ctx.fillRect(-100, -100, 1280, 2120);
      if (t > HIT) { ctx.fillStyle = SUN; ctx.beginPath(); ctx.arc(CX, sy, 215, 0, K.TAU); ctx.fill(); ctx.fillStyle = PALE; ctx.beginPath(); ctx.arc(CX, sy, 215 * 0.8, 0, K.TAU); ctx.fill(); }
      for (let k = 0; k < 4; k++) { ctx.beginPath(); ctx.moveTo(-100, 2100); for (let x = -100; x <= 1180; x += 10) ctx.lineTo(x, surface(x, t - k * 0.07) + k * k * 46 + k * 30); ctx.lineTo(1180, 2100); ctx.closePath(); ctx.fillStyle = [`rgb(${K.lerp(27, 214, u) | 0},${K.lerp(73, 98, u) | 0},${K.lerp(101, 84, u) | 0})`, `rgb(${K.lerp(23, 142, u) | 0},${K.lerp(58, 66, u) | 0},${K.lerp(82, 88, u) | 0})`, `rgb(${K.lerp(19, 84, u) | 0},${K.lerp(41, 48, u) | 0},${K.lerp(61, 84, u) | 0})`, DEEP][k]; ctx.fill(); }
      if (t < HIT || t > 4.6) { const back = K.spring(t - 4.6, { freq: 3.2, damp: 0.6 }), s = t < HIT ? 1 : back, [a, b] = K.stretch(v, 0.00016, 0.5), wob = t < 1 ? 0.03 * Math.sin(t * K.TAU) : 0, dy = t < HIT ? y : 380; ctx.save(); ctx.translate(CX, dy); ctx.scale(s * (b + wob), s * (a - wob)); K.trace(ctx, K.smooth([[0, -78], [22, -34], [46, 12], [30, 48], [0, 58], [-30, 48], [-46, 12], [-22, -34]], true, 8)); ctx.fillStyle = SUN; ctx.fill(); ctx.beginPath(); ctx.ellipse(-15, 14, 8, 15, 0.5, 0, K.TAU); ctx.fillStyle = PALE; ctx.fill(); ctx.restore(); }
      for (const p of K.burst(t - HIT, { n: 34, seed: 4, speed: [280, 1250], angle: [-2.5, -0.64], drag: 1.3, gravity: 2300, life: [0.5, 1.1] })) { if (p.y > 30) continue; ctx.beginPath(); ctx.arc(CX + p.x, SEA + p.y, (3 + p.s * 13) * (1 - p.life * 0.6), 0, K.TAU); ctx.fillStyle = p.k > 0.4 ? SUN : PALE; ctx.fill(); } }); } });
})();
