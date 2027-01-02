---
name: blendshot
description: Make 3D videos, animated titles, product shots, logo reveals and motion graphics with real Blender rendering from a short YAML file. Use when the user wants a video, animation or 3D render made from a description.
---

Write one YAML film file, then run commands from the `blendshot/` folder with `uv run blendshot`.

1. `check film.yaml`: instant validation.
2. `sheet film.yaml`: one small image of every shot, plus framing warnings as text. Fix warnings first, then look at the image once. Use `--shot NAME` after editing one shot.
3. `render film.yaml`: draft. Use `-q good` or `-q final` once the user likes it. Unchanged shots are reused. Long renders: run in the background.

Do not read the tool's source or `.blendshot/blender.log` unless a command fails.

## Format

Units are metres, seconds, degrees. Z is up; the default camera looks along +Y. Everything except `things` is optional.

```yaml
size: 1280x720        # 1080x1920 for vertical
fps: 24
look: studio          # studio white day sunset night neon
audio: music.mp3
font: brand.ttf
shots:
- name: intro
  time: 3
  look: neon          # overrides the film
  floor: black glossy # or false
  fade: 0.3           # from/to black
  camera: {view: low, orbit: 30, push: 0.2}
  things:
  - {text: HELLO, mat: white glossy, at: [0, 0, 1], size: 1.5, letters: true, in: rise}
  - {name: gem, ball: gold, at: [2, 0], in: pop, wait: 0.5}
```

**Shapes** (about 1 unit at `size: 1`): `box ball cylinder cone ring disc` take a material: `{box: red glossy}`. `text: words`, `image: a.png`, `model: a.glb` (also .gltf .obj). `mat:` colours text and models.  Quote text that contains punctuation or is a number: `{text: "WHY?"}`.

**Materials**: `<colour> <finish>`. Colours: names or quoted `"#ff8800"`; gold silver copper chrome are metals. Finishes: matte glossy metal brushed glass glow car marble wood. `cyan glow 6` sets brightness (default 2; high values turn white). A list cycles through copies.

**Placement**: `at: [x, y]` rests on the floor; `at: [x, y, z]` sets the centre. `size: n` or `[x, y, z]`. `rot: n` (about Z) or `[x, y, z]`. A ring lies flat; `rot: [90, 0, 0]` faces it to camera.

**Copies** (one of): `row: 5`, `grid: [x, y, layers]` (spacing `gap`), `ring_of: 8` (`radius`), `scatter: 40` (`area: [w, d]`, `seed`).

**Motion**: `in`/`out`: pop rise drop left right near. `wait` delays; `each` staggers copies or letters. `spin: 360` over the shot. `float: 0.1` bobs. `keys: {0: {at: [0,0,1]}, 2: {at: [3,0,1], rot: 90, size: 2}}` animates by hand.

**Physics**: `physics: fall` or `solid`; the floor is already solid.

**Camera**: frames everything automatically. `view`: front hero low high side top. `on: name` frames one thing, `zoom: 1.3` is tighter, `orbit` in degrees, `push: 0.3` moves in (negative pulls back), `lens`, `follow: name`, `focus: name` with `blur: 2` (lower is blurrier). By hand: `from`, `to`, `aim`, `aim_to`.

**Anything else in Blender**: `python: extra.py` on a shot runs with `scene`, `frames`, `fps` after the shot is built. `blend film.yaml` saves .blend files for editing by hand.

## Good results

- 2 to 4 seconds per shot, one idea each, and always some camera movement.
- Two or three colours. Contrast finishes: metal or glass against matte.
- Text must read: use light matte, glossy or glow on dark looks. Chrome and metal go dark in neon and night.
- Text: under about 12 characters a line at `view: front` or `low`, with orbit under 40.
