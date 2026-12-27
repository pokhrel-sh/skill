---
name: transcode-video-with-ffmpeg
description: Convert, compress, trim or remux video files with ffmpeg so the result plays everywhere and nothing is silently lost. Use when an encoded MP4 is black or refuses to play in Safari or QuickTime, when x264 says "height not divisible by 2", when extra audio tracks vanish, or when batch conversions skip files. Not for overlays and multi-input edits; see build-ffmpeg-filter-graphs.
license: MIT
metadata:
  subcategory: video
  technologies: ffmpeg, h264, hevc, aac
  stage: implement
  level: mid
  environment: any
  tools: ffmpeg, ffprobe
  outputs: transcode command, verified output file
  related: build-ffmpeg-filter-graphs, choose-video-codecs-and-containers, measure-video-quality-objectively, convert-video-color-spaces, use-hardware-video-encoding
  version: '1.0'
  provenance: original
---

# Transcode video with ffmpeg

End state: an output that decodes without errors from first to last frame, contains every stream you meant to keep, and sits beside an untouched source.

## Discover

```bash
ffprobe -v error -show_entries \
  format=duration,bit_rate:stream=index,codec_type,codec_name,profile,pix_fmt,width,height,avg_frame_rate,color_space,color_transfer \
  -of json "$IN"
```

Read four things before choosing flags: whether the codec already suits the target (then only remux), `pix_fmt` (10-bit or 4:4:4 needs a decision), `color_transfer` (`smpte2084` or `arib-std-b67` means HDR, which needs tone mapping, not a plain re-encode), and how many audio and subtitle streams exist.

## Workflow

1. **Remux if you can.** `ffmpeg -i in.mkv -map 0 -c copy out.mp4` takes seconds and loses nothing. Re-encode only for codec, size, resolution or frame-accurate cutting.
2. **Map streams yourself.** Without `-map`, ffmpeg keeps one video and one audio stream and drops the rest without an error.
3. **Encode by quality, not bitrate**, for files:

   ```bash
   ffmpeg -nostdin -i "$IN" -map 0:v:0 -map '0:a?' \
     -c:v libx264 -preset slow -crf 20 \
     -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p" \
     -c:a aac -b:a 160k -movflags +faststart "$OUT"
   ```

   Start at CRF 20 for x264 and 24 for x265, then adjust on your own footage. The two scales are not equivalent.
4. **For HEVC in MP4, add `-tag:v hvc1`.** Apple players ignore the `hev1` tag, which looks like a corrupt file.
5. **Cutting**: `-ss` before `-i` with `-c copy` can only begin at a keyframe, so players show extra or frozen frames at the start. Re-encode when the cut must be exact.
6. **Write to a temporary name** and rename after the checks below, so a crash never leaves a plausible-looking partial file.

## Pitfalls

- **Inheriting the source pixel format.** Feed x264 RGB or 10-bit frames and it produces `High 4:4:4 Predictive` or `High 10`, which most phones, browsers and hardware decoders reject. `format=yuv420p` prevents it.
- **Shell loops that lose filenames.** Inside `while read`, ffmpeg reads the loop's stdin and eats characters, so later names arrive as `e_number_3.mov`. `-nostdin` fixes it.
- **`-vsync` is gone** in ffmpeg 9; use `-fps_mode cfr` or `vfr`. Check `ffmpeg -version` before pasting old recipes.
- **zsh and `?`**: unquoted `-map 0:a?` fails with "no matches found".
- **Interlaced sources** (broadcast, DV, some camcorders) need `bwdif` before scaling, or combing is baked in. `-vf idet` reports the field statistics.

## Verify

- A complete decode under `-xerror`. A file cut in half still reports its full duration when the index is at the front, and plain ffmpeg exits 0 on it; only this fails:

  ```bash
  ffmpeg -v error -xerror -i "$OUT" -map 0 -f null - && echo decodes
  ```

- Stream count and duration match the source to within a frame or two.
- `pix_fmt=yuv420p` and an expected profile in ffprobe.
- Watch the first ten seconds, a dark scene and the end on the least capable target device.
- Keep the source until someone has done that; a second lossy pass cannot recover detail.

## References

- [ffmpeg documentation: stream selection](https://ffmpeg.org/ffmpeg.html#Stream-selection)
- [FFmpeg wiki: H.264 encoding guide](https://trac.ffmpeg.org/wiki/Encode/H.264)
- [ffprobe documentation](https://ffmpeg.org/ffprobe.html)
