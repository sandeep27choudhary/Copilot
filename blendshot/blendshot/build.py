"""Turn one validated shot into a Blender scene."""
import math
import random
import runpy
from pathlib import Path

import bpy
from bpy_extras import anim_utils
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Matrix, Vector

from .spec import ARRAYS, SHAPES, parse_mat

# world top, world horizon, world strength, key/fill/rim energy, key colour, rim colour, floor
LOOKS = {
    "studio": ("#15171c", "#3a3f4a", 0.5, (95, 28, 120), "#fff1e0", "#cfe0ff", "#23262d glossy"),
    "white": ("#ffffff", "#ffffff", 0.55, (20, 6, 8), "#ffffff", "#ffffff", "#f4f4f4 matte"),
    "day": (None, None, 0.12, (30, 10, 20), "#fff4e0", "#dcecff", "#8a8f86 matte"),
    "sunset": ("#2b3566", "#ff8a4a", 0.8, (60, 14, 75), "#ffd0a0", "#ffb09a", "#6b5a58 matte"),
    "night": ("#03050c", "#0b1430", 0.5, (35, 8, 110), "#8fb0ff", "#5f8cff", "#0c0f18 glossy"),
    "neon": ("#05030a", "#120722", 0.4, (75, 45, 110), "#ff2e9a", "#19d3ff", "#0a0810 glossy"),
}
VIEWS = {  # azimuth, elevation in degrees; azimuth 0 looks along +Y
    "front": (0, 4), "hero": (28, 14), "low": (18, 2), "high": (30, 38), "side": (80, 8), "top": (0, 80),
}


def rgba(hex_color):
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return (*[c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels], 1)


