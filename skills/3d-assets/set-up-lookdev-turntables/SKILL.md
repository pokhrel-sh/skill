---
name: set-up-lookdev-turntables
description: Build a repeatable look-development scene with calibrated lights, reference spheres and a two-part turntable, so materials are judged under identical conditions. Use when every artist reviews under different lighting, a turntable jerks at the loop point, materials approved in review look wrong in the shot, or renders flicker. Not for quick defect checks; see inspect-3d-assets-from-multiple-angles.
license: MIT
metadata:
  subcategory: production
  technologies: blender, cycles, hdri
  stage: test
  level: mid
  environment: blender
  tools: blender, ffmpeg
  outputs: lookdev scene template, turntable video, still set
  related: author-pbr-materials, critique-3d-model-realism, manage-color-in-rendering, inspect-3d-assets-from-multiple-angles, transcode-video-with-ffmpeg
  version: '1.0'
  provenance: original
---

# Set up lookdev turntables

Fix everything except the asset. When two renders differ, the difference then has only one possible source.

## Workflow

1. **Create one template file**, versioned and linked, with camera, lights, colour management and render settings. Asset scenes link the asset into it and may not alter it.
2. **Include references in frame**: a matte sphere at 18% grey, a chrome sphere, and a colour chart, lit by the same light. Without them nobody can separate a dark material from low exposure.
3. **Provide three lighting states**: soft overcast HDRI, a hard sun of about 0.5 degrees angular size plus sky, and a dark interior with one bright window. Materials that pass only one state are unfinished.
4. **Calibrate exposure on the grey sphere.** With the Standard view transform its lit side should read about 118-128 in 8-bit sRGB. Then lock exposure.
5. **Fix the camera by role**: 85 mm equivalent for objects, 50 mm for large ones, framed from the bounding sphere so small and large assets fill the same share.
6. **Animate in two parts.** First rotate the asset 360 degrees with lights still. Then rotate the environment 360 degrees with the asset still. The first shows form, the second shows material response.
7. **Make the loop exact.** For 120 frames the step is 3 degrees, and frame 120 stops at 357, not 360:

   ```python
   import bpy

   scene = bpy.context.scene
   scene.frame_start, scene.frame_end = 1, 120
   pivot = bpy.data.objects["pivot"]
   driver = pivot.driver_add("rotation_euler", 2).driver
   driver.expression = "(frame-1)*2*pi/120"
   ```

   This is a simple expression, so it evaluates even when Python auto-execution is disabled, as it is by default in background mode.
8. **Render image frames first**, then encode, so one bad frame costs one frame:

   ```bash
   blender -b lookdev.blend -o //frames/f_#### -F PNG -a
   ffmpeg -framerate 24 -start_number 1 -i frames/f_%04d.png -c:v libx264 -crf 16 -pix_fmt yuv420p turntable.mp4
   ```

## Pitfalls

- **Easing on rotation keys** makes the asset slow down at the loop. Keyed turntables default to Bezier interpolation; use linear or the driver.
- **AgX, Filmic, ACES and Standard give different colours** from identical materials. Write the view transform on the output, and use the one the final product uses.
- **An HDRI with a clipped sun** cannot cast a proper hard shadow. Add a sun lamp aligned to it, or choose an unclipped file.
- **Denoising each frame separately** produces crawling blotches on dark or rough materials. Raise samples instead.
- **Parenting the asset to a pivot away from its centre** makes it orbit. Centre the pivot on the bounding box in X and Y only.
- **HDRI licences vary.** Record the source even for internal use.

## Verify

- Render the empty template today and next month. Pixel values on the grey sphere match.
- Loop the video five times and watch the join.
- Stop at 0, 45, 90, 135, 180, 225, 270 and 315 degrees and examine full-resolution stills. Motion hides texture and silhouette faults.
- Play the light-rotation part and watch highlights: they slide over the surface and do not stick, which would indicate lighting painted into the texture.

## References

- [Displays and view transforms](https://docs.blender.org/manual/en/latest/render/color_management/displays_views.html)
- [World lighting](https://docs.blender.org/manual/en/latest/render/lights/world.html)
- [Khronos PBR Neutral tone mapper](https://github.com/KhronosGroup/ToneMapping/tree/main/PBR_Neutral)
- [Poly Haven licence](https://polyhaven.com/license)
