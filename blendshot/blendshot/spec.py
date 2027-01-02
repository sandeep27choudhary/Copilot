"""Load and validate a film file. Needs no Blender, so mistakes surface instantly."""
import difflib
import re
from pathlib import Path

import yaml

LOOKS = ("studio", "white", "day", "sunset", "night", "neon")
VIEWS = ("front", "hero", "low", "high", "side", "top")
SHAPES = ("box", "ball", "cylinder", "cone", "ring", "disc", "text", "image", "model")
ENTRANCES = ("pop", "rise", "drop", "left", "right", "near")
FINISHES = ("matte", "glossy", "metal", "brushed", "glass", "glow", "car", "marble", "wood")
COLORS = {
    "white": "#f2f2f2", "black": "#0a0a0a", "grey": "#808080", "gray": "#808080",
    "red": "#d41414", "orange": "#ff6a00", "yellow": "#ffc400", "green": "#12a150",
    "teal": "#00a6a6", "cyan": "#19d3ff", "blue": "#1452e0", "navy": "#0b1a40",
    "purple": "#6a1fd0", "pink": "#ff3d8b", "brown": "#6b3e1f", "cream": "#f3e6cf",
    "gold": "#ffb83d", "silver": "#d9dbe0", "copper": "#e07a4a", "chrome": "#f0f0f0",
}
METALS = ("gold", "silver", "copper", "chrome")


class SpecError(Exception):
    pass


def parse_mat(value):
    """'red glossy', '#ff8800 glow 8', 'gold' -> (hex, finish, strength)."""
    if not isinstance(value, str):
        raise ValueError(f"expected text like 'red glossy', got {value!r}")
    color, finish, strength = None, None, None
    for word in value.split():
        if word in COLORS:
            color = COLORS[word]
            if word in METALS and finish is None:
                finish = "metal"
        elif re.fullmatch(r"#[0-9a-fA-F]{6}", word):
            color = word
        elif word in FINISHES:
            finish = word
        elif re.fullmatch(r"\d+(\.\d+)?", word):
            strength = float(word)
        else:
            hint = suggest(word, list(COLORS) + list(FINISHES))
            raise ValueError(f"unknown colour or finish '{word}'{hint} (hex colours need quotes)")
    finish = finish or "glossy"
    defaults = {"wood": COLORS["brown"], "marble": COLORS["white"], "glass": "#ffffff"}
    return color or defaults.get(finish, COLORS["grey"]), finish, strength


def suggest(word, options):
    near = difflib.get_close_matches(str(word), options, 1)
    return f", did you mean '{near[0]}'?" if near else ""


def _num(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"expected a number, got {v!r}")


def _pos(v):
    _num(v)
    if v <= 0:
        raise ValueError(f"must be above 0, got {v}")


def _nonneg(v):
    _num(v)
    if v < 0:
        raise ValueError(f"must be 0 or more, got {v}")


def _count(v):
    if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 2000:
        raise ValueError(f"expected a whole number from 1 to 2000, got {v!r}")


def _vec(*lengths):
    def check(v):
        if not isinstance(v, list) or len(v) not in lengths:
            raise ValueError(f"expected a list of {' or '.join(map(str, lengths))} numbers, got {v!r}")
        for n in v:
            _num(n)
    return check


def _size(v):
    if isinstance(v, list):
        _vec(3)(v)
        for n in v:
            _pos(n)
    else:
        _pos(v)


def _rot(v):
    _vec(3)(v) if isinstance(v, list) else _num(v)


def _one(options):
    def check(v):
        if v not in options:
            raise ValueError(f"'{v}' is not one of {', '.join(options)}{suggest(v, options)}")
    return check


def _mat(v):
    for m in v if isinstance(v, list) else [v]:
        parse_mat(m)
    if v == []:
        raise ValueError("needs at least one material")


def _floor(v):
    if v is not False:
        parse_mat(v)


def _str(v):
    if not isinstance(v, str) or not v:
        raise ValueError(f"expected text, got {v!r}")


def _text(v):
    if isinstance(v, bool) or not isinstance(v, (str, int, float)) or not str(v).strip():
        raise ValueError(f"expected text, got {v!r}")


def _bool(v):
    if not isinstance(v, bool):
        raise ValueError(f"expected true or false, got {v!r}")


def _grid(v):
    if not isinstance(v, list) or len(v) not in (2, 3):
        raise ValueError(f"expected [columns, rows] or [columns, rows, layers], got {v!r}")
    for n in v:
        _count(n)