def material(value):
    if value in bpy.data.materials:
        return bpy.data.materials[value]
    color, finish, strength = parse_mat(value)
    mat = bpy.data.materials.new(value)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = next(n for n in nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
    settings = {
        "matte": {"Roughness": 0.85},
        "glossy": {"Roughness": 0.28, "Coat Weight": 0.3, "Coat Roughness": 0.08},
        "metal": {"Metallic": 1, "Roughness": 0.16},
        "brushed": {"Metallic": 1, "Roughness": 0.38, "Anisotropic": 0.8},
        "glass": {"Transmission Weight": 1, "Roughness": 0.02, "IOR": 1.45},
        "glow": {"Emission Strength": strength or 2},
        "car": {"Metallic": 0.55, "Roughness": 0.35, "Coat Weight": 1, "Coat Roughness": 0.03},
        "marble": {"Roughness": 0.15, "Coat Weight": 0.4},
        "wood": {"Roughness": 0.45},
    }[finish]
    bsdf.inputs["Base Color"].default_value = rgba(color)
    bsdf.inputs["Emission Color"].default_value = rgba(color)
    for key, v in settings.items():
        bsdf.inputs[key].default_value = v
    if finish in ("marble", "wood"):
        coords = nodes.new("ShaderNodeTexCoord")
        stretch = nodes.new("ShaderNodeMapping")
        stretch.inputs["Scale"].default_value = (1, 1, 1) if finish == "marble" else (9, 9, 0.7)
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 1.6
        noise.inputs["Detail"].default_value = 10
        noise.inputs["Distortion"].default_value = 1.6 if finish == "marble" else 0.4
        ramp = nodes.new("ShaderNodeValToRGB")
        base = Vector(rgba(color)[:3])
        if finish == "marble":
            stops = [(0.46, base), (0.5, base * 0.16), (0.54, base)]
        else:
            stops = [(0.35, base * 0.45), (0.5, base), (0.65, base * 1.7)]
        ramp.color_ramp.elements.new(0.5)
        for element, (pos, col) in zip(ramp.color_ramp.elements, stops):
            element.position, element.color = pos, (*col, 1)
        links.new(coords.outputs["Object"], stretch.inputs["Vector"])
        links.new(stretch.outputs["Vector"], noise.inputs["Vector"])
        links.new(noise.outputs[0], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


class Item:
    """One placed object plus what the camera needs to know about it."""

    def __init__(self, obj, corners, thing, label):
        self.obj, self.corners, self.thing, self.label = obj, corners, thing, label
        self.states = []

    def remember(self):
        o = self.obj
        self.states.append(Matrix.LocRotScale(o.location, o.rotation_euler, o.scale))

    def points(self):
        return [m @ c for m in self.states for c in self.corners]


def _corners(obj):
    return [Vector(c) for c in obj.bound_box]


def _mesh(shape, thing, base, font):
    """Create the object at the origin, about 1 unit big, and return (object, corners)."""
    ops = bpy.ops.mesh
    if shape == "box":
        ops.primitive_cube_add(size=1)
    elif shape == "ball":
        ops.primitive_uv_sphere_add(radius=0.5, segments=64, ring_count=32)
    elif shape == "cylinder":
        ops.primitive_cylinder_add(radius=0.5, depth=1, vertices=96)
    elif shape == "cone":
        ops.primitive_cone_add(radius1=0.5, depth=1, vertices=96)
    elif shape == "ring":
        ops.primitive_torus_add(major_radius=0.4, minor_radius=0.1, major_segments=96, minor_segments=32)
    elif shape == "disc":
        ops.primitive_cylinder_add(radius=0.5, depth=0.06, vertices=96)
    elif shape == "image":
        ops.primitive_plane_add(size=1)
        obj = bpy.context.object
        img = bpy.data.images.load(str(base / thing["image"]), check_existing=True)
        aspect = img.size[0] / max(1, img.size[1])
        for v in obj.data.vertices:
            v.co = (v.co.x * aspect, 0, v.co.y)
        mat = bpy.data.materials.new("image")
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        bsdf = next(n for n in nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = img
        links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        obj.data.materials.append(mat)
    elif shape == "text":
        return _text(str(thing["text"]), thing, font)
    elif shape == "model":
        return _model(base / thing["model"], thing)
    obj = bpy.context.object
    if shape in ("box", "cylinder", "cone", "disc"):
        bevel = thing.get("bevel", 0.02 if shape == "disc" else 0.04)
        if bevel:
            mod = obj.modifiers.new("bevel", "BEVEL")
            mod.width, mod.segments, mod.limit_method = bevel, 4, "ANGLE"
    if shape != "image":
        for poly in obj.data.polygons:
            poly.use_smooth = shape in ("ball", "ring") or (shape != "box" and len(poly.vertices) == 4)
    bpy.context.view_layer.update()
    return obj, _corners(obj)


def _text(body, thing, font):
    curve = bpy.data.curves.new(body[:40], "FONT")
    curve.body = body
    if font:
        curve.font = bpy.data.fonts.load(str(font), check_existing=True)
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    curve.extrude = thing.get("depth", 0.16) / 2
    curve.bevel_depth, curve.bevel_resolution = thing.get("bevel", 0.012), 3
    obj = bpy.data.objects.new(body[:40], curve)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return obj, _corners(obj)


def _model(path, thing):
    before = set(bpy.data.objects)
    if path.suffix.lower() == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    else:
        bpy.ops.import_scene.gltf(filepath=str(path))
    added = [o for o in bpy.data.objects if o not in before]
    bpy.context.view_layer.update()
    points = [o.matrix_world @ Vector(c) for o in added if o.type == "MESH" for c in o.bound_box]
    if not points:
        raise RuntimeError(f"{path.name} contains no meshes")
    low = Vector([min(p[i] for p in points) for i in range(3)])
    high = Vector([max(p[i] for p in points) for i in range(3)])
    unit = 1 / max(high - low)
    root = bpy.data.objects.new(path.stem, None)
    bpy.context.collection.objects.link(root)
    fit = Matrix.Scale(unit, 4) @ Matrix.Translation(-(low + high) / 2)
    for o in added:
        if o.parent is None:
            world = o.matrix_world.copy()
            o.parent = root
            o.matrix_world = fit @ world
        if "mat" in thing and o.type == "MESH":
            o.data.materials.clear()
            o.data.materials.append(material(_mats(thing["mat"])[0]))
    half = (high - low) * unit / 2
    return root, [Vector((x * half.x, y * half.y, z * half.z))
                  for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]


def _mats(value):
    return value if isinstance(value, list) else [value]


def _offsets(thing):
    """Where each copy goes, relative to `at`, plus its turn about Z."""
    size = thing.get("size", 1)
    gap = thing.get("gap", 1.4 * (max(size) if isinstance(size, list) else size))
    if "row" in thing:
        n = thing["row"]
        return [(Vector(((i - (n - 1) / 2) * gap, 0, 0)), 0) for i in range(n)]
    if "ring_of" in thing:
        n, r = thing["ring_of"], thing.get("radius", 3)
        return [(Vector((r * math.sin(a), -r * math.cos(a), 0)), a)
                for a in (math.tau * i / n for i in range(n))]
    if "grid" in thing:
        nx, ny, nz = (*thing["grid"], 1)[:3]
        return [(Vector(((x - (nx - 1) / 2) * gap, (y - (ny - 1) / 2) * gap, z * gap)), 0)
                for z in range(nz) for y in range(ny) for x in range(nx)]
    if "scatter" in thing:
        rng = random.Random(thing.get("seed", 1))
        w, d = thing.get("area", [8, 8])
        return [(Vector((rng.uniform(-w, w) / 2, rng.uniform(-d, d) / 2, 0)), rng.uniform(0, math.tau))
                for _ in range(thing["scatter"])]
    return [(Vector(), 0)]


def _scale(size):
    return Vector(size) if isinstance(size, list) else Vector((size, size, size))


def _rot(value, upright):
    x, y, z = value if isinstance(value, list) else (0, 0, value)
    return Euler((math.radians(x + (90 if upright else 0)), math.radians(y), math.radians(z)))


def _ease(obj, kinds):
    """kinds: {data_path: (interpolation, easing)}"""
    ad = obj.animation_data
    if not ad or not ad.action:
        return
    bag = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    for curve in bag.fcurves:
        if curve.data_path in kinds:
            for key in curve.keyframe_points:
                key.interpolation, key.easing = kinds[curve.data_path]


class Shot:
    def __init__(self, film, shot, base):
        self.film, self.shot, self.base = film, shot, Path(base)
        self.fps = film["fps"]
        self.frames = max(1, round(shot["time"] * self.fps))
        self.items = []
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.scene = bpy.context.scene
        self.scene.render.fps = self.fps
        self.scene.frame_start, self.scene.frame_end = 1, self.frames
        for thing in shot.get("things") or []:
            self._thing(thing)
        self.look = shot.get("look", film["look"])
        self._floor()
        if any(t.get("physics") for t in shot.get("things") or []):
            self._physics()  # first, so lights and camera know where things land
        points = [p for i in self.items for p in i.points()] or [Vector((-1, -1, 0)), Vector((1, 1, 2))]
        self.low = Vector([min(p[i] for p in points) for i in range(3)])
        self.high = Vector([max(p[i] for p in points) for i in range(3)])
        self._set()
        self._camera()
        if "python" in shot:
            runpy.run_path(str(self.base / shot["python"]),
                           init_globals={"scene": self.scene, "frames": self.frames, "fps": self.fps})

    def frame(self, seconds):
        return 1 + seconds * self.fps

    # objects -----------------------------------------------------------------
    def _thing(self, thing):
        shape = next(s for s in SHAPES if s in thing)
        font = thing.get("font", self.film.get("font"))
        font = self.base / font if font else None
        obj, corners = _mesh(shape, thing, self.base, font)
        name = thing.get("name", str(thing[shape])[:30] if shape == "text" else shape)
        obj.name = name
        if shape == "text":
            mats = _mats(thing.get("mat", "white glossy"))
        elif shape in ("image", "model"):
            mats = []
        else:
            mats = _mats(thing[shape])
        scale = _scale(thing.get("size", 1))
        rot = _rot(thing.get("rot", 0), shape == "text")
        at = list(thing.get("at", [0, 0]))
        if len(at) == 2:  # rest on the floor
            turned = Matrix.LocRotScale(None, rot, scale)
            at.append(-min((turned @ c).z for c in corners))
        if thing.get("letters"):
            placed = self._letters(obj, thing, font, scale, rot)
        else:
            placed = []
            for i, (offset, turn) in enumerate(_offsets(thing)):
                copy = obj if i == 0 else self._copy(obj)
                angle = rot.copy()
                angle.z += turn
                placed.append((copy, corners, offset, angle))
        for i, (o, c, offset, angle) in enumerate(placed):
            o.location, o.rotation_euler, o.scale = Vector(at) + offset, angle, scale
            if mats:
                if not o.material_slots:
                    o.data.materials.append(material(mats[0]))
                o.material_slots[0].link = "OBJECT"  # copies share a mesh but not a colour
                o.material_slots[0].material = material(mats[i % len(mats)])
            label = name if len(placed) == 1 else f"{name}[{i + 1}]"
            item = Item(o, c, thing, label)
            item.remember()
            self.items.append(item)
            self._animate(item, i, shape == "text")

    @staticmethod
    def _copy(obj):
        copy = obj.copy()
        bpy.context.collection.objects.link(copy)
        for child in obj.children:
            Shot._copy(child).parent = copy
        return copy

    def _letters(self, whole, thing, font, scale, rot):
        """Split text into letters, placed by measuring growing prefixes so kerning survives."""
        body = str(thing["text"]).replace("\n", " ")
        curve = whole.data
        curve.align_x = "LEFT"
        whole.rotation_euler, whole.scale = (0, 0, 0), (1, 1, 1)

        def right(s):
            curve.body = s
            bpy.context.view_layer.update()
            return max(c[0] for c in whole.bound_box)

        total, placed = right(body), []
        for i, ch in enumerate(body):
            if ch.isspace():
                continue
            end = right(body[:i + 1])
            letter, _ = _text(ch, thing, font)
            letter.data.align_x, letter.data.align_y = "LEFT", "BOTTOM_BASELINE"
            bpy.context.view_layer.update()
            corners = _corners(letter)
            x = end - max(c.x for c in corners) - total / 2
            # Centre capitals on `at`: a cap is about 0.7 units tall at size 1.
            shift = Vector((x * scale.x, -0.35 * scale.y, 0))
            shift.rotate(rot)
            placed.append((letter, corners, shift, rot.copy()))
        bpy.data.objects.remove(whole)
        return placed

    def _animate(self, item, index, upright):
        o, t = item.obj, item.thing
        start = self.frame(t.get("wait", 0) + index * t.get("each", 0.05 if t.get("letters") else 0))
        size = max(o.scale)
        reach = {"pop": None, "rise": (0, 0, -1.5), "drop": (0, 0, 4), "left": (-8, 0, 0),
                 "right": (8, 0, 0), "near": (0, -8, 0)}

        def gone(kind, frame, rest):
            o.delta_scale = (0.0001,) * 3
            o.keyframe_insert("delta_scale", frame=frame)
            o.delta_scale = (1, 1, 1)
            o.keyframe_insert("delta_scale", frame=rest)
            if reach[kind]:
                o.delta_location = Vector(reach[kind]) * max(1, size)
                o.keyframe_insert("delta_location", frame=frame)
                o.delta_location = (0, 0, 0)
                o.keyframe_insert("delta_location", frame=rest)

        if "in" in t:
            gone(t["in"], start, start + 0.7 * self.fps)
        elif t.get("wait") or t.get("each"):  # no entrance: simply appear
            gone("pop", start - 1, start)
        if "out" in t:
            end = self.frames
            gone(t["out"], end, end - 0.5 * self.fps)
        _ease(o, {"delta_scale": ("BACK", "EASE_OUT"), "delta_location": ("CUBIC", "EASE_OUT")})
        if "out" in t:  # the exit must accelerate away, without overshoot
            ad = o.animation_data
            for curve in anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves:
                points = curve.keyframe_points
                if curve.data_path.startswith("delta_") and len(points) > 1:
                    points[-2].interpolation, points[-2].easing = "CUBIC", "EASE_IN"
        if t.get("spin"):
            o.delta_rotation_euler = (0, 0, 0)
            o.keyframe_insert("delta_rotation_euler", frame=1)
            o.delta_rotation_euler = (0, 0, math.radians(t["spin"]))
            o.keyframe_insert("delta_rotation_euler", frame=self.frames + 1)
            _ease(o, {"delta_rotation_euler": ("LINEAR", "AUTO")})
        if t.get("float"):
            curve = o.driver_add("location", 2)
            curve.driver.expression = (f"{o.location.z:.5f}+{float(t['float']):.5f}"
                                       f"*sin(frame/{self.fps}*2+{index * 0.7:.3f})")
        for sec in sorted(t.get("keys", {})):
            if sec > 0 and sec == min(t["keys"]):  # hold the starting pose first
                for path in ("location", "rotation_euler", "scale"):
                    o.keyframe_insert(path, frame=1)
            key = t["keys"][sec]
            if "at" in key:
                o.location = key["at"]
            if "rot" in key:
                o.rotation_euler = _rot(key["rot"], upright)
            if "size" in key:
                o.scale = _scale(key["size"])
            for path in ("location", "rotation_euler", "scale"):
                o.keyframe_insert(path, frame=self.frame(sec))
            item.remember()
        _ease(o, {p: ("SINE", "EASE_IN_OUT") for p in ("location", "rotation_euler", "scale")})

    # set ---------------------------------------------------------------------
    def _floor(self):
        floor = self.shot.get("floor", self.film.get("floor", LOOKS[self.look][-1]))
        self.floor = None
        if floor:
            bpy.ops.mesh.primitive_plane_add(size=400)
            self.floor = bpy.context.object
            self.floor.name = "floor"
            self.floor.data.materials.append(material(floor))

    def _set(self):
        top, horizon, strength, energy, key_col, rim_col, _ = LOOKS[self.look]
        scene = self.scene
        world = scene.world = bpy.data.worlds.new("world")
        world.use_nodes = True
        nodes, links = world.node_tree.nodes, world.node_tree.links
        bg = next(n for n in nodes if n.bl_idname == "ShaderNodeBackground")
        bg.inputs["Strength"].default_value = strength
        if top is None:
            sky = nodes.new("ShaderNodeTexSky")
            sky.sky_type = "MULTIPLE_SCATTERING"
            sky.sun_elevation, sky.sun_rotation = math.radians(38), math.radians(200)
            links.new(sky.outputs[0], bg.inputs["Color"])
        else:
            coords = nodes.new("ShaderNodeTexCoord")
            split = nodes.new("ShaderNodeSeparateXYZ")
            ramp = nodes.new("ShaderNodeValToRGB")
            ramp.color_ramp.elements[0].color = rgba(horizon)
            ramp.color_ramp.elements[1].color = rgba(top)
            ramp.color_ramp.elements[1].position = 0.45
            links.new(coords.outputs["Generated"], split.inputs[0])
            links.new(split.outputs["Z"], ramp.inputs["Fac"])
            links.new(ramp.outputs["Color"], bg.inputs["Color"])
        middle = (self.low + self.high) / 2
        radius = max(1.2, (self.high - self.low).length / 2)
        for name, where, size, watts, color in (
                ("key", (-1.6, -2.0, 2.2), 1.6, energy[0], key_col),
                ("fill", (2.4, -1.6, 0.9), 2.2, energy[1], rim_col if self.look == "neon" else "#ffffff"),
                ("rim", (1.2, 2.2, 2.0), 1.4, energy[2], rim_col)):
            light = bpy.data.lights.new(name, "AREA")
            light.size, light.color = size * radius, rgba(color)[:3]
            light.energy = watts * radius * radius * 3
            lamp = bpy.data.objects.new(name, light)
            scene.collection.objects.link(lamp)
            lamp.location = middle + Vector(where) * radius
            lamp.rotation_euler = (middle - lamp.location).to_track_quat("-Z", "Y").to_euler()
            lamp.visible_camera = False
        view = scene.view_settings
        view.view_transform = "Standard" if self.look == "white" else "AgX"
        view.look = "None" if self.look == "white" else "AgX - Medium High Contrast"

    # camera ------------------------------------------------------------------
    def _find(self, name):
        return [i for i in self.items if i.thing.get("name") == name]

    def _camera(self):
        cam, scene = self.shot.get("camera", {}), self.scene
        data = bpy.data.cameras.new("camera")
        data.lens = cam.get("lens", 50)
        data.clip_end = 2000
        camera = self.camera = bpy.data.objects.new("camera", data)
        target = bpy.data.objects.new("aim", None)
        for o in (camera, target):
            scene.collection.objects.link(o)
        scene.camera = camera
        width, height = map(int, self.film["size"].split("x"))
        scene.render.resolution_x, scene.render.resolution_y = width, height
        if "from" in cam:
            start, end = Vector(cam["from"]), Vector(cam.get("to", cam["from"]))
            aim = Vector(cam["aim"]) if "aim" in cam else (self.low + self.high) / 2
            aim_end = Vector(cam.get("aim_to", aim))
            path = lambda u: (start.lerp(end, u), aim.lerp(aim_end, u))
        else:
            path = self._auto_path(cam, data, width, height)
        steps = max(2, min(self.frames, round(self.shot["time"] * 8)))
        for i in range(steps):
            u = i / (steps - 1)
            camera.location, target.location = path(u * u * (3 - 2 * u))
            frame = 1 + u * (self.frames - 1)
            camera.keyframe_insert("location", frame=frame)
            target.keyframe_insert("location", frame=frame)
        track = camera.constraints.new("TRACK_TO")
        track.target = self._find(cam["follow"])[0].obj if "follow" in cam else target
        track.track_axis, track.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
        if "blur" in cam or "focus" in cam:
            data.dof.use_dof = True
            data.dof.focus_object = self._find(cam["focus"])[0].obj if "focus" in cam else track.target
            data.dof.aperture_fstop = cam.get("blur", 2.8)

    def _auto_path(self, cam, data, width, height):
        """Keep every subject corner in frame for the whole orbit."""
        items = self._find(cam["on"]) if "on" in cam else self.items
        points = [p for i in items for p in i.points()] or [self.low, self.high]
        low = Vector([min(p[i] for p in points) for i in range(3)])
        high = Vector([max(p[i] for p in points) for i in range(3)])
        middle = (low + high) / 2
        sensor = data.sensor_width / 2 / data.lens  # fits the longer side
        tan_x = sensor * min(1, width / height)
        tan_y = sensor * min(1, height / width)
        azimuth, elevation = VIEWS[cam.get("view", "hero")]
        orbit = cam.get("orbit", 0)

        def direction(u):
            a, e = math.radians(azimuth + orbit * (u - 0.5)), math.radians(elevation)
            return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))

        distance = 0
        for step in range(9):
            back = direction(step / 8)
            right = Vector((0, 0, 1)).cross(back).normalized()
            up = back.cross(right)
            for p in points:
                d = p - middle
                distance = max(distance, abs(d.dot(right)) / tan_x + d.dot(back),
                               abs(d.dot(up)) / tan_y + d.dot(back))
        distance = distance * 1.2 / cam.get("zoom", 1)
        push = cam.get("push", 0)
        floor = 0.15 if self.shot.get("floor", self.film.get("floor", True)) else -1e9

        def path(u):
            # push 0.3 ends 30% closer; a negative push pulls back to the framed distance
            factor = 1 - push * u if push >= 0 else 1 + push * (1 - u)
            where = middle + direction(u) * distance * max(0.05, factor)
            where.z = max(where.z, floor)
            return where, middle
        return path

    # physics -----------------------------------------------------------------
    def _physics(self):
        scene = self.scene
        bpy.ops.rigidbody.world_add()
        scene.rigidbody_world.point_cache.frame_end = self.frames
        bodies = [(i.obj, i.thing["physics"]) for i in self.items if i.thing.get("physics")]
        if self.floor:
            bodies.append((self.floor, "solid"))
        for obj, kind in bodies:
            with bpy.context.temp_override(object=obj, active_object=obj, selected_objects=[obj]):
                bpy.ops.rigidbody.object_add(type="ACTIVE" if kind == "fall" else "PASSIVE")
            body = obj.rigid_body
            shape = next((s for i in self.items if i.obj == obj for s in SHAPES if s in i.thing), "floor")
            uniform = max(obj.scale) - min(obj.scale) < 1e-6
            body.collision_shape = {"ball": "SPHERE" if uniform else "CONVEX_HULL", "box": "BOX",
                                    "ring": "MESH", "floor": "BOX", "text": "CONVEX_HULL",
                                    "image": "BOX"}.get(shape, "CONVEX_HULL")
            body.friction, body.restitution = 0.5, 0.35
            body.use_margin, body.collision_margin = True, 0.001
        bpy.ops.ptcache.bake_all(bake=True)
        falling = [i for i in self.items if i.thing.get("physics") == "fall"]
        for item in falling:
            item.states = []
        sample = {1 + round(self.frames * u) for u in (0.25, 0.5, 0.75)} | {self.frames}
        for frame in range(1, self.frames + 1):  # the solver has to be stepped in order
            self.scene.frame_set(frame)
            if frame in sample:
                for item in falling:
                    item.states.append(item.obj.matrix_world.copy())
        self.scene.frame_set(1)

    # feedback ----------------------------------------------------------------
    def warnings(self):
        """Framing problems in words, so nobody has to look at an image to find them."""
        found = {}
        for u in (0.5, 0.8):
            self.scene.frame_set(1 + round(u * (self.frames - 1)))
            for item in self.items:
                world = item.obj.matrix_world
                if max(world.to_scale()) < 0.01:
                    continue
                seen = [world_to_camera_view(self.scene, self.camera, world @ c) for c in item.corners]
                inside = [0 <= p.x <= 1 and 0 <= p.y <= 1 and p.z > 0 for p in seen]
                xs, ys = [p.x for p in seen], [p.y for p in seen]
                behind = all(p.z <= 0 for p in seen)
                if behind or max(xs) < 0 or min(xs) > 1 or max(ys) < 0 or min(ys) > 1:
                    problem = "is off screen"
                elif "text" in item.thing and not all(inside):
                    problem = "is cut off by the frame edge"
                else:
                    continue
                name = item.label.split("[")[0]
                found.setdefault((name, problem), (u * self.shot["time"], set()))[1].add(item.label)
        return [f"{self.shot['name']}: {name}{f' ({len(which)} pieces)' if len(which) > 1 else ''} "
                f"{problem} at {sec:.1f}s" for (name, problem), (sec, which) in found.items()]
