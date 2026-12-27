---
name: sculpt-and-finish-organic-models
description: Sculpt creatures, faces, plants and cloth from a rough volume to a finished high-poly model, choosing between voxel remesh, dynamic topology and multiresolution at each stage. Use when a sculpt looks lumpy or puffy, detail disappears after remeshing, Blender slows to a crawl, or the result is ready to retopologise. Not for the low-poly game mesh; see retopologize-high-poly-meshes.
license: MIT
metadata:
  subcategory: modeling
  technologies: blender
  stage: implement
  level: mid
  environment: blender
  tools: blender
  outputs: high-poly sculpt, multires source file, decimated bake mesh
  related: retopologize-high-poly-meshes, model-game-ready-characters, bake-high-to-low-poly-maps, critique-3d-model-realism
  version: '1.0'
  provenance: original
---

# Sculpt and finish organic models

Stay at the lowest resolution that can express the current form. Detail added before the big shapes are right has to be destroyed to fix them.

## Workflow

1. **Set real-world scale and apply it** so brush sizes, voxel sizes and later subsurface scattering mean something.
2. **Primary forms with voxel remesh.** Start near 1/50 of the model's height as voxel size and remesh whenever stretching appears. Voxel size is in local space, so an unapplied object scale silently changes the resolution.
3. **Turn on references from the skeleton outward**: landmark bones, then muscle masses, then fat and skin. For faces, place the brow ridge, zygomatic arch, jaw corner and mastoid before the features.
4. **Secondary forms** (folds, muscle separations, eyelid thickness) at about half the voxel size. Leave voxel remesh here for good.
5. **Lock the topology.** Retopologise, or use a quad remesh for a static piece, then add a Multiresolution modifier and project the old sculpt with Shrinkwrap.
6. **Tertiary detail on multires levels**: directional wrinkles first, pores last. Work with masks per region; pore size and direction change between nose, cheek and forehead.
7. **Break symmetry at the very end**, starting with large asymmetry (jaw offset, one eye lower) before scars and spots.
8. **Prepare the bake source.** Duplicate, apply multires at its top level and decimate until the silhouette in close-up starts to change. Keep the undecimated file.

## Decisions

| Tool | Use while | Stop when |
|---|---|---|
| Voxel remesh | Fusing volumes, finding proportion | Thin parts such as ears or fingers matter |
| Dynamic topology | One area needs local density: a horn, a hand | You need UVs, vertex groups or layers to survive |
| Multiresolution | Base topology is final | The base shape must change substantially |

## Pitfalls

- **Voxel remesh fuses anything closer than about two voxels.** Lips seal, fingers web together and eyelids merge with the eyeball. Mask, separate, or model with the mouth open and eyes as separate spheres.
- **Remeshing erases detail finer than the voxel** and does not warn. Save a copy before each remesh that follows real work.
- **Puffiness comes from inflating instead of building planes.** Alternate each build-up stroke with a planar brush so forms have a top, side and transition.
- **Sculpting at one zoom level** gives uniform noise. Real surfaces have rest areas; leave large calm regions next to busy ones.
- **Editing the base mesh vertex count under multires** discards the displacement.
- **Glossy MatCaps flatter bad forms.** Judge with a matte material and one hard light.

## Verify

- Look at the filled silhouette, flat black on white, from front, side, back and three-quarter. The subject is identifiable without any interior shading.
- Rotate a single raking light around a static view: each major form shows one readable terminator, not dozens of small bumps.
- Render at the final size on screen. Pores that alias or vanish there belong in a tiling normal map instead of geometry.
- Compare against photographs under similar light from at least three directions, including from below the chin or belly.

## References

- [Remesh modifier and voxel mode](https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/remesh.html)
- [Multiresolution modifier](https://docs.blender.org/manual/en/latest/modeling/modifiers/generate/multiresolution.html)
- [Shrinkwrap modifier](https://docs.blender.org/manual/en/latest/modeling/modifiers/deform/shrinkwrap.html)
