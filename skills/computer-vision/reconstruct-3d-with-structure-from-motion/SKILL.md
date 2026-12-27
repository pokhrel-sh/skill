---
name: reconstruct-3d-with-structure-from-motion
description: Recover camera poses and sparse points from photo sets or video with COLMAP, including the global mapper, scale and camera-model choices. Use when images fail to register, the model splits into several parts, a facade curves like a bowl, scale is arbitrary, or GLOMAP is archived. Not for cleaned, textured assets; see reconstruct-assets-with-photogrammetry.
license: MIT
metadata:
  subcategory: geometry
  technologies: colmap, pycolmap, python
  stage: implement
  level: mid
  environment: linux, gpu
  tools: colmap, ffmpeg
  outputs: registered cameras, sparse model, scale and quality report
  related: reconstruct-assets-with-photogrammetry, match-features-and-estimate-homography, calibrate-cameras, implement-visual-odometry, estimate-depth-from-images
  version: '1.0'
  provenance: original
---

# Reconstruct 3D with structure from motion

End state: one model containing nearly all images, sensible intrinsics, known scale and orientation, and poses exported in the convention the next tool expects.

## Workflow

1. **Select images.** From video, take the sharpest frame in each short window instead of every Nth, aiming at 60 to 80% overlap. Hundreds of near-identical frames have no parallax and slow matching.
2. **Share intrinsics** when one camera at fixed zoom took everything:

   ```bash
   colmap feature_extractor --database_path db.db --image_path images \
     --ImageReader.camera_mode SINGLE --ImageReader.camera_model OPENCV
   colmap sequential_matcher --database_path db.db   # video; exhaustive_matcher for up to a few hundred photos
   mkdir -p sparse
   colmap mapper --database_path db.db --image_path images --output_path sparse
   colmap model_analyzer --path sparse/0
   ```

   Versions before `camera_mode` use `--ImageReader.single_camera 1`. Check `colmap help`.
3. **Read the numbers**: registered images, mean track length (above about 3), mean reprojection error (under about 1 px), and focal length against EXIF.
4. **Fix scale and direction.** The result is known only up to a similarity transform. Use surveyed points, a known distance, or GPS with `colmap model_aligner --ref_is_gps 1`.
5. **Continue** with `image_undistorter` and dense reconstruction, or export.

## Decisions

| Situation | Choice |
|---|---|
| Under about 1,000 images, or difficult ones | Incremental `mapper` |
| Thousands with good focal lengths | `global_mapper`, part of COLMAP since 4.0; the separate GLOMAP repository is archived |
| No reliable focal lengths before the global mapper | `view_graph_calibrator` on a copy of the database, since it edits in place |
| Low texture, wide baselines | Learned features and matchers |
| A handful of images, quick answer | Feed-forward models such as VGGT; of its checkpoints only `VGGT-1B-Commercial` permits commercial use, and MASt3R is non-commercial |

## Pitfalls

- **Several models in `sparse/0`, `sparse/1`** mean the match graph broke, and `0` is not guaranteed to be the one you want. Compare sizes, add bridging pictures, or match more pairs, rather than loosening thresholds.
- **Turning on the spot gives no depth.** Rotation without translation cannot be triangulated; move sideways between shots.
- **The bowl or banana effect** on flat, parallel image strips is radial distortion that the solver cannot separate from shape. Add oblique views, calibrate beforehand, or fix the intrinsics.
- **Repeated structures join wrongly.** Opposite sides of a symmetric building fold onto each other while the reprojection error stays low.
- **Moving people, water, sky and watermarks** match perfectly between frames and pull the solution. Supply masks with `--ImageReader.mask_path`.
- **`images.txt` stores world-to-camera**, quaternion with w first. Camera centre is `-R^T t`. Many importers expect camera-to-world and other axes, which shows as cameras pointing outwards.
- **Phones crop video differently from photos** and stabilise it. Do not share intrinsics between both, and turn stabilisation off.
- **Exhaustive matching grows with the square of the image count.** Use vocabulary-tree or spatial matching beyond several hundred.

## Verify

- View the cameras and the points: the path must be the one walked, and walls must be flat from above.
- Measure a second known distance that was not used for scaling.
- Leave out three surveyed points and report their error.
- Rerun with another image order or seed. Large changes show a fragile match graph.

## References

- [COLMAP: tutorial](https://colmap.github.io/tutorial.html)
- [COLMAP: FAQ](https://colmap.github.io/faq.html)
- [COLMAP: command-line interface](https://colmap.github.io/cli.html)
- [COLMAP: output format](https://colmap.github.io/format.html)
