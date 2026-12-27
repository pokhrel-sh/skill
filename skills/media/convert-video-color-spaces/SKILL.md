---
name: convert-video-color-spaces
description: Convert video between BT.601, BT.709, BT.2020, HDR10 and HLG with correct matrix, range, transfer and tags. Use when an encode looks washed out, too dark or slightly green or orange compared with the source, when HDR footage turns grey in an SDR player, when blacks are crushed after a conversion, or when players disagree about the same file. Not for creative looks; see build-color-grading-pipelines.
license: MIT
metadata:
  subcategory: color
  technologies: ffmpeg, bt709, bt2020, hdr10, hlg
  stage: implement
  level: senior
  environment: any
  tools: ffmpeg, ffprobe
  outputs: conversion command, tagged output, patch measurements
  related: build-color-grading-pipelines, transcode-video-with-ffmpeg, implement-hdr-and-tone-mapping, manage-color-profiles-in-images, measure-video-quality-objectively
  version: '1.0'
  provenance: original
---

# Convert video color spaces

Four properties describe a video signal, and each needs its pixels and its tag to agree: matrix, range, transfer function and primaries. A wrong picture is always one of the four, so find out which before changing filters.

## Discover

```bash
ffprobe -v error -select_streams v:0 -show_entries \
  stream=pix_fmt,color_range,color_space,color_primaries,color_transfer -of default=nw=1 "$IN"
ffprobe -v error -select_streams v:0 -read_intervals '%+#1' -show_frames "$IN" | grep -E 'side_data_type|max_'
```

| Symptom | Suspect |
|---|---|
| Greens and reds slightly off, greys fine | Matrix, 601 against 709 |
| Lifted blacks and dull whites, or crushed both | Range, limited against full |
| Grey, flat, desaturated everywhere | PQ or HLG shown as SDR |
| Saturation wrong, hue mostly right | Primaries, 2020 against 709 |

When tags are `unknown`, players guess by resolution, which is why two players differ.

## Workflow

1. **Decide whether to retag or convert.** Retag if the pixels are right and the label is missing. This touches no pixels:

   ```bash
   ffmpeg -i in.mp4 -c copy -bsf:v h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1 tagged.mp4
   ```

2. **SDR matrix conversion**, SD to HD: `-vf "colorspace=all=bt709:iall=bt601-6-625"` (or `bt601-6-525` for NTSC material).
3. **RGB sources** (PNG sequences, screen capture) must be told their matrix. ffmpeg used BT.601 for an untagged pure red, giving Y'CbCr 81,90,240 where 709 is 63,102,240:

   ```text
   -vf "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"
   ```

4. **HDR to SDR needs tone mapping in linear light.** With a build that has libzimg:

   ```text
   -vf "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p"
   ```

   Recent builds can do it with `scale` alone, using `out_primaries`, `out_transfer`, `out_color_matrix` and `out_range`; `ffmpeg -h filter=scale` shows whether yours has them.
5. **Keep an HDR master.** SDR derived from HDR is one-way, and a second SDR version with another curve is often needed.

## Pitfalls

- **Output options that do not reach the file.** In ffmpeg 9, `-color_primaries` and `-color_trc` on the output were ignored whenever the frames said "unknown", while `-colorspace` changed the conversion matrix. Set tags with `setparams` inside the filter chain and read them back.
- **Stale HDR metadata.** Mastering display and light level data must not survive into SDR, and must survive into an HDR re-encode. Check side data in both cases.
- **8-bit PQ** bands badly. HDR stays at 10 bits or more from decode to encode.
- **HLG is not PQ.** HLG is relative to the display, PQ is absolute. Chains built for one give a wrong brightness on the other.
- **Dolby Vision phone clips** usually have an HLG base layer. Dropping the enhancement data is normal; treat the base as HLG.
- **QuickTime Player** renders 709-tagged files with a different gamma from most browsers. Do not "correct" the encode to match it.

## Verify

- Encode a frame of solid red, green, blue, white and 18% grey through the exact chain and read the Y'CbCr values from raw output. They match the values computed for the target matrix.
- ffprobe reports all four properties, none `unknown`.
- Compare a frame from source and result side by side on a calibrated screen, including skin and a bright sky.
- For HDR, check on real HDR hardware as well as in a tone-mapping player.

## References

- [FFmpeg filters: scale, colorspace and tonemap](https://ffmpeg.org/ffmpeg-filters.html#colorspace)
- [FFmpeg wiki: colorspace](https://trac.ffmpeg.org/wiki/colorspace)
- [ITU-R BT.2100: HDR image parameters](https://www.itu.int/rec/R-REC-BT.2100/en)
