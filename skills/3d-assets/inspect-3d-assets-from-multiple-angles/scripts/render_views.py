"""Render one 3D asset from many fixed angles and in several diagnostic modes.

Run inside Blender (written for 4.2 or later, tested on 5.3); arguments go after the bare double dash:

    blender -b --factory-startup --python-exit-code 1 --python render_views.py -- \
        --input asset.glb --out review/

Reads .blend .glb .gltf .fbx .obj .stl .ply .usd .usda .usdc .usdz. The input is never
modified. Each mode also gets a contact sheet, sheet_MODE.png, ordered left to right and
top to bottom as listed in views.json.

Modes
  beauty   the asset's own materials under neutral lighting, on a ground plane
  clay     one grey material and a raking light: silhouette, dents, shading errors
  facing   green = front face, red = back face seen by the camera (flipped or open)
  wire     evaluated triangles over grey: density and long thin triangles
  checker  UV grid on the active UV map: stretching, mirroring, density changes
"""
import argparse
import json
import math
import pathlib
import sys

import bpy
from mathutils import Vector

# azimuth, elevation in degrees. Azimuth 0 looks at the -Y side, Blender's Front view,
# which is also where a glTF asset's +Z front lands after import.
VIEWS = {
    "front": (0, 5), "front_right": (40, 20), "right": (90, 5), "back_right": (140, 20),
    "back": (180, 5), "back_left": (220, 20), "left": (270, 5), "front_left": (320, 20),
    "top": (0, 89.9), "bottom": (0, -89.9), "low_front": (25, -8), "grazing": (65, 3),
}
MODES = ("beauty", "clay", "facing", "wire", "checker")
MESHLIKE = {"MESH", "CURVE", "SURFACE", "META", "FONT"}


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser(prog="render_views.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input", required=True, type=pathlib.Path)
    p.add_argument("--out", required=True, type=pathlib.Path)
    p.add_argument("--views", default=",".join(VIEWS), help="comma list of names, or AZIMUTH:ELEVATION pairs")
    p.add_argument("--modes", default="beauty,clay,facing", help="comma list from: " + ", ".join(MODES))
    p.add_argument("--size", type=int, default=640, help="pixels per side of each view")
    p.add_argument("--engine", choices=["eevee", "cycles"], default="eevee",
                   help="eevee needs a GPU context; cycles also runs on CPU-only machines")
    p.add_argument("--samples", type=int, default=32)
    p.add_argument("--lens", type=float, default=85.0, help="focal length in mm; match a reference photo here")
    p.add_argument("--zoom", type=float, default=1.0, help="above 1 moves in for detail shots")
    p.add_argument("--target", help="X,Y,Z to look at, instead of the bounding box centre")
    p.add_argument("--view-transform", default="Khronos PBR Neutral", help="falls back to Standard if absent")
    p.add_argument("--force", action="store_true", help="allow writing into a non-empty output directory")
    return p.parse_args(argv)


def load(path):
    ext = path.suffix.lower()
    if ext == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(path))
        return
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    f = str(path)
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=f)
    elif ext == ".fbx":
        try:
            bpy.ops.wm.fbx_import(filepath=f)  # native importer, Blender 4.5 and later
        except AttributeError:
            bpy.ops.import_scene.fbx(filepath=f)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=f)
    elif ext == ".stl":
        bpy.ops.wm.stl_import(filepath=f)
    elif ext == ".ply":
        bpy.ops.wm.ply_import(filepath=f)
    elif ext in (".usd", ".usda", ".usdc", ".usdz"):
        bpy.ops.wm.usd_import(filepath=f)
    else:
        raise SystemExit(f"unsupported extension {ext}")


def bounds_and_counts():
    """World bounds and triangle count of everything that renders, including instances."""
    deps = bpy.context.evaluated_depsgraph_get()
    lo, hi, tris, uvless = Vector((math.inf,) * 3), Vector((-math.inf,) * 3), 0, set()
    cache = {}
    for inst in deps.object_instances:
        ob = inst.object
        if ob.type not in MESHLIKE or ob.original.hide_render:
            continue
        # to_mesh is per object data, so measure each evaluated object once
        key = ob.data.as_pointer() if ob.data else ob.as_pointer()
        if key not in cache:
            me = ob.to_mesh()
            if me is None:
                continue
            me.calc_loop_triangles()
            cache[key] = ([v.co.copy() for v in me.vertices], len(me.loop_triangles))
            if not me.uv_layers:
                uvless.add(ob.original.name)
            ob.to_mesh_clear()
        points, count = cache[key]
        tris += count
        m = inst.matrix_world.copy()
        for co in points:
            w = m @ co
            for i in range(3):
                lo[i] = min(lo[i], w[i])
                hi[i] = max(hi[i], w[i])
    if tris == 0:
        raise SystemExit("no renderable faces in the input")
    return lo, hi, tris, sorted(uvless)