def _resolution(v):
    m = re.fullmatch(r"(\d+)x(\d+)", str(v))
    if not m or any(int(n) % 2 or not 64 <= int(n) <= 7680 for n in m.groups()):
        raise ValueError(f"expected an even WIDTHxHEIGHT such as 1920x1080, got {v!r}")


def _fps(v):
    if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 120:
        raise ValueError(f"expected a whole number from 1 to 120, got {v!r}")


FILM = {"size": _resolution, "fps": _fps, "look": _one(LOOKS), "font": _str, "audio": _str,
        "floor": _floor, "shots": None}
SHOT = {"name": _str, "time": _pos, "look": _one(LOOKS), "floor": _floor, "fade": _nonneg,
        "camera": None, "things": None, "python": _str}
CAMERA = {"view": _one(VIEWS), "on": _str, "zoom": _pos, "orbit": _num, "push": _num,
          "from": _vec(3), "to": _vec(3), "aim": _vec(3), "aim_to": _vec(3), "follow": _str,
          "lens": _pos, "focus": _str, "blur": _pos}
THING = {"name": _str, "at": _vec(2, 3), "size": _size, "rot": _rot, "mat": _mat,
         "bevel": _nonneg, "depth": _pos, "font": _str, "letters": _bool,
         "in": _one(ENTRANCES), "out": _one(ENTRANCES), "wait": _nonneg, "each": _nonneg,
         "spin": _num, "float": _num, "keys": None,
         "row": _count, "ring_of": _count, "grid": _grid, "scatter": _count, "gap": _pos,
         "radius": _pos, "area": _vec(2), "seed": _num,
         "physics": _one(("fall", "solid"))}
KEY = {"at": _vec(3), "size": _size, "rot": _rot}
ARRAYS = ("row", "ring_of", "grid", "scatter")


def _table(data, schema, where, errors):
    if not isinstance(data, dict):
        errors.append(f"{where}: expected settings, got {data!r}")
        return False
    for key, value in data.items():
        if key not in schema:
            errors.append(f"{where}: unknown setting '{key}'{suggest(key, list(schema))}")
        elif schema[key]:
            try:
                schema[key](value)
            except (ValueError, TypeError) as e:
                errors.append(f"{where}.{key}: {e}")
    return True


def _file(base, value, where, errors):
    if isinstance(value, str) and not (base / value).is_file():
        errors.append(f"{where}: file not found: {value}")


def _check_thing(t, where, duration, base, errors):
    if not isinstance(t, dict):
        errors.append(f"{where}: expected something like {{ball: red glossy}}, got {t!r}")
        return
    shapes = [s for s in SHAPES if s in t]
    if len(shapes) != 1:
        bad = next((k for k in t if k not in THING and k not in SHAPES), None)
        hint = f" ('{bad}' is not a shape{suggest(bad, SHAPES)})" if bad else ""
        errors.append(f"{where}: needs exactly one shape of {', '.join(SHAPES)}{hint}")
        return
    shape = shapes[0]
    where = f"{where}({t.get('name', shape)})"
    content = _text if shape == "text" else _str if shape in ("image", "model") else _mat
    if not _table(t, {**THING, shape: content}, where, errors):
        return
    if shape in ("image", "model"):
        _file(base, t[shape], where, errors)
    if shape == "model" and isinstance(t[shape], str) and \
            Path(t[shape]).suffix.lower() not in (".glb", ".gltf", ".obj"):
        errors.append(f"{where}: models must be .glb, .gltf or .obj")
    if "font" in t:
        _file(base, t["font"], where, errors)
    if "mat" in t and shape not in ("text", "model"):
        errors.append(f"{where}: put the material on the shape itself, e.g. {{{shape}: red glossy}}")
    if "letters" in t and shape != "text":
        errors.append(f"{where}: 'letters' only works on text")
    arrays = [a for a in ARRAYS if a in t]
    if len(arrays) > 1 or (arrays and t.get("letters")):
        errors.append(f"{where}: use only one of {', '.join(ARRAYS)}, letters")
    if t.get("physics") and any(k in t for k in ("in", "out", "spin", "float", "keys")):
        errors.append(f"{where}: physics moves the object, so drop in/out/spin/float/keys")
    if t.get("physics") and (t.get("letters") or shape == "model"):
        errors.append(f"{where}: physics does not work with letters or models")
    if "keys" in t:
        if not isinstance(t["keys"], dict) or not t["keys"]:
            errors.append(f"{where}.keys: expected {{seconds: {{at: [x, y, z]}}}}")
        else:
            for sec, key in t["keys"].items():
                if isinstance(sec, bool) or not isinstance(sec, (int, float)) or not 0 <= sec <= duration:
                    errors.append(f"{where}.keys: time {sec!r} is outside the {duration}s shot")
                _table(key, KEY, f"{where}.keys[{sec}]", errors)
            if arrays or t.get("letters"):
                errors.append(f"{where}: keys cannot be combined with copies or letters")
    wait = t.get("wait", 0)
    if isinstance(wait, (int, float)) and wait >= duration:
        errors.append(f"{where}: wait {wait}s is past the end of the {duration}s shot")


