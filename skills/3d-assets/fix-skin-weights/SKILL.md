---
name: fix-skin-weights
description: Repair skinning so joints keep volume, no vertex is left behind, and influence limits do not change the shape after export. Use when vertices spike to the origin, armpits or elbows collapse, a character looks different in the engine than in Blender, or an exporter warns about more than 4 joint influences. Not for joint placement; see rig-characters-for-games.
license: MIT
metadata:
  subcategory: animation
  technologies: blender, gltf, unity, unreal
  stage: debug
  level: mid
  environment: blender and game engine
  tools: blender
  outputs: corrected weights, influence report, pose comparison renders
  related: rig-characters-for-games, model-game-ready-characters, retarget-animations-between-skeletons, validate-and-repair-gltf-files
  version: '1.0'
  provenance: original
---

# Fix skin weights

Diagnose in a pose, not in the bind pose. In the bind pose every weighting looks correct.

## Workflow

1. **Build a pose set**: each arm up, forward and behind the back, elbows and knees at 90 and 130 degrees, deep squat, torso twist, head turn.
2. **Classify the fault.**

   | Look | Cause |
   |---|---|
   | Points stretched to the origin or left at the start position | Vertex with no weight, or weighted to a bone that was not exported |
   | Joint narrows to a pinch when bent | Loops too few or too close, or weights too evenly split |
   | Forearm squeezes like a wrapped sweet | Missing twist bone; weights cannot repair it |
   | Smooth in Blender, creased in the engine | Influence limit or Preserve Volume |
   | One side good, the other not | Mirror ran with off-centre vertices or `.L`/`.R` names missing |

3. **Clean in this order**: remove tiny weights, limit the count, normalise. Reversing the last two leaves sums below 1.

   ```python
   import bpy

   bpy.ops.object.vertex_group_clean(group_select_mode="ALL", limit=0.01)
   bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
   bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
   ```

   Use `"BONE_DEFORM"` instead of `"ALL"` if the mesh has groups for masks or cloth. That mode skips groups whose names match no deforming bone and still returns `FINISHED`, so check the result.
4. **Paint big to small**: spine and hips first, then shoulders, limbs and fingers. Lock finished groups. Auto-normalise on.
5. **Smooth across joints** with the Smooth weight tool at low strength, several passes, checking the 90-degree pose each time.
6. **Transfer to clothing** from the finished body using nearest-face-interpolated mapping, then repaint only where cloth hangs free.
7. **Add corrective shapes** only for what remains, normally shoulder and hip extremes.

## Pitfalls

- **Preserve Volume does not export.** It is dual-quaternion skinning, while glTF and most engine defaults blend matrices linearly. Keep it off while painting, or you will tune for a result nobody else sees.
- **The glTF exporter keeps the four largest influences and renormalises**, with a console warning only. Vertices with five or six similar weights visibly shift. Limit them yourself and look.
- **A second influence set (`WEIGHTS_1`) is optional for viewers to support.** Exporting eight influences can silently fall back to the first four without renormalising.
- **Heat-based automatic weights fail** with a bone heat warning when the mesh has loose parts, inner faces or holes. Weight a clean closed proxy and transfer.
- **Quantised weights** in 8-bit storage may no longer sum to exactly 1. Renormalise after quantising.

## Verify

- Count vertices with zero total weight and with more than the allowed influences: both are 0.
- Run `scripts/inspect_gltf.py` from `validate-and-repair-gltf-files` on the export; it reports weight sums that are off by more than 0.02.
- Render the pose set from front, side and back in Blender and in the engine, and flip between matching images.
- Play a fast animation at quarter speed and watch the armpit, crotch and knuckles from behind.

## References

- [Weight paint editing operators](https://docs.blender.org/manual/en/latest/sculpt_paint/weight_paint/editing.html)
- [glTF skinned mesh attributes](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#skinned-mesh-attributes)
- [Data Transfer modifier](https://docs.blender.org/manual/en/latest/modeling/modifiers/modify/data_transfer.html)
