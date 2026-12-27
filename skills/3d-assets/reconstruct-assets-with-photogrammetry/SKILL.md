---
name: reconstruct-assets-with-photogrammetry
description: Photograph an object or place and reconstruct a scaled, textured mesh, from capture plan to delighted albedo. Use when images fail to align, a model splits into several pieces, surfaces come out as mush, scale is arbitrary, or shadows are baked into the texture. Not for repairing the resulting mesh; see clean-3d-scans.
license: MIT
metadata:
  subcategory: capture
  technologies: colmap, realityscan, metashape, meshroom
  stage: implement
  level: mid
  environment: camera plus gpu workstation
  tools: colmap
  outputs: capture plan, aligned camera set, scaled mesh, albedo texture
  related: clean-3d-scans, retopologize-high-poly-meshes, author-pbr-materials, bake-high-to-low-poly-maps, track-3d-asset-licenses
  version: '1.0'
  provenance: original
---

# Reconstruct assets with photogrammetry

Quality is decided while shooting. No reconstruction setting recovers blur, missing overlap or a moving shadow.

## Workflow

1. **Compute the detail you will get.** Millimetres per pixel is distance x sensor width / (focal length x image width in pixels). Expect geometric detail about 2-3 times coarser than that. Move closer until it suffices.
2. **Lock the camera**: fixed focal length, manual exposure, white balance and focus; f/8 to f/11; shutter fast enough to be sharp; lowest ISO that allows it; RAW files. Include a colour chart in one frame per lighting condition.
3. **Light it flat.** Shoot under an overcast sky or cross-polarised flash. Hard sun writes shadows into the texture that cannot be fully removed.
4. **Place scale markers**: at least two scale bars or measured target distances, not in a single line.
5. **Shoot in rings**, at least three heights, moving about 10-15 degrees between frames with 70-80% overlap. Each surface point must be in three or more images. Step sideways between shots; turning on the spot provides no depth.
6. **Bridge close-ups** to the main set with intermediate distances, changing by no more than about 2x at a time. Isolated close-ups never align.
7. **Reconstruct sparse first and stop to inspect.** With COLMAP:

   ```bash
   colmap automatic_reconstructor --workspace_path "$WORK" --image_path "$WORK/images"
   ls "$WORK/sparse"
   colmap model_analyzer --path "$WORK/sparse/0"
   ```

   More than one numbered folder under `sparse` means the set broke into separate models.
8. **Go dense** once registration is above about 95% of images and mean reprojection error is below 1 pixel. COLMAP's `patch_match_stereo` step requires an NVIDIA GPU with CUDA.
9. **Set scale and up axis** from the markers, then mesh, texture, and remove remaining lighting from the albedo.

## Decisions

| Subject | Approach |
|---|---|
| Object on a turntable | Mask the background in every image, or the static room wins the alignment |
| Shiny, transparent, thin or hairy | Matte scanning spray where permitted, or model it by hand |
| Blank walls and smooth plastic | Add temporary markers or projected texture around, not on, the subject |
| Underside needed | Two sessions with the object flipped, masked, aligned by shared features |

## Pitfalls

- **Images that were cropped, stabilised or resized differently** break the shared lens model.
- **Phone photo modes** merge exposures and sharpen, which invents features. Use a RAW capture app.
- **Repeated structures** such as windows can fold a building onto itself. Add oblique links and check the camera path for jumps.
- **Reprojection error alone can look excellent on a bent model.** Long corridors and facades curve; only independent measurements reveal it.
- **People, brands and artworks** in the subject may carry rights of their own.

## Verify

- Measure a distance that was not used for scaling and compare it. State the error as a percentage.
- View cameras and sparse points from the top: positions follow the route actually walked.
- Look at the untextured mesh from every side, above and below. Texture hides holes and noise.
- Relight the finished asset from the direction opposite to any visible shadow. A dark patch that stays marks leftover lighting.

## References

- [COLMAP tutorial](https://colmap.github.io/tutorial.html)
- [COLMAP FAQ](https://colmap.github.io/faq.html)
- [Meshroom manual](https://meshroom-manual.readthedocs.io/en/latest/)
