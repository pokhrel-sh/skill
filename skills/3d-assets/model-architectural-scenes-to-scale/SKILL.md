---
name: model-architectural-scenes-to-scale
description: Model rooms and buildings at true dimensions with believable construction detail, so furniture, light and camera all agree. Use when an interior looks like a dollhouse or a warehouse, light leaks at wall corners, an imported CAD plan arrives at the wrong size, or walls flicker far from the origin. Not for reusable snap-together pieces; see build-modular-environment-kits.
license: MIT
metadata:
  subcategory: modeling
  technologies: blender, gltf
  stage: implement
  level: mid
  environment: blender
  tools: blender, cad or survey drawings
  outputs: scaled building model, dimension checks, eye-level renders
  related: build-modular-environment-kits, build-cad-geometry-kernels, author-pbr-materials, critique-3d-model-realism, set-up-lookdev-turntables
  version: '1.0'
  provenance: original
---

# Model architectural scenes to scale

People have spent their lives in rooms and notice a door 10 cm too short without knowing why. Scale comes from measured parts plus construction logic.

## Discover

- Find the drawing's units and one written dimension. A plan drawn in millimetres and read as metres is 1,000 times too large; inches read as centimetres is off by 2.54.
- Ask for ceiling heights and section drawings. Floor plans alone force guesses on everything vertical.
- Check survey coordinates. CAD files placed on a national grid sit hundreds of kilometres from the origin, where 32-bit floats jitter.

## Workflow

1. **Work with one unit equal to one metre and leave the unit scale at 1.** Blender's glTF exporter writes raw Blender units and ignores Unit Scale, so a scene that only displays correctly exports wrong.
2. **Move the building to the origin** and record the offset and true north for later sun studies.
3. **Extrude walls with real thickness.** Exterior walls are commonly 200-400 mm and interior partitions 75-150 mm. Single-plane walls leak light and give windows no reveal.
4. **Place scale anchors early**: a door leaf around 2,000-2,100 mm high, a worktop near 900 mm, a seat near 450 mm, light switches near 1,000-1,200 mm depending on the country, and a 1.7 m human figure.
5. **Set stairs by rule**: twice the rise plus the going lands between about 600 and 640 mm, with every riser equal. Local codes set limits, so check them if the design is real.
6. **Add the joints between materials**: skirting, door linings, window sills and a 3-10 mm shadow gap where surfaces meet. Real buildings hide tolerance there, and their absence is what reads as computer-generated.
7. **Chamfer exposed edges by 1-3 mm.** Plaster corners are slightly round; worktops and timber more so.
8. **Light with sources that exist**: sun direction from latitude, date and north; ceiling fixtures at real output and colour temperature.
9. **Photograph it like a building.** Camera at 1.4-1.6 m, 24-35 mm equivalent, camera pitch at zero, and vertical lens shift to frame instead of tilting.

## Pitfalls

- **Wide lenses to "fit the room"** below about 20 mm stretch furniture at the edges and cause most dollhouse complaints. Move the camera through a hidden wall instead.
- **Tiling texture at the wrong size.** Bricks are about 215 x 65 mm in the UK, and floor boards 120-200 mm wide. Scale the texture from its physical size, not by eye.
- **Overlapping coplanar floors and walls** flicker. Butt them together or separate them clearly.
- **Imported CAD meshes** arrive as unwelded triangles with every bolt modelled. Rebuild visible surfaces and drop hidden hardware.
- **Perfectly level, clean and aligned contents** make a correct room look sterile. Rotate chairs a few degrees and vary book heights.

## Verify

- Measure ten features against the drawings, including two diagonals, which expose skew that wall lengths miss.
- Render from standing height in each corner, from each doorway and from above with the ceiling hidden.
- Place the human figure at the door, sink, stair and sofa in clay renders and look at it from the side.
- Set the interior to a white material with only an exterior light on: no bright lines appear at wall, floor or ceiling joints.

## References

- [2010 ADA Standards for Accessible Design (US)](https://www.ada.gov/law-and-regs/design-standards/2010-stds/)
- [Scene units in Blender](https://docs.blender.org/manual/en/latest/scene_layout/scene/properties.html)
- [Camera lens shift](https://docs.blender.org/manual/en/latest/render/cameras.html)
