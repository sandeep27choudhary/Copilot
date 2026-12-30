# Kit API

Scenes are plain browser scripts. `K` is global. Everything must be a **pure function of `t`**: no `Math.random()`, `Date.now()`, or counters kept between frames. Frames are rendered out of order by several workers, and several times per frame for motion blur, so hidden state shows up as flicker. Use `K.rng(seed)` and `K.noise`.

## Scene
```js
//@include ../characters/hero.js        (optional, relative to this file)
defineScene({
  width: 1080, height: 1920, fps: 60, duration: 8, background: '#111',
  shutter: 0.5,          // 180-degree film look. 0.25 crisper, 0.8 dreamier
  grain: 0.05, vignette: 0.35,
  cues: [{ t: 1, sfx: 'thud', gain: 1, pan: 0 }],
  async setup(K) {},     // bake textures and backgrounds into K.canvas() once
  draw(ctx, t, K) {},    // in design pixels, whatever the output scale
  post(ctx, t, K) {},    // optional, drawn after blur: UI that must stay razor sharp
});
```
Blur samples are chosen per frame from the actual motion. Override with `samples: n`, `samples: (t) => n` or `--samples n`.

## Curves
| Call | Use |
|---|---|
| `K.track([[t, v, ease], ...])` | Pose to pose. The ease belongs to the key being **arrived at**. `v` = number or array. |
| `K.flow([[t, v], ...])` | Smooth through all keys without stopping: travel, cameras. |
| `K.spring(t - t0, {freq, damp})` | 0 -> 1 with real overshoot. |
| `K.ring(t - t0, {freq, decay})` | 0 -> kick -> 0: wobble, recoil, vibration. |
| `K.follow(fn, {freq, damp})` | A spring chasing `fn(t)`. Create it **once at top level**, never inside `draw`. |
| `K.hop(t, t0, dur, height)` | Ballistic jump height. |
| `K.vel(fn, t)`, `K.stretch(speed)` | Speed, and volume-preserving stretch from it. |
| `K.wiggle(t, freq, amp, seed)` | Organic drift. |
| `K.inv(a, b, t)` | Clamped 0..1 progress. The workhorse: `ease(K.inv(1, 1.4, t))`. |
| `K.ease.*`, `K.bezier(...)` | `in/out/inOut` + `Quad Cubic Quart Quint`, `outExpo`, `outBack`, `inBack`, `snappy`, `whip`. |
| `K.onTwos(t, 12)` | Stepped time. For texture boil only. Primary motion on twos reads as judder. |

## Rigging, shapes, materials
- `K.ik(ax, ay, bx, by, l1, l2, dir)` -> `{ex, ey, hx, hy}` elbow and hand.
- Shapes are point lists: `K.rectPts`, `K.ellipsePts`, `K.smooth(pts, closed)`, `K.torn(pts, amp, seed)`. Draw with `K.trace(ctx, pts, closed)` and then fill or stroke.
- Morph: `K.resample` both shapes to the same count, then `K.morph(a, b, u)`. Drive `u` with a spring.
- `K.cut(ctx, pts, {fill, edge, edgeW, shadow, fibre, amp, seed})`: one piece of cut paper.
- `K.glow(ctx, (c) => K.trace(c, pts, false), {color, width, radius, power})`: emitted light.
- `K.burst(t - t0, {n, speed, angle, drag, gravity, life, seed})`: particle list.
- `K.paperTexture()`: a pattern to fill over any path at low alpha.

## Camera
```js
const cam = K.dolly(shotA, shotB, K.ease.snappy(K.inv(2, 3, t)));     // {x, y, zoom, rot}
Object.assign(cam, K.shake(t, [[2.5, 40]]), { rot: cam.rot });
K.view(ctx, cam, 1, () => { /* world */ });
K.view(ctx, cam, 1.5, () => { /* foreground: positions are multiplied by depth */ });
```
`x, y` is the world point at screen centre. In a layer of depth `d`, draw at `(x*d, y*d)` so it lines up with world point `(x, y)` when that is centred.

## Sound cues
`{t, sfx, gain, pan, pitch, note, dur}`. Available: `whoosh riser` (peak **at** `t`), `thud stamp tack pop tick paper snap brush bass pluck twang bell pad hum`. `note` in Hz is for the pitched ones. Generate rhythm and typing ticks with loops. The mix is levelled to -14 LUFS.

## Performance
Bake anything static and detailed into a canvas in `setup`, plus a half-size copy for wide shots. `ctx.filter = 'blur()'` and `shadowBlur` are far too slow per frame, so bake those too. Skip drawing what is off screen or invisible.

## Traps
- A value that jumps at `t0` (`cos(0)`, an `if` with no ramp) gives a double-exposed frame.
- `scale(1, 0)` leaves a hairline, so return early below 0.03.
- `K.track` keys must be in time order. Repeat a value to hold it.
- The first and last poses must match for a loop: end every track at its starting value.
- Name fonts that exist (`fc-list : family`) and give a fallback.
