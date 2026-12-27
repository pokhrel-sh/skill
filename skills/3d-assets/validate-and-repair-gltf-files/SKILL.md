---
name: validate-and-repair-gltf-files
description: Check .glb and .gltf files for spec violations, broken buffers, wrong scale, missing tangents or UVs and texture memory cost, then fix them at the right layer. Use when a model fails to load, shows nothing, appears 100 times too big, works in one viewer only, or the Khronos validator prints errors. Not for damaged topology; see clean-broken-meshes.
license: MIT
metadata:
  subcategory: interchange
  technologies: gltf, python
  stage: debug
  level: mid
  environment: any
  tools: python 3, gltf-transform
  outputs: validation report, repaired file, before and after renders
  related: convert-fbx-to-gltf-faithfully, inspect-3d-assets-from-multiple-angles, compress-gltf-textures-with-ktx2, fix-normal-map-problems, enforce-3d-asset-standards
  version: '1.0'
  provenance: original
---

# Validate and repair glTF files

Three separate questions: does the file conform, does it contain what you expect, and does it look right. A validator answers only the first.

## Workflow

1. **Keep the original** and note which tool wrote it (`asset.generator`). A defect that repeats belongs to the exporter settings, not to this file.
2. **Run the official validator** for conformance:

   ```bash
   npm install --global @gltf-transform/cli
   gltf-transform validate model.glb
   ```

3. **Run the bundled inspector** for content. It needs only Python 3 and never writes:

   ```bash
   python3 scripts/inspect_gltf.py model.glb
   python3 scripts/inspect_gltf.py model.glb --json --max-triangles 50000 --max-texture 2048 --max-size 10
   ```

   It reports world size in metres, triangles, draw calls, GPU texture estimate, copyright and extensions. It also flags NaN positions, wrong bounds, out-of-range indices, skin weights that do not sum to 1, textures that need a missing UV set, and mirrored or uneven scale. Exit code 1 means errors or an exceeded limit, 2 an unreadable file. Draco and meshopt geometry is not decoded and is listed as unchecked.
4. **Match the symptom:**

   | Symptom | Look at |
   |---|---|
   | Empty scene, no error | `size_metres_xyz` very large or tiny, or no default scene |
   | Loads in one viewer only | `extensions_required`: Draco, meshopt, KTX2 or WebP decoder missing |
   | Disappears at some angles | Wrong POSITION min/max, so culling uses bad bounds |
   | Black or flat shading | Missing NORMAL, or a normal map without tangents |
   | Parse error after download | GLB length differs from the header: truncated, or served as text |

5. **Fix at the earliest layer you control**: source scene and export settings first, scripted transform second, manual JSON editing last.
6. **Apply small repairs with a tool that rewrites buffers consistently**: `gltf-transform tangents`, `dedup`, `prune`, `metalrough` for old specular-glossiness files, `copy` to normalise the container.
7. **Validate again after every compression step**, since decoding support, bounds and names can all change.

## Pitfalls

- **Editing JSON inside a GLB by hand** without updating both the chunk length and the 4-byte padding makes the file unreadable.
- **A skinned mesh ignores its own node transform.** Scaling that node to fix size does nothing; scale the skeleton root or re-export.
- **`optimize` is not a repair command.** It joins nodes and merges materials, which hides the cause and breaks code that finds nodes by name.
- **Unknown extension warnings are not failures.** The validator reports extensions it has not implemented, such as `KHR_texture_basisu`, as unsupported by itself.
- **A `.gltf` that works locally and fails online** usually has a case mismatch or spaces in external file names.
- **Treat files from strangers as hostile input.** Counts and offsets can be crafted to exhaust memory, so check in an isolated process.

## Verify

- The validator reports zero errors, and each remaining warning has a written reason.
- Inspector values match the source: size within 1%, same triangle count, expected clips.
- Render the repaired file with `inspect-3d-assets-from-multiple-angles` and look at every view beside the source.
- Load it in the target runtime and in one unrelated viewer.

## References

- [glTF 2.0 specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html)
- [Validator issue codes](https://github.com/KhronosGroup/glTF-Validator/blob/main/ISSUES.md)
- [Khronos sample assets](https://github.com/KhronosGroup/glTF-Sample-Assets)
