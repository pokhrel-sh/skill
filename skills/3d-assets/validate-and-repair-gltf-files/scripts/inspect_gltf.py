#!/usr/bin/env python3
"""Inspect a .glb or .gltf without dependencies. Read-only.

Complements the Khronos validator, which checks conformance: this reports what conformance
does not cover (world size, triangle and draw counts, texture memory, node scale) and
re-checks the binary data most often broken by exporters and hand edits.

    python3 inspect_gltf.py asset.glb
    python3 inspect_gltf.py asset.gltf --json
    python3 inspect_gltf.py asset.glb --max-triangles 50000 --max-texture 2048 --max-size 10

Exit status: 0 no errors, 1 errors found or a --max limit exceeded, 2 unreadable file.
Geometry behind Draco or meshopt compression is not decoded; those primitives are counted
from accessor metadata and listed as unchecked.
"""
import argparse
import base64
import collections
import json
import math
import pathlib
import struct
import sys
import urllib.parse

COMPONENT = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}
NORMALISE = {5120: 127, 5121: 255, 5122: 32767, 5123: 65535}
IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
COMPRESSED = {"KHR_draco_mesh_compression", "EXT_meshopt_compression", "KHR_meshopt_compression"}


class Unreadable(Exception):
    pass


def read_container(path):
    data = path.read_bytes()
    if data[:4] != b"glTF":
        try:
            return json.loads(data.decode("utf-8-sig")), None, []
        except ValueError as e:
            raise Unreadable(f"neither GLB nor JSON: {e}")
    if len(data) < 20:
        raise Unreadable("GLB is shorter than its header")
    _, version, length = struct.unpack_from("<4sII", data)
    notes = []
    if version != 2:
        raise Unreadable(f"GLB container version {version}, expected 2")
    if length != len(data):
        notes.append(f"GLB header says {length} bytes, the file has {len(data)}: truncated or padded transfer")
    offset, doc, blob = 12, None, None
    while offset + 8 <= len(data):
        size, kind = struct.unpack_from("<II", data, offset)
        chunk = data[offset + 8:offset + 8 + size]
        if len(chunk) != size:
            notes.append(f"chunk at byte {offset} is cut short")
        if size % 4:
            notes.append(f"chunk at byte {offset} is not a multiple of 4 bytes")
        if kind == 0x4E4F534A and doc is None:
            try:
                doc = json.loads(chunk)
            except ValueError as e:
                raise Unreadable(f"JSON chunk does not parse: {e}")
        elif kind == 0x004E4942 and blob is None:
            blob = chunk
        offset += 8 + size
    if doc is None:
        raise Unreadable("no JSON chunk")
    return doc, blob, notes


