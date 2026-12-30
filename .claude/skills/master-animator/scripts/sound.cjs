/* Synthesised sound design. A cue is {t, sfx, gain?, pan? (-1..1), pitch? (multiplier), note? (Hz), dur?}.
 * Each sound starts exactly at t, except whoosh and riser, which PEAK at t (sound leads picture). */
const SR = 48000, TAU = Math.PI * 2; let seed = 1; const rnd = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 2147483648 - 1; };
const make = (d, f) => Float32Array.from({ length: Math.ceil(d * SR) }, (_, i) => f(i / SR, i));
const bp = () => { let l = 0, b = 0; return (x, fc, q = 1) => { const f = 2 * Math.sin((Math.PI * Math.min(fc, 11000)) / SR); l += f * b; const h = x - l - b / q; b += f * h; return { l, b, h }; }; };
const pluck = (hz, d, bright = 0.5) => { const n = Math.round(SR / hz), z = Float32Array.from({ length: n }, rnd); let p = 0; for (let k = 0; k < 3; k++) for (let i = 1; i < n; i++) z[i] = z[i] * bright + z[i - 1] * (1 - bright); return make(d, (t) => { const y = z[p], q = (p + 1) % n; z[p] = (y * 0.5 + z[q] * 0.5) * 0.9975; p = q; return y * Math.min(1, t * 900) * Math.min(1, (d - t) * 20); }); };
const S = {
  whoosh: ({ dur = 0.5, pitch = 1 }) => { const f = bp(), pk = dur * 0.6; const a = make(dur, (t) => { const e = t < pk ? (t / pk) ** 2.4 : (1 - (t - pk) / (dur - pk)) ** 2; return f(rnd(), (260 + 2300 * e) * pitch, 1.4).b * e * 1.1; }); a.lead = pk; return a; },
  riser: ({ dur = 1.2, pitch = 1 }) => { const f = bp(); let p = 0; const a = make(dur, (t) => { const e = (t / dur) ** 2; p += (TAU * (90 + 380 * e) * pitch) / SR; return (f(rnd(), 400 + 5000 * e, 2).b * 0.5 + Math.sin(p) * 0.18) * e * Math.min(1, (dur - t) * 60); }); a.lead = dur; return a; },
  thud: ({ pitch = 1 }) => { let p = 0; const f = bp(); return make(0.7, (t) => { p += (TAU * (44 + 130 * Math.exp(-t * 34)) * pitch) / SR; return Math.sin(p) * Math.exp(-t * 7) * 1.2 + f(rnd(), 900, 0.8).l * Math.exp(-t * 55) * 1.4; }); },
  stamp: ({ pitch = 1 }) => { let p = 0; const f = bp(), g = bp(); return make(1.1, (t) => { p += (TAU * (38 + 170 * Math.exp(-t * 28)) * pitch) / SR; return Math.tanh(Math.sin(p) * Math.exp(-t * 4.6) * 2) + f(rnd(), 1900, 1).b * Math.exp(-t * 42) * 1.6 + g(rnd(), 420, 1.5).b * Math.exp(-t * 11) * 0.5; }); },
  tack: ({ pitch = 1 }) => { const f = bp(); return make(0.2, (t) => f(rnd(), 2700 * pitch, 5).b * Math.exp(-t * 85) * 1.6 + Math.sin(TAU * 210 * pitch * t) * Math.exp(-t * 50) * 0.7); },
  pop: ({ pitch = 1 }) => { let p = 0; return make(0.16, (t) => { p += (TAU * (320 + 900 * (t / 0.16)) * pitch) / SR; return Math.sin(p) * Math.exp(-t * 30) * Math.min(1, t * 700) * 0.7; }); },
  tick: ({ pitch = 1 }) => { const f = bp(); return make(0.05, (t) => f(rnd(), 3400 * pitch, 3).b * Math.exp(-t * 170) * 0.9 + Math.sin(TAU * 900 * pitch * t) * Math.exp(-t * 210) * 0.25); },
  paper: ({ dur = 0.35, pitch = 1 }) => { const f = bp(); let g = 0; return make(dur, (t, i) => { if (i % 190 === 0) g = Math.abs(rnd()) ** 2.5; return f(rnd(), 4200 * pitch, 0.9).h * g * Math.sin((Math.PI * t) / dur) * 0.6; }); },
  snap: ({ pitch = 1 }) => { const f = bp(); return make(0.14, (t) => f(rnd(), 1750 * pitch, 6).b * (Math.exp(-t * 60) + 0.5 * Math.exp(-Math.abs(t - 0.011) * 500)) * 1.2); },
  brush: () => { const f = bp(); return make(0.2, (t) => f(rnd(), 7200, 0.8).h * Math.exp(-t * 24) * Math.min(1, t * 120) * 0.35); },
  bass: ({ note = 73.4, dur = 0.7 }) => { const a = pluck(note, dur, 0.22); return a.map((x, i) => Math.tanh(x * 2.6 + Math.sin((TAU * note * i) / SR) * 0.55 * Math.exp((-3.2 * i) / SR)) * Math.min(1, (a.length - i) / 2400)); },
  pluck: ({ note = 440, dur = 1.2 }) => pluck(note, dur, 0.7).map((x) => x * 1.1),
  twang: ({ note = 98, dur = 1.6 }) => { const a = pluck(note, dur, 0.85); return a.map((x, i) => { const v = 1 + 0.35 * Math.sin((TAU * 6.5 * i) / SR); return Math.tanh(x * 3 * v) * 0.8; }); },
  bell: ({ note = 880, dur = 1.6 }) => make(dur, (t) => [1, 2.76, 5.4].reduce((s, m, k) => s + (Math.sin(TAU * note * m * t) * Math.exp(-t * (3 + k * 4))) / (k + 1.5), 0) * 0.4 * Math.min(1, (dur - t) * 20)),
  pad: ({ note = 110, dur = 4 }) => make(dur, (t) => [1, 1.189, 1.498, 2.003].reduce((s, m, k) => s + Math.sin(TAU * note * m * t + Math.sin(t * 0.9 + k)) / 4, 0) * 0.35 * Math.min(1, t / 0.6, (dur - t) / 0.8)),
  hum: ({ dur = 2, note = 60 }) => { const f = bp(); return make(dur, (t) => (Math.sin(TAU * note * t) * 0.3 + Math.sin(TAU * note * 2 * t) * 0.12 + f(rnd(), 300, 0.7).l * 0.25) * Math.min(1, t * 8, (dur - t) * 5)); },
};
const DRY = new Set(['bass', 'tick', 'hum']);
exports.sounds = Object.keys(S);
exports.synth = (cues, dur) => { seed = 1; const n = Math.ceil(dur * SR), L = new Float32Array(n), R = new Float32Array(n), send = new Float32Array(n);
  for (const c of cues) { if (!S[c.sfx]) throw new Error(`unknown sfx "${c.sfx}". Available: ${exports.sounds.join(', ')}`); const a = S[c.sfx](c), s0 = Math.round((c.t - (a.lead || 0)) * SR), g = c.gain ?? 1, p = ((c.pan || 0) + 1) * Math.PI / 4, gl = Math.cos(p) * 1.414 * g, gr = Math.sin(p) * 1.414 * g, w = c.wet ?? (DRY.has(c.sfx) ? 0.04 : 0.22);
    for (let i = Math.max(0, -s0); i < a.length && s0 + i < n; i++) { const x = a[i], k = s0 + i; L[k] += x * gl; R[k] += x * gr; send[k] += x * g * w; } }
  const room = (ds) => { const o = new Float32Array(n); for (const d of ds) { const z = new Float32Array(d); let p = 0, lp = 0; for (let i = 0; i < n; i++) { const y = z[p]; lp = y * 0.6 + lp * 0.4; z[p] = send[i] + lp * 0.76; p = (p + 1) % d; o[i] += y / ds.length; } } return o; };
  const a = room([1687, 1931, 2203, 2609]), b = room([1723, 1999, 2281, 2551]); const buf = Buffer.alloc(44 + n * 4); buf.write('RIFF', 0); buf.writeUInt32LE(36 + n * 4, 4); buf.write('WAVEfmt ', 8); buf.writeUInt32LE(16, 16); buf.writeUInt16LE(1, 20); buf.writeUInt16LE(2, 22); buf.writeUInt32LE(SR, 24); buf.writeUInt32LE(SR * 4, 28); buf.writeUInt16LE(4, 32); buf.writeUInt16LE(16, 34); buf.write('data', 36); buf.writeUInt32LE(n * 4, 40);
  for (let i = 0; i < n; i++) { buf.writeInt16LE(Math.round(Math.tanh((L[i] + a[i]) * 0.7) * 32000), 44 + i * 4); buf.writeInt16LE(Math.round(Math.tanh((R[i] + b[i]) * 0.7) * 32000), 46 + i * 4); } return buf; };