def node_material(name, build):
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(build(tree), out.inputs["Surface"])
    return mat


def principled(tree, colour, roughness):
    n = tree.nodes.new("ShaderNodeBsdfPrincipled")
    n.inputs["Base Color"].default_value = (*colour, 1)
    n.inputs["Roughness"].default_value = roughness
    return n


def emission(tree, colour):
    n = tree.nodes.new("ShaderNodeEmission")
    n.inputs["Color"].default_value = (*colour, 1)
    return n


def mix(tree, factor, a, b):
    n = tree.nodes.new("ShaderNodeMixShader")
    tree.links.new(factor, n.inputs[0])
    tree.links.new(a.outputs[0], n.inputs[1])
    tree.links.new(b.outputs[0], n.inputs[2])
    return n.outputs[0]


def make_overrides():
    def clay(t):
        return principled(t, (0.42, 0.42, 0.42), 0.55).outputs[0]

    def facing(t):
        geo = t.nodes.new("ShaderNodeNewGeometry")
        return mix(t, geo.outputs["Backfacing"], emission(t, (0.05, 0.45, 0.1)), emission(t, (0.9, 0.02, 0.02)))

    def wire(t):
        w = t.nodes.new("ShaderNodeWireframe")
        w.use_pixel_size = True
        w.inputs[0].default_value = 1.0
        return mix(t, w.outputs[0], principled(t, (0.5, 0.5, 0.5), 0.8), emission(t, (0, 0, 0)))

    def checker(t):
        img = bpy.data.images.new("uv_grid", 1024, 1024)
        img.generated_type = "COLOR_GRID"
        tex = t.nodes.new("ShaderNodeTexImage")
        tex.image = img
        bsdf = principled(t, (1, 1, 1), 0.9)
        t.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        return bsdf.outputs[0]

    return {"clay": node_material("rv_clay", clay), "facing": node_material("rv_facing", facing),
            "wire": node_material("rv_wire", wire), "checker": node_material("rv_checker", checker)}


def direction(az, el):
    a, e = math.radians(az), math.radians(el)
    return Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))


def add_sun(name, energy, angle):
    data = bpy.data.lights.new(name, "SUN")
    data.energy, data.angle = energy, math.radians(angle)
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def aim(ob, vec):
    ob.rotation_euler = vec.to_track_quat("Z", "Y").to_euler()


def parse_views(text):
    out = []
    for item in filter(None, (s.strip() for s in text.split(","))):
        if item in VIEWS:
            out.append((item, *VIEWS[item]))
        elif ":" in item:
            az, el = (float(x) for x in item.split(":"))
            out.append((f"az{az:g}_el{el:g}", az, max(-89.9, min(89.9, el))))
        else:
            raise SystemExit(f"unknown view {item}; known: {', '.join(VIEWS)}")
    return out


