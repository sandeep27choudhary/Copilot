# Blendshot

Describe a video in a short YAML file; real Blender renders it. No Blender window, no manual work.

```yaml
shots:
- time: 3
  look: neon
  camera: {view: low, orbit: 30}
  things:
  - {text: HELLO, mat: white glossy, letters: true, in: rise}
```

## Setup

You need [uv](https://docs.astral.sh/uv/). It fetches Python 3.13 and Blender (about 430 MB) the first time.

```sh
cd blendshot
uv run blendshot sheet examples/launch.yaml      # quick preview image
uv run blendshot render examples/launch.yaml     # draft video
uv run blendshot render examples/launch.yaml -q final
```

With Claude Code, open this repository and ask for a video. The skill in
`.claude/skills/blendshot/SKILL.md` teaches Claude the whole format.

## Why it uses few tokens

- Claude writes what is in the shot. Lighting, materials, framing and easing have good defaults.
- `check` finds mistakes without starting Blender and suggests the right spelling.
- Framing problems are reported as text, so Claude does not need an image to find them.
- `sheet` shows the whole film in one small image.
- Blender's own log goes to `.blendshot/blender.log` instead of the conversation.
- Editing one shot re-renders only that shot. Interrupted renders resume.

## Commands

| Command | Result |
| --- | --- |
| `check film.yaml` | validate instantly |
| `sheet film.yaml` | contact sheet of every shot |
| `still film.yaml --shot NAME -t 1.5` | one frame |
| `render film.yaml -q draft\|good\|final` | MP4 |
| `blend film.yaml` | `.blend` files to open and edit in Blender |

The default engine is Cycles (path tracing). It uses a supported GPU if there is one, otherwise the CPU.
`--engine eevee` is faster but needs a GPU or display.

Time per frame on a 4-core cloud CPU, measured on the 1280x720 `product` example: about 2.4 s for
`draft` (half size) and 15 s for `good`. `final` is slower still, so use a GPU for long films.

`python:` in a shot runs that script with full access, so only render film files you trust.

Delete the `.blendshot` folder beside a film file to clear its cache.
Run the tests with `uv run pytest -n 3`.
