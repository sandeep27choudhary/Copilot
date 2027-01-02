"""Real Blender, tiny frames."""
import subprocess
import sys

import pytest

FILM = """
size: 160x90
fps: 6
shots:
- {name: a, time: 1, fade: 0.2, things: [{ball: red}]}
- {name: b, time: 1, things: [{box: blue}]}
"""


def run(tmp_path, text, *args):
    (tmp_path / "f.yaml").write_text(text)
    return subprocess.run([sys.executable, "-m", "blendshot.cli", args[0], "f.yaml", *args[1:]],
                          cwd=tmp_path, capture_output=True, text=True)


def shot(text):
    from blendshot.build import Shot
    from blendshot.spec import Loader, validate
    import yaml
    film = {"size": "320x180", "fps": 12, "look": "studio", **yaml.load(text, Loader=Loader)}
    assert validate(film, __import__("pathlib").Path(".")) == []
    return Shot(film, film["shots"][0], ".")


def test_render_caches_unchanged_shots(tmp_path):
    first = run(tmp_path, FILM, "render")
    assert first.returncode == 0, first.stderr
    assert "a: 6 frames" in first.stdout and len(first.stdout.splitlines()) == 3
    second = run(tmp_path, FILM.replace("box: blue", "box: green"), "render")
    assert "a: unchanged" in second.stdout and "b: 6 frames" in second.stdout
    import imageio_ffmpeg
    frames, _ = imageio_ffmpeg.count_frames_and_secs(str(tmp_path / "f.mp4"))
    assert frames == 12


def test_audio_is_cut_to_length(tmp_path):
    import imageio_ffmpeg
    exe = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run([exe, "-v", "error", "-f", "lavfi", "-i", "sine=d=9", str(tmp_path / "m.wav")], check=True)
    done = run(tmp_path, "audio: m.wav" + FILM, "render")
    assert done.returncode == 0, done.stderr
    info = subprocess.run([exe, "-i", str(tmp_path / "f.mp4")], capture_output=True, text=True).stderr
    assert "Audio: aac" in info and "Duration: 00:00:02.0" in info


def test_blend_and_python_hook(tmp_path):
    (tmp_path / "x.py").write_text("scene['touched'] = frames")
    done = run(tmp_path, FILM.replace("name: b,", "name: b, python: x.py,"), "blend", "--shot", "b")
    assert done.returncode == 0, done.stderr
    import bpy
    bpy.ops.wm.open_mainfile(filepath=str(tmp_path / "f-b.blend"))
    assert bpy.context.scene["touched"] == 6 and bpy.context.scene.camera


@pytest.mark.parametrize("size", ["320x180", "180x320"])
@pytest.mark.parametrize("view", ["front", "hero", "low", "high", "side", "top"])
def test_auto_camera_frames_everything(view, size):
    s = shot(f"""
size: {size}
shots: [{{camera: {{view: {view}, orbit: 60}}, things: [
  {{text: HELLO WORLD, size: 2}}, {{box: red, row: 5, at: [0, 2]}}, {{ball: red, at: [0, 0, 5]}}]}}]""")
    assert s.warnings() == []


def test_physics_lands_and_is_framed():
    s = shot("shots: [{things: [{ball: red, at: [0, 0, 6], physics: fall}, {box: blue, at: [2, 0]}]}]")
    s.scene.frame_set(s.frames)
    assert 0.4 < s.items[0].obj.matrix_world.translation.z < 2
    assert s.warnings() == []


def test_letters_match_whole_text_and_exit():
    s = shot("shots: [{things: [{text: AV WA, at: [0, 0, 1], letters: true, in: rise, out: pop}]}]")
    assert len(s.items) == 4
    xs = [p.x for i in s.items for p in i.points()]
    assert abs(min(xs) + max(xs)) < 0.1
    s.scene.frame_set(s.frames)
    assert max(s.items[0].obj.matrix_world.to_scale()) < 0.01


def test_cropping_is_reported():
    s = shot("shots: [{camera: {zoom: 3}, things: [{text: HELLO WORLD}]}]")
    assert "cut off" in s.warnings()[0]
