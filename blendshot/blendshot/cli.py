"""blendshot check | sheet | still | render | blend"""
import argparse
import contextlib
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .spec import SpecError, load

# percent of full size, samples, motion blur
QUALITY = {"draft": (50, 12, False), "good": (100, 32, False), "final": (100, 192, True)}


def ffmpeg(*args):
    exe = shutil.which("ffmpeg")
    if not exe:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
    done = subprocess.run([exe, "-y", "-v", "error", *map(str, args)], capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"ffmpeg failed: {done.stderr.strip()[-600:]}")


@contextlib.contextmanager
def quiet(log):
    """Blender prints hundreds of lines per render. Send them to a log, not to the reader."""
    log.parent.mkdir(parents=True, exist_ok=True)
    sys.stdout.flush()
    sys.stderr.flush()
    saved = os.dup(1), os.dup(2)
    with open(log, "ab") as f:
        os.dup2(f.fileno(), 1)
        os.dup2(f.fileno(), 2)
        try:
            yield
        finally:
            sys.stdout.flush()
            sys.stderr.flush()
            os.dup2(saved[0], 1)
            os.dup2(saved[1], 2)
            os.close(saved[0])
            os.close(saved[1])


def configure(scene, percent, samples, blur, engine):
    import bpy
    render = scene.render
    render.resolution_percentage = percent
    render.image_settings.file_format = "PNG"
    if engine == "eevee":
        render.engine = "BLENDER_EEVEE"
        scene.eevee.taa_render_samples = samples
        scene.eevee.use_raytracing = True
    else:
        bpy.ops.preferences.addon_enable(module="cycles")
        render.engine = "CYCLES"
        cycles = scene.cycles
        cycles.samples, cycles.use_denoising = samples, True
        # Stop sampling a pixel once it is clean enough; the denoiser does the rest.
        final = samples > 32
        cycles.use_adaptive_sampling = True
        cycles.adaptive_min_samples = 16 if final else max(4, samples // 5)
        cycles.adaptive_threshold = 0.02 if final else 0.1 if samples == 32 else 0.2
        cycles.denoising_quality = "FAST" if samples < 32 else "HIGH"
        cycles.max_bounces, cycles.diffuse_bounces, cycles.glossy_bounces = (8, 2, 4) if final else (6, 1, 2)
        cycles.caustics_reflective = cycles.caustics_refractive = False
        cycles.sample_clamp_indirect = 5
        render.use_persistent_data = True
        cycles.device = "GPU" if use_gpu() else "CPU"
    render.use_motion_blur = blur
    render.motion_blur_shutter = 0.4


def use_gpu():
    import bpy
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
        except Exception:
            continue
        gpus = [d for d in prefs.devices if d.type == kind]
        if gpus:
            for d in prefs.devices:
                d.use = d.type == kind
            return True
    return False


def render_frame(scene, frame, path):
    import bpy
    scene.frame_set(frame)
    partial = path.with_name("partial-" + path.name)
    scene.render.filepath = str(partial)
    bpy.ops.render.render(write_still=True)
    os.replace(partial, path)  # an interrupted render never leaves a broken frame behind


def shot_key(film, shot, base, settings):
    digest = hashlib.sha256()
    top = {k: v for k, v in film.items() if k not in ("shots", "audio")}
    # `fade` is applied when encoding, but the encoded shot is what gets cached.
    digest.update(json.dumps([top, shot, settings], sort_keys=True, default=str).encode())
    files = [film.get("font"), shot.get("python")]
    for t in shot.get("things") or []:
        files += [t.get("font"), t.get("image"), t.get("model")]
    for f in filter(None, files):
        digest.update((base / f).read_bytes())
    for source in ("build.py", "cli.py", "spec.py"):
        digest.update((Path(__file__).parent / source).read_bytes())
    return digest.hexdigest()[:16]


def pick(film, name):
    if name is None:
        return film["shots"]
    found = [s for s in film["shots"] if s["name"] == name]
    if not found:
        raise SpecError(f"no shot named '{name}'; shots: {', '.join(s['name'] for s in film['shots'])}")
    return found


def cmd_check(film, args, base, work):
    total = sum(s["time"] for s in film["shots"])
    print(f"ok: {len(film['shots'])} shots, {total:g}s, {film['size']} at {film['fps']} fps")


def cmd_sheet(film, args, base, work):
    """A few tiny frames per shot, tiled into one image."""
    shots = pick(film, args.shot)
    width, height = map(int, film["size"].split("x"))
    percent = max(1, round(100 * 400 / max(width, height)))
    notes = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp, n = Path(tmp), 0
        for shot in shots:
            with quiet(work / "blender.log"):
                from .build import Shot
                built = Shot(film, shot, base)
                notes += built.warnings()
                configure(built.scene, percent, 10, False, args.engine)
                for i in range(args.frames):
                    at = (i + 1) / (args.frames + 1) if args.frames > 1 else 0.6
                    render_frame(built.scene, 1 + round(at * (built.frames - 1)), tmp / f"{n:04d}.png")
                    n += 1
        out = Path(args.out or f"{Path(args.film).stem}.sheet.png")
        ffmpeg("-i", tmp / "%04d.png", "-vf", f"tile={args.frames}x{len(shots)}:padding=4", "-frames:v", 1,
               "-update", 1, out)
    for note in notes:
        print("warning:", note)
    print(f"{out}  (rows = {', '.join(s['name'] for s in shots)}; time runs left to right)")


def cmd_still(film, args, base, work):
    shot = pick(film, args.shot)[0]
    if not 0 <= args.time <= shot["time"]:
        raise SpecError(f"{args.time}s is outside shot '{shot['name']}' ({shot['time']}s)")
    out = Path(args.out or f"{Path(args.film).stem}.still.png").resolve()
    with quiet(work / "blender.log"):
        from .build import Shot
        built = Shot(film, shot, base)
        notes = built.warnings()
        configure(built.scene, *QUALITY[args.quality], args.engine)
        render_frame(built.scene, min(built.frames, 1 + round(args.time * film["fps"])), out)
    for note in notes:
        print("warning:", note)
    print(out)


def cmd_blend(film, args, base, work):
    import bpy  # noqa: F401  (fail early, before silencing output)
    for shot in pick(film, args.shot):
        out = Path(f"{Path(args.film).stem}-{shot['name']}.blend").resolve()
        with quiet(work / "blender.log"):
            from .build import Shot
            built = Shot(film, shot, base)
            configure(built.scene, *QUALITY["good"], args.engine)
            built.scene.frame_set(1)
            bpy.ops.file.pack_all()
            bpy.ops.wm.save_as_mainfile(filepath=str(out))
        print(out)


def cmd_render(film, args, base, work):
    began, clips = time.time(), []
    settings = [args.quality, args.engine]
    for shot in pick(film, args.shot):
        folder = work / shot_key(film, shot, base, settings)
        clip = folder / "shot.mp4"
        clips.append(clip)
        if clip.exists():
            print(f"{shot['name']}: unchanged, reused", flush=True)
            continue
        folder.mkdir(parents=True, exist_ok=True)
        start = time.time()
        with quiet(work / "blender.log"):
            from .build import Shot
            built = Shot(film, shot, base)
            notes = built.warnings()
            configure(built.scene, *QUALITY[args.quality], args.engine)
            for frame in range(1, built.frames + 1):
                path = folder / f"{frame:05d}.png"
                if not path.exists():  # resume after an interruption
                    render_frame(built.scene, frame, path)
        fade, length = shot.get("fade", 0), built.frames / film["fps"]
        filters = [f"fade=in:st=0:d={fade}", f"fade=out:st={length - fade}:d={fade}"] if fade else []
        partial = folder / "partial.mp4"
        ffmpeg("-framerate", film["fps"], "-i", folder / "%05d.png", "-vf",
               ",".join(filters + ["scale=trunc(iw/2)*2:trunc(ih/2)*2", "format=yuv420p"]),
               "-c:v", "libx264", "-crf", 16, "-preset", "medium", partial)
        os.replace(partial, clip)
        for png in folder.glob("*.png"):
            png.unlink()
        for note in notes:
            print("warning:", note)
        print(f"{shot['name']}: {built.frames} frames in {time.time() - start:.0f}s", flush=True)
    out = Path(args.out or f"{Path(args.film).stem}.mp4")
    listing = work / f"concat-{os.getpid()}.txt"
    listing.write_text("".join(f"file '{c.relative_to(work).as_posix()}'\n" for c in clips))
    command = ["-f", "concat", "-safe", 0, "-i", listing]
    if film.get("audio") and not args.shot:
        length = sum(max(1, round(s["time"] * film["fps"])) for s in film["shots"]) / film["fps"]
        fade = min(1, length / 4)
        command += ["-i", base / film["audio"], "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k",
                    "-af", f"apad,atrim=0:{length},afade=out:st={length - fade}:d={fade}"]
    try:
        ffmpeg(*command, "-c:v", "copy", "-movflags", "+faststart", out)
    finally:
        listing.unlink()
    print(f"{out}  ({math.ceil(time.time() - began)}s, {out.stat().st_size / 1e6:.1f} MB)")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="blendshot", description="Short scene files in, real Blender video out.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, func, text in (
            ("check", cmd_check, "validate the film file (instant)"),
            ("sheet", cmd_sheet, "one small contact-sheet image of every shot"),
            ("still", cmd_still, "one frame"),
            ("render", cmd_render, "the video; unchanged shots are reused"),
            ("blend", cmd_blend, "save .blend files to open in Blender")):
        p = commands.add_parser(name, help=text)
        p.set_defaults(func=func)
        p.add_argument("film")
        if name == "check":
            continue
        p.add_argument("--shot", help="only this shot")
        p.add_argument("--engine", choices=("cycles", "eevee"), default="cycles",
                       help="eevee is much faster but needs a GPU/display")
        if name != "blend":
            p.add_argument("-o", "--out")
        if name in ("still", "render"):
            p.add_argument("-q", "--quality", choices=tuple(QUALITY), default="draft")
        if name == "still":
            p.add_argument("-t", "--time", type=float, default=1)
        if name == "sheet":
            p.add_argument("--frames", type=int, choices=range(1, 9), default=3, metavar="1-8")
    args = parser.parse_args(argv)
    path = Path(args.film)
    try:
        film = load(path)
        args.func(film, args, path.resolve().parent, path.resolve().parent / ".blendshot")
    except SpecError as e:
        sys.exit("error: " + str(e).replace("\n", "\nerror: "))
    except Exception as e:
        sys.exit(f"error: {type(e).__name__}: {e}\n(Blender log: {path.resolve().parent / '.blendshot/blender.log'})")


if __name__ == "__main__":
    main()
