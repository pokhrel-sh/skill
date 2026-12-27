---
name: inspect-3d-assets-from-multiple-angles
description: Render a 3D asset from twelve fixed views in beauty, clay, face-direction, wireframe and UV-checker modes, then look at the images before claiming it is finished. Use after generating, converting, importing or repairing any model, when only a front view was checked, or when an export succeeded but nobody has seen it. Not for scoring realism; see critique-3d-model-realism.
license: MIT
metadata:
  subcategory: production
  technologies: blender, python
  stage: test
  level: junior
  environment: blender 4.2 or later
  tools: blender
  outputs: per-view renders, contact sheets, views.json, written findings
  related: critique-3d-model-realism, validate-and-repair-gltf-files, automate-headless-blender-pipelines, set-up-lookdev-turntables, clean-broken-meshes
  version: '1.0'
  provenance: original
---

# Inspect 3D assets from multiple angles

An exit code of 0 says a file was written. Missing backs, flipped faces, floating parts and stretched textures are visible only in pictures taken from places nobody modelled for.

## Workflow

1. **Render the exported file, not the working scene**, so exporter losses are included.

   ```bash
   blender -b --factory-startup --python-exit-code 1 --python scripts/render_views.py -- \
     --input asset.glb --out review --modes beauty,clay,facing,wire,checker
   ```

   Tested on Blender 5.3. It reads `.blend`, glTF, FBX, OBJ, STL, PLY and USD, never changes the input, and refuses a non-empty output folder without `--force`. Add `--engine cycles` on machines without a GPU. Use `-- --help` for all options.
2. **Read `views.json` first**: dimensions, triangle count, objects without UVs, missing images. A chair 90 units tall needs no visual inspection to fail.
3. **Open each `sheet_MODE.png` and look at it.** Order is left to right, top to bottom, as listed in `views.json`: front, clockwise around to front-left, then top, bottom, low front, grazing.
4. **Use each mode for its own question:**

   | Mode | Question | Failure looks like |
   |---|---|---|
   | beauty | Materials assigned, parts attached, resting on the ground? | White or black parts, shadow detached from the base |
   | clay | Is the form clean? | Dark smudges, dents, faceting on curves |
   | facing | Do faces point outward? | Red areas on a solid object |
   | wire | Is density where it is needed? | Solid black patches, long thin triangles |
   | checker | Are UVs even? | Stretched, tiny or mirrored squares |

5. **Move in on anything doubtful**, and on faces, hands, logos and joins regardless:

   ```bash
   blender -b --factory-startup --python-exit-code 1 --python scripts/render_views.py -- \
     --input asset.glb --out review_face --zoom 5 --target 0,0,1.6 --views front,40:0,320:0 --size 1024
   ```

6. **Write findings as view, location, defect**, for example "back_left: gap between strap and buckle". "Looks good" is not a finding.
7. **Fix, export, and render every view again.** Repairs to one side regularly break another.

## Pitfalls

- **Blender shows back faces normally in beauty mode.** In testing, a box with two flipped faces looked perfect there and red in `facing`.
- **Reviewing thumbnails only.** A 160-pixel tile hides seams. Open individual views at full size for the final pass.
- **One large outlier shrinks the subject.** If the asset fills a small part of each tile, look for a stray object far away before zooming.
- **A static pose proves nothing about animation.** Render extremes of each clip separately.
- **Animated, driven or simulated files** are captured at the current frame only.
- **The neutral studio is not the target renderer.** Transparency, subsurface and vertex colours still need a look in the real engine.

## Verify

- Number of images equals views times modes, plus one sheet per mode.
- Findings exist for every view, with "no defect seen" written explicitly where that is true.
- Reference photos or concept art were compared at the same angle, using `--lens` to match the focal length.
- State which views, modes and engine checks were not done.

## References

- [Blender command-line arguments](https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html)
- [Geometry node used for face direction](https://docs.blender.org/manual/en/latest/render/shader_nodes/input/geometry.html)
- [Displays, views and view transforms](https://docs.blender.org/manual/en/latest/render/color_management/displays_views.html)
