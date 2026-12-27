---
name: build-modular-environment-kits
description: Design wall, floor, corner and prop pieces that snap on a grid and assemble into varied levels without gaps or obvious repetition. Use when kit pieces leave cracks, light leaks through seams, corners never line up, or levels built from the kit look copy-pasted. Not for procedurally choosing layouts; see generate-procedural-dungeons-and-levels.
license: MIT
metadata:
  subcategory: modeling
  technologies: blender, unity, unreal, godot
  stage: design
  level: senior
  environment: game engine
  tools: blender, game engine editor
  outputs: kit specification, module set, assembled test level
  related: build-trim-sheets-and-atlases, uv-unwrap-for-texel-density, generate-procedural-dungeons-and-levels, model-architectural-scenes-to-scale, render-massive-instanced-scenes
  version: '1.0'
  provenance: original
---

# Build modular environment kits

A kit is an interface contract first and art second. Prove the contract with grey boxes before anyone details a wall.

## Workflow

1. **Fix the footprint from gameplay metrics.** Take player capsule width, jump height, camera distance and cover height, and choose a grid that fits them. Powers of two in centimetres or whole metres both work; mixing them does not.
2. **Write the contract on one page**: grid step, wall height, wall thickness, pivot position, forward axis, file naming, texel density, and which faces may be open.
3. **Decide where the wall sits relative to the grid line.** This decision causes most kit failures:

   | Convention | Consequence |
   |---|---|
   | Centred on the line | Straight runs are easy; corners need a filler post and rooms lose half a thickness on each side |
   | Flush inside the cell | Interior sizes are exact; inner and outer corners need separate pieces |
   | Zero-thickness lines plus back faces | Cheapest, and only works when rooms are never seen from outside |

4. **Put the pivot on a grid corner at floor level**, never at the bounding-box centre. A piece must stay on the grid when rotated by 90 degrees.
5. **Grey-box the minimum set**: straight, half-width straight, inner corner, outer corner, door, floor, ceiling, end cap, and a stair that rises exactly one floor.
6. **Run the loop test** before detailing: build a closed room, an L-shape, a T-junction and a two-storey stairwell. The last piece must meet the first with no offset.
7. **Detail inside the envelope.** The outer border of every piece keeps identical vertices and normals. Ornament may protrude in the middle but not cross the snap edge.
8. **Add variation with overlays**: decals, cables, vertex-colour dirt and prop clusters over a small set of base pieces. Three base walls with ten overlays beat ten walls.

## Pitfalls

- **Normals that differ across a seam** draw a visible line even when positions match. Copy border normals from a flat reference with a data transfer.
- **Lightmap or shadow leaks at joints** come from walls with no thickness. Overlap the hidden backs, not the visible faces.
- **Free-scaling a piece to fill a gap** breaks texel density and bevel width together. Provide a half and quarter width instead.
- **Trim height that is not a grid fraction** makes stacked floors drift by a few centimetres per storey.
- **Sharing breaks on export.** Four objects using one Blender mesh export as one glTF mesh, but with modifiers present and Apply Modifiers on they become four copies. Apply the modifiers to the shared source first.
- **One landmark detail** such as a cracked tile is recognised on its third repeat. Move unique damage to decals.

## Verify

- Read piece positions in the test level: every transform is a grid multiple, with rotations of exactly 0, 90, 180 or 270.
- Place a bright light outside a sealed room and look from inside, from every corner and along each wall at a grazing angle.
- Build one screenshot from the player's camera and one from above, then ask someone to circle repeats. Fix anything found in under ten seconds.
- Compare unique meshes with instances in the engine's statistics to confirm instancing survived.

## References

- [Blender snapping controls](https://docs.blender.org/manual/en/latest/editors/3dview/controls/snapping.html)
- [Data Transfer modifier for border normals](https://docs.blender.org/manual/en/latest/modeling/modifiers/modify/data_transfer.html)
- [Linking and appending shared parts](https://docs.blender.org/manual/en/latest/files/linked_libraries/link_append.html)
