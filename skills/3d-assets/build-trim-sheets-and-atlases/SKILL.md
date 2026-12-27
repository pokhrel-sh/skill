---
name: build-trim-sheets-and-atlases
description: Plan shared textures, either tiling trim strips or packed atlases, so many assets render with few materials while staying sharp and varied. Use when a scene has hundreds of materials, small props each carry a 2K texture, trims do not line up at corners, or an atlas bleeds at distance. Not for unique unwraps; see uv-unwrap-for-texel-density.
license: MIT
metadata:
  subcategory: surfaces
  technologies: blender, gltf, unity, unreal
  stage: design
  level: senior
  environment: any
  tools: blender, gltf-transform
  outputs: trim layout template, atlas, UV mapping guide
  related: uv-unwrap-for-texel-density, build-modular-environment-kits, reduce-draw-calls-and-overdraw, optimize-enormous-asset-libraries, author-pbr-materials
  version: '1.0'
  provenance: original
---

# Build trim sheets and atlases

Lay out the texture before modelling the assets that use it. A trim sheet drawn afterwards never fits.

## Decisions

| Content | Use |
|---|---|
| Long repeating profiles: cornices, pipes, panel edges, skirting | Trim sheet, tiling along one axis |
| Many small unique props seen together | Atlas |
| Large flat surfaces | Tiling material, not either of these |
| Assets loaded in different levels | Separate textures; one atlas would keep all of it resident |
| Same layout, different surface art | Texture array, which avoids bleeding and allows wrapping |

## Workflow

1. **Inventory the strips** needed by the kit, with real heights in metres. Multiply by the project's texel density to get pixels.
2. **Divide the sheet's height** into those strips. Round to multiples of 4 pixels so block compression does not mix neighbours, and leave padding between strips.
3. **Tile along U only.** Each strip runs edge to edge horizontally and must be seamless there.
4. **Reserve space for the awkward parts**: a 45-degree bevel strip whose normals fake an edge, a few bolts and vents, one flat neutral area, and end caps.
5. **Model a flat plane template**, bake or paint the sheet from it, and keep the template file as the source of truth.
6. **Map assets by strip**: straighten faces into a band, align the edges to the strip borders, slide along U freely. Edge loops must be placed where strips change.
7. **For atlases, pack by usage.** Assets that appear together share an atlas. Keep the original UV-to-atlas transform so a single asset can be updated later.
8. **Add per-instance variation in the shader**: vertex colour for dirt and tint, or a second UV set for large-scale grime.
9. **For flat-coloured models, let a tool do it.** `gltf-transform palette` replaces solid material factors with one small texture, by default when it finds at least five distinct values.

## Pitfalls

- **Wrapping does not work inside an atlas.** UVs outside a sub-rectangle sample the neighbour. Cut long faces, or use an array.
- **Mip levels blend neighbours.** With 8 px of padding, bleeding begins around the fourth mip. Limit the mip count, or align each tile to a power-of-two cell.
- **Merged materials do not reduce draw calls by themselves.** Meshes must also be batched, instanced or joined. Joining removes per-object culling, so join only things seen together.
- **Mixing alpha-tested and opaque parts in one material** makes everything pay for the discard. Give foliage and decals their own sheet.
- **Trim corners mitred in geometry but not in UVs** stretch at the join. Split the edge and mirror the strip direction.
- **One highly recognisable scratch** in a strip repeats every metre along the whole street.

## Verify

- Capture a frame before and after, and compare material changes, draw calls and texture memory. Keep the change only if they fell.
- Render an assembled corner, an end and a long run from near, far and grazing views, and look for bleeding lines with mipmaps active.
- Show the checker texture on assets that use the sheet: density matches the neighbouring tiling materials.
- Replace the sheet with a version whose strips are flat labelled colours. Every face shows the strip it was meant to use.

## References

- [glTF Transform CLI](https://gltf-transform.dev/cli)
- [Khronos KTX artist guide on block alignment](https://github.com/KhronosGroup/3D-Formats-Guidelines/blob/main/KTXArtistGuide.md)
- [UV editing in Blender](https://docs.blender.org/manual/en/latest/modeling/meshes/uv/editing.html)
