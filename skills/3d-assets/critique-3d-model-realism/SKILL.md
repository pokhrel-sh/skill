---
name: critique-3d-model-realism
description: Judge how real a model looks by comparing matched renders with photographs, then rank the few defects that matter most. Use when something feels fake and nobody can say why, feedback is vague, an AI-generated or automated model is about to be called realistic, or polishing continues without improvement. Not for mechanical defect checks; see inspect-3d-assets-from-multiple-angles.
license: MIT
metadata:
  subcategory: production
  technologies: any
  stage: test
  level: senior
  environment: any
  tools: renderer, reference photographs
  outputs: ranked defect list, matched comparison images, stop or continue decision
  related: inspect-3d-assets-from-multiple-angles, set-up-lookdev-turntables, author-pbr-materials, model-realistic-vehicles, fix-game-visual-quality-problems
  version: '1.0'
  provenance: original
---

# Critique 3D model realism

Realism is a comparison, not a property. Without a photograph taken from the same position, a critique is a description of the critic's memory.

## Workflow

1. **State the bar**: viewing distance, screen size, medium and duration on screen. A background car and a product shot need different critiques.
2. **Gather 5-10 photographs of the real thing**, including worn examples, unflattering light and the back. Avoid other people's renders and heavily retouched advertising.
3. **Match one photograph**: focal length, camera height, distance, light direction and softness. Mismatched perspective is often misread as a modelling error.
4. **Look in a fixed order and stop at the first level that fails**, because later levels cannot rescue earlier ones:

   | Level | Ask | Test |
   |---|---|---|
   | 1. Proportion | Do the outlines coincide? | Overlay at 50% and as a filled silhouette |
   | 2. Form | Do curves, thickness and transitions match? | Clay render with a raking light |
   | 3. Contact and scale | Does it rest, press, hang? | Look at contact shadows and a known-size object |
   | 4. Material | Do highlights have the right size and falloff? | Same view with the light rotated |
   | 5. Detail | Is it where use would create it? | Compare wear locations with photographs |
   | 6. Image | Do noise, sharpness and exposure match a camera? | Side by side at final size |

5. **Repeat levels 1-4 from at least six directions**, including back, low and grazing. Realism that holds from one camera is a painting.
6. **Do the blind test.** Show the matched pair to someone for two seconds and ask which is real and what gave it away. The first thing named goes to the top of the list.
7. **Report at most five defects**, each with view, location, evidence and an action.

   ```text
   1. [form] front_right, door edge: panel gap 9 mm, photo shows about 4 mm. Close gap and round the edge to 1 mm.
   2. [material] top, seat: highlight is a sharp dot; real leather spreads it. Raise roughness by region, add fine grain.
   ```

8. **Decide**: continue if a level 1-3 defect remains; stop if only level 5-6 defects remain that are not visible at the stated distance.

## Common tells

- Edges with zero radius, or identical radius everywhere.
- Surfaces with one roughness value, and wear spread evenly instead of at touch points.
- Objects that meet the ground on a line, with no weight or sag.
- Perfect symmetry, exact repetition, and everything aligned to the axes.
- Textures at the wrong physical scale, especially wood grain, fabric and concrete.
- Thin shells where the real object has thickness, seen at openings and rims.

## Pitfalls

- **Adding detail to fix a proportion problem** makes the error sharper.
- **Depth of field, grain and vignette hide defects.** Remove them before judging, and add them back last.
- **A flattering hero angle** picked by the author is the least informative view.
- **Critiquing your own work immediately** misses what you have adapted to. Mirror the image or return later.
- **Successful tool output is not evidence.** A clean export, a passing validator and a high polygon count do not bear on how it looks.

## Verify

- Each defect can be found by another person from its written location alone.
- After fixes, render the same views and confirm that the defect is gone and that no neighbouring view became worse.
- Repeat the two-second test with a new viewer.
- Declare what was not assessed, such as animation, other lighting or the final engine.

## References

- [Matching a real camera in Blender](https://docs.blender.org/manual/en/latest/render/cameras.html)
- [Filament guide on material plausibility](https://google.github.io/filament/Filament.md.html)
- [Measured values for real materials](https://physicallybased.info/)
