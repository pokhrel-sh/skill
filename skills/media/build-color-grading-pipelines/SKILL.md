---
name: build-color-grading-pipelines
description: Build a repeatable grade from camera log footage through a working space, looks and LUTs to each delivery format. Use when a LUT makes footage look crushed or oversaturated, when shots from different cameras do not match, when gradients band after grading, when applying .cube files in ffmpeg, or when setting up ACES or OpenColorIO across tools. Not for plain standards conversion; see convert-video-color-spaces.
license: MIT
metadata:
  subcategory: color
  technologies: opencolorio, aces, lut, ffmpeg
  stage: design
  level: senior
  environment: any
  tools: ffmpeg, opencolorio, colour scopes
  outputs: transform order, LUT set, per-delivery renders
  related: convert-video-color-spaces, manage-color-in-rendering, implement-hdr-and-tone-mapping, build-ffmpeg-filter-graphs
  version: '1.0'
  provenance: original
---

# Build color grading pipelines

Every step in the chain needs a declared input space and output space. A LUT that looks horrible is almost always a good LUT fed the wrong input.

## Workflow

1. **Identify the source encoding per clip**: camera, log curve and gamut, for example S-Log3 with S-Gamut3.Cine. Metadata is often lost in transcodes, so keep a sheet from the shoot.
2. **Fix the order**, and never swap steps:
   1. Input transform: camera log to working space.
   2. Technical correction: exposure, white balance, shot matching.
   3. Look: creative LUT or grade, in the working space.
   4. Output transform: working space to Rec.709, P3 or PQ.
3. **Choose the working space.** ACEScct through OpenColorIO suits several tools or cameras. For one tool and one delivery, the camera's own log space with a vendor conversion LUT is enough.
4. **Sort your LUT files** by what they expect. "Log to 709" LUTs combine steps 1 and 4. Creative LUTs usually expect 709 input. Stacking two conversion LUTs gives the crushed, neon result people blame on the look.
5. **Apply at high precision**:

   ```bash
   ffmpeg -i clip.mov -vf "format=gbrp16le,lut3d=file=slog3_to_709.cube:interp=tetrahedral,scale=out_color_matrix=bt709:out_range=tv,format=yuv422p10le" \
     -c:v prores_ks -profile:v 3 graded.mov
   ```

   If the source's matrix tag is missing, set it before the LUT. RGB derived with the wrong matrix is a colour error that the LUT then amplifies.
6. **Render each delivery from the graded master** with its own output transform. Do not convert the 709 deliverable to HDR.
7. **Version LUTs, OCIO config and project together.** A path to a mutable `look_final.cube` cannot be reproduced.

## Decisions

- **1D or 3D**: a pure curve belongs in a 1D LUT with 1024 or more entries. A 3D LUT of the same size on disk bands in the shadows.
- **Lattice size**: 33 points for looks in log or display space, 65 for log-to-display conversions with steep shoulders. Neither works on linear input, where most points land in the highlights; apply a log shaper first.
- **A LUT or a transform**: use the mathematical transform (OCIO, CDL) where the tool supports it. LUTs clip at their domain, normally 0 to 1, so superwhites vanish.

## Pitfalls

- **8-bit log footage** has too few codes for a strong grade. Banding in skies comes from the recording; dither and grain only disguise it.
- **Correcting after the output transform** fights clipped highlights. Move exposure changes before the look.
- **Full-range and limited-range confusion** at the LUT boundary lifts or crushes blacks identically on every shot.
- **Judging on an uncalibrated laptop** with night mode or adaptive brightness. Disable both, and use scopes for balance.

## Verify

- Run an identity cube through the same chain. Output matches input, apart from chroma resampling loss. If it does not, the plumbing is wrong before any look is involved.
- Pass a smooth 0 to 100% ramp and look for steps, reversals and clipping on the waveform.
- Shoot or find a grey card and chart: greys sit on the vectorscope centre, and skin falls near the skin-tone line for every camera.
- Cut between matched shots at full screen. A visible jump means shot matching is unfinished.
- A colleague re-renders from the repository alone and gets the same frame hash.

## References

- [OpenColorIO documentation](https://opencolorio.readthedocs.io/en/latest/)
- [ACES documentation](https://docs.acescentral.com/)
- [FFmpeg filters: lut3d](https://ffmpeg.org/ffmpeg-filters.html#lut3d-1)
