# The red pawns sink through the floor one after another.
import bpy

for part in ("gone_body", "gone_head"):
    pawns = sorted((o for o in bpy.data.objects if o.name.split(".")[0] == part), key=lambda o: o.name)
    for i, pawn in enumerate(pawns):
        start = (1.1 + i * 0.05) * fps  # noqa: F821  (fps is provided by blendshot)
        for frame, z in ((start, 0), (start + 0.4 * fps, -1.5)):  # noqa: F821
            pawn.delta_location.z = z
            pawn.keyframe_insert("delta_location", frame=frame)