def validate(film, base):
    errors = []
    if not _table(film, FILM, "film", errors):
        return errors
    for key in ("font", "audio"):
        if key in film:
            _file(base, film[key], f"film.{key}", errors)
    shots = film.get("shots")
    if not isinstance(shots, list) or not shots:
        return errors + ["film: needs a non-empty 'shots' list"]
    names = set()
    for i, shot in enumerate(shots, 1):
        where = f"shot {i}"
        if not _table(shot, SHOT, where, errors):
            continue
        name = shot.setdefault("name", f"shot{i}")
        if name in names:
            errors.append(f"{where}: name '{name}' is used twice")
        names.add(name)
        time = shot.setdefault("time", 3)
        duration = time if isinstance(time, (int, float)) else 3
        fade = shot.get("fade", 0)
        if isinstance(fade, (int, float)) and fade * 2 > duration:
            errors.append(f"{where}: fade is longer than half the shot")
        things = shot.get("things") or []
        if not isinstance(things, list) or not (things or "python" in shot):
            errors.append(f"{where}: needs a non-empty 'things' list")
            things = []
        for j, t in enumerate(things, 1):
            _check_thing(t, f"{where}.thing {j}", duration, base, errors)
        known = [t["name"] for t in things if isinstance(t, dict) and isinstance(t.get("name"), str)]
        for n in {n for n in known if known.count(n) > 1}:
            errors.append(f"{where}: two things are named '{n}'")
        if "python" in shot:
            _file(base, shot["python"], f"{where}.python", errors)
        cam = shot.get("camera", {})
        if _table(cam, CAMERA, f"{where}.camera", errors):
            for key in ("on", "follow", "focus"):
                if key in cam and cam[key] not in known:
                    errors.append(f"{where}.camera.{key}: no thing is named '{cam[key]}'"
                                  f"{suggest(cam[key], known)}")
            if "from" in cam and any(k in cam for k in ("view", "on", "zoom", "orbit", "push")):
                errors.append(f"{where}.camera: 'from' places the camera by hand, so drop view/on/zoom/orbit/push")
            if "from" not in cam and any(k in cam for k in ("to", "aim", "aim_to")):
                errors.append(f"{where}.camera: to/aim/aim_to need 'from'")
    return errors


class Loader(yaml.SafeLoader):
    """Plain YAML, minus the traps: `on`, `NO` and dates stay text; repeated keys are errors."""

    def construct_mapping(self, node, deep=False):
        keys = [self.construct_object(k, deep=True) for k, _ in node.value]
        for i, key in enumerate(keys):
            if key in keys[:i]:
                raise yaml.constructor.ConstructorError(
                    None, None, f"'{key}' is set twice", node.value[i][0].start_mark)
        return super().construct_mapping(node, deep)


Loader.yaml_implicit_resolvers = {
    first: [(tag, rx) for tag, rx in pairs if tag.rsplit(":")[-1] not in ("bool", "timestamp")]
    for first, pairs in yaml.SafeLoader.yaml_implicit_resolvers.items()}
Loader.add_implicit_resolver("tag:yaml.org,2002:bool", re.compile(r"^(?:true|false)$"), list("tf"))


def load(path):
    path = Path(path)
    try:
        film = yaml.load(path.read_text(encoding="utf-8"), Loader=Loader)
    except FileNotFoundError:
        raise SpecError(f"no such file: {path}")
    except yaml.YAMLError as e:
        raise SpecError(f"not valid YAML: {e}")
    errors = validate(film, path.parent)
    if errors:
        raise SpecError("\n".join(errors))
    film.setdefault("size", "1280x720")
    film.setdefault("fps", 24)
    film.setdefault("look", "studio")
    return film