def image_size(b):
    """(format, width, height, mip levels) from a header; None when unrecognised."""
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return ("png", *struct.unpack(">II", b[16:24]), 0)
    if b[:12] == b"\xabKTX 20\xbb\r\n\x1a\n":
        w, h = struct.unpack_from("<II", b, 20)
        return "ktx2", w, h, struct.unpack_from("<I", b, 40)[0]
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP":
        if b[12:16] == b"VP8X":
            return "webp", 1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little"), 0
        if b[12:16] == b"VP8L":
            v = struct.unpack_from("<I", b, 21)[0]
            return "webp", (v & 0x3FFF) + 1, ((v >> 14) & 0x3FFF) + 1, 0
        w, h = struct.unpack_from("<HH", b, 26)
        return "webp", w & 0x3FFF, h & 0x3FFF, 0
    if b[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(b):
            if b[i] != 0xFF:
                i += 1
                continue
            marker = b[i + 1]
            if marker == 0xFF:
                i += 1
            elif 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack_from(">HH", b, i + 5)
                return "jpeg", w, h, 0
            elif marker == 0x01 or 0xD0 <= marker <= 0xD9:
                i += 2
            else:
                i += 2 + struct.unpack_from(">H", b, i + 2)[0]
    return None


def multiply(a, b):
    """Column-major 4x4 product a*b."""
    return [sum(a[k * 4 + r] * b[c * 4 + k] for k in range(4)) for c in range(4) for r in range(4)]


def local_matrix(node):
    if "matrix" in node:
        return node["matrix"]
    x, y, z, w = node.get("rotation", [0, 0, 0, 1])
    sx, sy, sz = node.get("scale", [1, 1, 1])
    t = node.get("translation", [0, 0, 0])
    return [(1 - 2 * (y * y + z * z)) * sx, 2 * (x * y + z * w) * sx, 2 * (x * z - y * w) * sx, 0,
            2 * (x * y - z * w) * sy, (1 - 2 * (x * x + z * z)) * sy, 2 * (y * z + x * w) * sy, 0,
            2 * (x * z + y * w) * sz, 2 * (y * z - x * w) * sz, (1 - 2 * (x * x + y * y)) * sz, 0,
            *t, 1]


def determinant(m):
    return (m[0] * (m[5] * m[10] - m[6] * m[9]) - m[4] * (m[1] * m[10] - m[2] * m[9])
            + m[8] * (m[1] * m[6] - m[2] * m[5]))


class Inspector:
    def __init__(self, path):
        self.path = path
        self.doc, self.blob, notes = read_container(path)
        self.errors, self.warnings, self.info = list(notes), [], {}
        self.unchecked, self.buffers = [], {}

    def get(self, key):
        return self.doc.get(key, [])

    def resource(self, uri, label):
        if uri.startswith("data:"):
            head, _, body = uri.partition(",")
            return base64.b64decode(body) if head.endswith(";base64") else urllib.parse.unquote_to_bytes(body)
        if "://" in uri:
            self.warnings.append(f"{label}: remote URI not fetched")
            return None
        target = self.path.parent / urllib.parse.unquote(uri)
        if not target.is_file():
            self.errors.append(f"{label}: missing file {uri}")
            return None
        return target.read_bytes()

    def buffer(self, i):
        if i not in self.buffers:
            spec = self.get("buffers")[i]
            raw = self.resource(spec["uri"], f"buffer {i}") if "uri" in spec else (self.blob if i == 0 else None)
            if raw is not None and len(raw) < spec["byteLength"]:
                self.errors.append(f"buffer {i}: declares {spec['byteLength']} bytes, only {len(raw)} present")
            self.buffers[i] = raw
        return self.buffers[i]

    def view_bytes(self, i):
        v = self.get("bufferViews")[i]
        raw, start = self.buffer(v["buffer"]), v.get("byteOffset", 0)
        return None if raw is None else raw[start:start + v["byteLength"]]

    def read(self, i):
        """Accessor as a list of tuples, or None when the data cannot be read here."""
        a = self.get("accessors")[i]
        view = self.get("bufferViews")[a["bufferView"]] if "bufferView" in a else None
        if view is None or "sparse" in a or COMPRESSED & set(view.get("extensions", {})):
            return None
        fmt, size = COMPONENT[a["componentType"]]
        n = WIDTH[a["type"]]
        stride = view.get("byteStride", size * n)
        start, count = a.get("byteOffset", 0), a["count"]
        if start + stride * (count - 1) + size * n > view["byteLength"]:
            self.errors.append(f"accessor {i}: reads past the end of its bufferView")
            return None
        raw = self.view_bytes(a["bufferView"])
        if raw is None or len(raw) < view["byteLength"]:
            return None
        s = struct.Struct("<" + fmt * n)
        out = [s.unpack_from(raw, start + k * stride) for k in range(count)]
        if a.get("normalized"):
            d = NORMALISE[a["componentType"]]
            out = [tuple(max(x / d, -1.0) for x in v) for v in out]
        return out

    def primitive(self, label, prim):
        acc, attrs = self.get("accessors"), prim.get("attributes", {})
        if "POSITION" not in attrs:
            self.warnings.append(f"{label}: no POSITION")
            return 0
        pos = acc[attrs["POSITION"]]
        count = acc[prim["indices"]]["count"] if "indices" in prim else pos["count"]
        mode = prim.get("mode", 4)
        tris = count // 3 if mode == 4 else max(count - 2, 0) if mode in (5, 6) else 0
        if "min" not in pos or "max" not in pos:
            self.errors.append(f"{label}: POSITION has no min/max, so viewers cannot frame or cull it")
        self.material_use(label, prim, attrs)
        if COMPRESSED & set(prim.get("extensions", {})):
            self.unchecked.append(label)
            return tris
        if len({acc[a]["count"] for a in attrs.values()}) > 1:
            self.errors.append(f"{label}: attributes have different vertex counts")

        points = self.read(attrs["POSITION"])
        if points is None:
            self.unchecked.append(label)
        else:
            bad = sum(not all(map(math.isfinite, p)) for p in points)
            if bad:
                self.errors.append(f"{label}: {bad} NaN or infinite positions")
            elif "min" in pos and "max" in pos and not pos.get("normalized"):
                lo, hi = [min(c) for c in zip(*points)], [max(c) for c in zip(*points)]
                tol = 1e-4 * max(1e-9, *(h - l for l, h in zip(lo, hi)))
                if any(abs(a - b) > tol for a, b in zip(lo + hi, pos["min"] + pos["max"])):
                    self.errors.append(f"{label}: POSITION min/max do not match the data")
        idx = self.read(prim["indices"]) if "indices" in prim else None
        if idx is not None:
            idx = [i[0] for i in idx]
            if idx and max(idx) >= pos["count"]:
                self.errors.append(f"{label}: index {max(idx)} but only {pos['count']} vertices")
            elif mode == 4 and points:
                same = sum(len({points[i] for i in idx[k:k + 3]}) < 3 for k in range(0, len(idx) - 2, 3))
                if same:
                    self.warnings.append(f"{label}: {same} triangles with coincident corners")
        if "NORMAL" not in attrs:
            self.warnings.append(f"{label}: no NORMAL, so the viewer must shade it flat")
        else:
            normals = self.read(attrs["NORMAL"]) or []
            bad = sum(not abs(math.sqrt(sum(c * c for c in n)) - 1) < 0.02 for n in normals)
            if bad:
                self.warnings.append(f"{label}: {bad} normals are not unit length")

        weights = [self.read(attrs[k]) for k in sorted(attrs) if k.startswith("WEIGHTS_")]
        if weights and all(w is not None for w in weights):
            off = sum(abs(sum(sum(v) for v in row) - 1) > 0.02 for row in zip(*weights))
            if off:
                self.errors.append(f"{label}: {off} vertices whose skin weights do not sum to 1")
        if "WEIGHTS_1" in attrs:
            self.warnings.append(f"{label}: more than 4 influences; many runtimes read only WEIGHTS_0")
        return tris

    def material_use(self, label, prim, attrs):
        if "material" not in prim:
            self.warnings.append(f"{label}: no material")
            return
        mat = self.get("materials")[prim["material"]]
        for slot, info in texture_slots(mat):
            channel = info.get("extensions", {}).get("KHR_texture_transform", {}).get("texCoord", info.get("texCoord", 0))
            if f"TEXCOORD_{channel}" not in attrs:
                self.errors.append(f"{label}: {slot} needs TEXCOORD_{channel}, which the mesh lacks")
        if "normalTexture" in mat and "TANGENT" not in attrs:
            self.warnings.append(f"{label}: normal map without TANGENT; correct only if the viewer derives MikkTSpace")

    def geometry(self):
        self.mesh_tris, self.mesh_prims = [], []
        for i, mesh in enumerate(self.get("meshes")):
            name = mesh.get("name", f"mesh {i}")
            self.mesh_tris.append(sum(self.primitive(f"{name}[{j}]", p) for j, p in enumerate(mesh["primitives"])))
            self.mesh_prims.append(len(mesh["primitives"]))

    def scene(self):
        nodes, scenes = self.get("nodes"), self.get("scenes")
        lo, hi, tris, draws, uses = [math.inf] * 3, [-math.inf] * 3, 0, 0, collections.Counter()
        index = self.doc.get("scene", 0)
        if index >= len(scenes):
            self.warnings.append("no default scene: most viewers show nothing")
            return
        stack, worlds = [(n, IDENTITY) for n in scenes[index].get("nodes", [])], {}
        while stack:
            i, parent = stack.pop()
            if i in worlds:
                self.errors.append(f"node {i} has two parents or sits in a cycle")
                continue
            worlds[i] = multiply(parent, local_matrix(nodes[i]))
            stack += [(c, worlds[i]) for c in nodes[i].get("children", [])]
        for i, world in worlds.items():
            node = nodes[i]
            if "mesh" not in node:
                continue
            label = node.get("name", f"node {i}")
            m = node["mesh"]
            uses[m] += 1
            tris, draws = tris + self.mesh_tris[m], draws + self.mesh_prims[m]
            if "skin" in node:
                # A skinned mesh ignores its own node. At rest every joint gives about the same matrix.
                skin = self.get("skins")[node["skin"]]
                bind = self.read(skin["inverseBindMatrices"]) if "inverseBindMatrices" in skin else None
                world = multiply(worlds.get(skin["joints"][0], IDENTITY), bind[0] if bind else IDENTITY)
            else:
                axes = [math.sqrt(sum(world[c * 4 + r] ** 2 for r in range(3))) for c in range(3)]
                if min(axes) < 1e-9:
                    self.warnings.append(f"{label}: zero scale")
                elif max(axes) / min(axes) > 1.01:
                    self.warnings.append(f"{label}: non-uniform world scale {[round(a, 4) for a in axes]}")
                if determinant(world) < 0:
                    self.warnings.append(f"{label}: mirrored by negative scale")
            for prim in self.get("meshes")[m]["primitives"]:
                a = self.get("accessors")[prim["attributes"]["POSITION"]] if "POSITION" in prim["attributes"] else {}
                if "min" not in a or "max" not in a:
                    continue
                d = NORMALISE.get(a["componentType"], 1) if a.get("normalized") else 1
                for k in range(8):
                    p = [(a["max"] if k >> j & 1 else a["min"])[j] / d for j in range(3)]
                    for r in range(3):
                        v = sum(world[c * 4 + r] * p[c] for c in range(3)) + world[12 + r]
                        lo[r], hi[r] = min(lo[r], v), max(hi[r], v)
        unused = [i for i in range(len(self.mesh_tris)) if i not in uses]
        if unused:
            self.warnings.append(f"{len(unused)} meshes are not used by the default scene")
        self.info.update(triangles=tris, draw_calls_before_batching=draws, mesh_instances=sum(uses.values()),
                         unique_meshes=len(uses))
        if draws and lo[0] < math.inf:
            self.info["size_metres_xyz"] = [round(h - l, 5) for l, h in zip(lo, hi)]
            self.info["lowest_y"] = round(lo[1], 5)

    def textures(self):
        rows, total = [], 0
        for i, img in enumerate(self.get("images")):
            label = img.get("name") or f"image {i}"
            raw = self.resource(img["uri"], label) if "uri" in img else self.view_bytes(img["bufferView"])
            if raw is None:
                continue
            size = image_size(raw)
            if size is None:
                self.warnings.append(f"{label}: image header not recognised")
                continue
            kind, w, h, levels = size
            if kind == "ktx2":
                # Basis textures transcode to 8 bits per texel on most desktop and mobile GPUs
                gpu = w * h * (4 / 3 if levels != 1 else 1)
                if w % 4 or h % 4:
                    self.errors.append(f"{label}: KTX2 is {w}x{h}, but KHR_texture_basisu needs multiples of 4")
                if levels == 1:
                    self.warnings.append(f"{label}: KTX2 has no mip levels, so it will shimmer at distance")
            else:
                gpu = w * h * 4 * 4 / 3
            total += gpu
            rows.append({"name": label, "format": kind, "width": w, "height": h,
                         "file_kib": round(len(raw) / 1024, 1), "gpu_mib_estimate": round(gpu / 2 ** 20, 2)})
        self.info["textures"] = sorted(rows, key=lambda r: -r["gpu_mib_estimate"])
        self.info["texture_gpu_mib_estimate"] = round(total / 2 ** 20, 2)

    def document(self):
        if not str(self.doc.get("asset", {}).get("version", "")).startswith("2."):
            self.errors.append("asset.version is not 2.x")
        used, required = set(self.doc.get("extensionsUsed", [])), set(self.doc.get("extensionsRequired", []))
        if required - used:
            self.errors.append(f"required but not listed in extensionsUsed: {sorted(required - used)}")
        for i, v in enumerate(self.get("bufferViews")):
            if v.get("byteOffset", 0) + v["byteLength"] > self.get("buffers")[v["buffer"]]["byteLength"]:
                self.errors.append(f"bufferView {i}: extends past its buffer")
        for i, skin in enumerate(self.get("skins")):
            if len(skin["joints"]) > 256:
                self.warnings.append(f"skin {i}: {len(skin['joints'])} joints; check the runtime's bone limit")
        self.info.update(generator=self.doc.get("asset", {}).get("generator"),
                         copyright=self.doc.get("asset", {}).get("copyright"),
                         extensions_used=sorted(used), extensions_required=sorted(required),
                         materials=len(self.get("materials")), skins=len(self.get("skins")),
                         animations=[a.get("name") for a in self.get("animations")])

    def run(self):
        self.document()
        self.geometry()
        self.scene()
        self.textures()
        if self.unchecked:
            self.info["geometry_not_checked"] = self.unchecked


def texture_slots(mat, prefix=""):
    """Every textureInfo in a material, including those inside extensions."""
    for key, value in mat.items():
        if isinstance(value, dict):
            if key.endswith("Texture") and "index" in value:
                yield prefix + key, value
            elif key != "extras":
                yield from texture_slots(value, prefix + key + ".")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=pathlib.Path)
    ap.add_argument("--json", action="store_true", help="print the whole report as JSON")
    ap.add_argument("--max-triangles", type=int)
    ap.add_argument("--max-draws", type=int)
    ap.add_argument("--max-texture", type=int, help="largest allowed texture edge in pixels")
    ap.add_argument("--max-size", type=float, help="largest allowed world dimension in metres")
    args = ap.parse_args()
    try:
        g = Inspector(args.file)
        g.run()
    except (OSError, Unreadable) as e:
        print(f"UNREADABLE {args.file}: {e}", file=sys.stderr)
        return 2
    except (KeyError, IndexError, TypeError, struct.error) as e:
        print(f"UNREADABLE {args.file}: broken reference or missing field ({type(e).__name__}: {e})", file=sys.stderr)
        return 2
    i = g.info
    edges = [max(t["width"], t["height"]) for t in i["textures"]]
    for name, value, limit in [("triangles", i.get("triangles", 0), args.max_triangles),
                               ("draw calls", i.get("draw_calls_before_batching", 0), args.max_draws),
                               ("texture edge", max(edges, default=0), args.max_texture),
                               ("size in metres", max(i.get("size_metres_xyz", [0])), args.max_size)]:
        if limit is not None and value > limit:
            g.errors.append(f"{name} {value} exceeds the limit {limit}")
    if args.json:
        print(json.dumps({"file": args.file.name, "errors": g.errors, "warnings": g.warnings, **i}, indent=2))
    else:
        for key, value in i.items():
            if key == "textures":
                for t in value:
                    print(f"  texture {t['name']}: {t['format']} {t['width']}x{t['height']}, "
                          f"{t['file_kib']} KiB file, ~{t['gpu_mib_estimate']} MiB GPU")
            else:
                print(f"{key}: {value}")
        for e in g.errors:
            print("ERROR", e)
        for w in g.warnings:
            print("WARN ", w)
        print(f"{len(g.errors)} errors, {len(g.warnings)} warnings")
    return 1 if g.errors else 0


if __name__ == "__main__":
    sys.exit(main())