def contact_sheet(files, size, target):
    import numpy as np  # bundled with Blender
    cols = math.ceil(math.sqrt(len(files)))
    rows = math.ceil(len(files) / cols)
    sheet = np.ones((rows * size, cols * size, 4), dtype=np.float32)
    for i, f in enumerate(files):
        img = bpy.data.images.load(str(f))
        px = np.empty(size * size * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        r, c = divmod(i, cols)
        top = (rows - 1 - r) * size  # image rows start at the bottom
        sheet[top:top + size, c * size:(c + 1) * size] = px.reshape(size, size, 4)
        bpy.data.images.remove(img)
    out = bpy.data.images.new("sheet", cols * size, rows * size)
    out.pixels.foreach_set(sheet.ravel())
    out.filepath_raw, out.file_format = str(target), "PNG"
    out.save()
    bpy.data.images.remove(out)


def main():
    args = parse_args()
    src, out = args.input.resolve(), args.out.resolve()
    if not src.is_file():
        raise SystemExit(f"no such file: {src}")
    modes = [m.strip() for m in args.modes.split(",") if m.strip()]
    if set(modes) - set(MODES):
        raise SystemExit(f"unknown mode: {', '.join(sorted(set(modes) - set(MODES)))}")
    views = parse_views(args.views)
    if out.exists() and any(out.iterdir()) and not args.force:
        raise SystemExit(f"{out} is not empty; pass --force to write there")
    out.mkdir(parents=True, exist_ok=True)

    load(src)
    scene, layer = bpy.context.scene, bpy.context.view_layer
    for ob in scene.objects:
        if ob.type == "LIGHT":  # the asset's own lights would make reviews incomparable
            ob.hide_render = True
    lo, hi, tris, uvless = bounds_and_counts()
    dims, centre = hi - lo, (lo + hi) / 2
    radius = max(dims.length / 2, 1e-6)
    look = Vector([float(x) for x in args.target.split(",")]) if args.target else centre

    r = scene.render
    r.resolution_x = r.resolution_y = args.size
    r.resolution_percentage = 100
    r.image_settings.file_format = "PNG"
    r.film_transparent = False
    r.use_compositing = r.use_sequencer = False
    if args.engine == "cycles":
        r.engine = "CYCLES"
        scene.cycles.samples = args.samples
    else:
        try:
            r.engine = "BLENDER_EEVEE"
        except TypeError:
            r.engine = "BLENDER_EEVEE_NEXT"  # the identifier in 4.2 to 4.5
        scene.eevee.taa_render_samples = args.samples

    world = bpy.data.worlds.new("rv_world")
    if world.node_tree is None:
        world.use_nodes = True
    background = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    scene.world = world

    cam_data = bpy.data.cameras.new("rv_cam")
    cam_data.lens, cam_data.sensor_width = args.lens, 36.0
    distance = 1.08 * radius / math.sin(cam_data.angle / 2) / args.zoom
    cam_data.clip_start, cam_data.clip_end = max(distance / 1000, 1e-5), distance + radius * 50
    cam = bpy.data.objects.new("rv_cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    key, fill = add_sun("rv_key", 3.0, 6), add_sun("rv_fill", 0.8, 40)

    s = radius * 12
    plane = bpy.data.meshes.new("rv_ground")
    plane.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    plane.materials.append(node_material("rv_ground", lambda t: principled(t, (0.3, 0.3, 0.3), 0.9).outputs[0]))
    ground = bpy.data.objects.new("rv_ground", plane)
    ground.location = (centre.x, centre.y, lo.z - radius * 0.0005)
    scene.collection.objects.link(ground)

    overrides = make_overrides()
    for mode in modes:
        layer.material_override = overrides.get(mode)
        # Diagnostic colours must not be tone mapped
        scene.view_settings.view_transform = "Standard"
        if mode == "beauty":
            try:
                scene.view_settings.view_transform = args.view_transform
            except TypeError:
                print(f"view transform {args.view_transform!r} is missing, using Standard")
        scene.view_settings.look = "None"
        background.inputs["Color"].default_value = (0.5, 0.5, 0.5, 1)
        background.inputs["Strength"].default_value = 0.25 if mode == "clay" else 0.8
        fill.hide_render = mode == "clay"
        files = []
        for name, az, el in views:
            d = direction(az, el)
            cam.location = look + d * distance
            aim(cam, d)
            aim(key, direction(az - (70 if mode == "clay" else 45), 25 if mode == "clay" else 45))
            aim(fill, direction(az + 60, 20))
            ground.hide_render = mode != "beauty" or el <= 0
            f = out / f"{mode}_{name}.png"
            r.filepath = str(f)
            bpy.ops.render.render(write_still=True)
            files.append(f)
        contact_sheet(files, args.size, out / f"sheet_{mode}.png")

    report = {
        "input": src.name, "blender": bpy.app.version_string, "engine": r.engine,
        "dimensions_blender_units": [round(x, 5) for x in dims],
        "min": [round(x, 5) for x in lo], "max": [round(x, 5) for x in hi],
        "triangles_evaluated": tris, "objects_without_uvs": uvless,
        "missing_images": sorted(i.name for i in bpy.data.images
                                 if i.source == "FILE" and not i.packed_file
                                 and not pathlib.Path(bpy.path.abspath(i.filepath)).exists()),
        "lens_mm": args.lens, "zoom": args.zoom, "modes": modes,
        "views": [{"name": n, "azimuth": a, "elevation": e} for n, a, e in views],
    }
    (out / "views.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
