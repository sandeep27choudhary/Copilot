from pathlib import Path

import pytest

from blendshot.spec import SpecError, load, parse_mat

ROOT = Path(__file__).parents[1]


def film(tmp_path, text):
    path = tmp_path / "f.yaml"
    path.write_text(text)
    return load(path)


def one(tmp_path, thing, extra=""):
    return film(tmp_path, f"shots:\n- {{{extra} things: [{thing}]}}")


def test_example_is_valid():
    assert len(load(ROOT / "examples/launch.yaml")["shots"]) == 3


def test_skill_example_is_valid(tmp_path):
    skill = (ROOT.parent / ".claude/skills/blendshot/SKILL.md").read_text()
    for f in ("music.mp3", "brand.ttf"):
        (tmp_path / f).touch()
    film(tmp_path, skill.split("```yaml")[1].split("```")[0])


@pytest.mark.parametrize("thing, message", [
    ("{bal: red}", "did you mean 'ball'"),
    ("{ball: redd}", "did you mean 'red'"),
    ("{ball: red, spinn: 3}", "did you mean 'spin'"),
    ("{ball: red, size: 0}", "above 0"),
    ("{ball: red, mat: blue}", "on the shape itself"),
    ("{ball: red, row: 3, ring_of: 4}", "only one of"),
    ("{ball: red, physics: fall, in: pop}", "physics moves the object"),
    ("{ball: red, keys: {9: {at: [0, 0, 1]}}}", "outside the 3s shot"),
    ("{ball: red, wait: 5}", "past the end"),
    ("{model: nope.glb}", "file not found"),
    ("{ball: red, size: 1, size: 2}", "set twice"),
])
def test_mistakes_are_explained(tmp_path, thing, message):
    with pytest.raises(SpecError, match=message):
        one(tmp_path, thing)


def test_yaml_traps(tmp_path):
    shot = one(tmp_path, "{name: a, text: NO}, {text: 2027-01-01}", "camera: {on: a},")["shots"][0]
    assert shot["things"][0]["text"] == "NO" and shot["camera"] == {"on": "a"}


def test_materials():
    assert parse_mat("gold") == ("#ffb83d", "metal", None)
    assert parse_mat("#ff8800 glow 6") == ("#ff8800", "glow", 6)
