---
name: implement-temporal-antialiasing
description: Implement temporal antialiasing with jitter, motion vectors, history rectification and reset handling that stays sharp and free of ghosts. Use when moving objects leave trails, the image blurs while panning, thin wires flicker, static scenes shake, or a custom TAA must match a supersampled reference. To choose between techniques see choose-antialiasing-techniques.
license: MIT
metadata:
  subcategory: image-quality
  technologies: hlsl, glsl, compute shaders
  stage: implement
  level: senior
  environment: any
  tools: renderdoc
  outputs: jitter sequence, velocity pass, resolve shader, ghosting test scenes
  related: choose-antialiasing-techniques, integrate-temporal-upscalers, implement-post-processing-stack, test-renderers-with-image-diffs
  version: '1.0'
  provenance: original
---

# Implement temporal antialiasing

End state: a static view converges to something close to a supersampled image, and moving content neither trails nor turns soft.

## Workflow

1. **Jitter the projection** by a sub-pixel offset from an 8-sample Halton (2,3) sequence, centred on zero: `ndc = 2 * offset / resolution`. Apply it to every pass that writes depth or colour.
2. **Write motion vectors without jitter** from unjittered current and previous matrices, using 16-bit float in two channels. Include previous bone transforms, vertex animation, and camera motion for the sky.
3. **Dilate velocity.** In a 3x3 neighbourhood, take the vector of the pixel closest to the camera. Otherwise antialiased edges of moving objects are reprojected with the background's motion and become jagged.
4. **Sample history with a Catmull-Rom filter**; five bilinear taps approximate it well. Bilinear history is resampled every frame and is the main source of blur during panning.
5. **Rectify history** against the current 3x3 neighbourhood in YCoCg. Clip toward the mean using `mean +/- gamma * stddev`, with gamma from about 1 to 1.25. Clipping keeps hue better than clamping each channel.
6. **Weight by luminance** while blending HDR: multiply each colour by `1 / (1 + luma)` and undo it afterwards. Bright samples otherwise dominate and edges against lights stay aliased.
7. **Blend** with 5 to 10% of the current frame. Raise it where history was rejected or offscreen.
8. **Reset history** on camera cuts, teleports and resolution changes.
9. **Restore sharpness** with a mild sharpening pass after tone mapping, and a small negative mip bias.

## Pitfalls

- Reconstructing with the jittered view-projection makes world-space effects shake with the sequence. Provide both matrices and name them clearly.
- Alpha-blended particles write no motion. Composite them after the resolve, or give them a mask that raises the current-frame weight.
- Motion written for a skinned mesh with last frame's bones but this frame's root transform trails only when the character walks.
- Catmull-Rom weights are negative at the lobes. Clamp the result at zero or black pixels appear around highlights.
- Running it after bloom or film grain makes those effects smear. It belongs before both.

## Verify

- With a stationary camera, average 64 jittered frames without rectification as the reference and compare to the resolve after 32 frames.
- Display motion vectors as reprojection error: the difference between the current image and warped history. It should be near black on moving opaque surfaces.
- Record fast lateral movement past a fence and a character against a bright wall, then step through frames for trails.
- Freeze the jitter. A picture that still shimmers has another unstable input, such as unfiltered specular.

## References

- [High quality temporal supersampling (Karis, SIGGRAPH 2014)](https://advances.realtimerendering.com/s2014/index.html)
- [A survey of temporal antialiasing techniques](https://research.nvidia.com/labs/rtr/publication/yang2020survey/)
- [Variance clipping (An Excursion in Temporal Supersampling)](https://developer.download.nvidia.com/gameworks/events/GDC2016/msalvi_temporal_supersampling.pdf)
