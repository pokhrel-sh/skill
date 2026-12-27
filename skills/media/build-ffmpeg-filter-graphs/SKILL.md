---
name: build-ffmpeg-filter-graphs
description: Compose ffmpeg filter_complex graphs for overlays, concatenation, crossfades, audio mixing and multi-output renders. Use when ffmpeg prints "Input link parameters do not match", "Error reinitializing filters" or "timebase do not match", when an overlay appears at the wrong time, or when mixed audio comes out too quiet. Not for single-file conversion; see transcode-video-with-ffmpeg.
license: MIT
metadata:
  subcategory: video
  technologies: ffmpeg
  stage: implement
  level: mid
  environment: any
  tools: ffmpeg, ffprobe
  outputs: filter graph, rendered file, negotiated-format log
  related: transcode-video-with-ffmpeg, fix-audio-video-sync, build-color-grading-pipelines, convert-video-color-spaces
  version: '1.0'
  provenance: original
---

# Build ffmpeg filter graphs

Aim for a graph in which every branch is normalised before it meets another, every timestamp starts where you think it does, and the conversions ffmpeg inserts are ones you chose.

## Workflow

1. **Draw the streams first**: inputs on the left, outputs on the right, one label per edge. Fan out with `split` or `asplit`, so each label has one producer and one consumer.
2. **Normalise every branch before joining.** `concat` and `xfade` compare size, sample aspect ratio, frame rate, pixel format and timebase, and fail on any difference:

   ```bash
   ffmpeg -i intro.mp4 -i main.mp4 -filter_complex "
     [0:v]scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:-1:-1,setsar=1,fps=30,format=yuv420p,settb=AVTB[v0];
     [1:v]scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:-1:-1,setsar=1,fps=30,format=yuv420p,settb=AVTB[v1];
     [0:a]aresample=48000,aformat=channel_layouts=stereo[a0];
     [1:a]aresample=48000,aformat=channel_layouts=stereo[a1];
     [v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]" \
     -map "[v]" -map "[a]" -c:v libx264 -crf 20 -c:a aac joined.mp4
   ```

3. **Handle time explicitly.** `trim` keeps the original timestamps, so follow it with `setpts=PTS-STARTPTS` (`asetpts` for audio). To start an overlay at 3 s, shift it: `setpts=PTS-STARTPTS+3/TB`.
4. **Say what happens when an overlay ends.** The default repeats its last frame. Use `eof_action=pass` to remove it, or `shortest=1` to stop the output.
5. **Move long graphs to a file**: `-/filter_complex graph.txt`. The older `-filter_complex_script` no longer exists in ffmpeg 9.
6. **Prototype cheaply.** Add `-t 5`, or replace inputs with `-f lavfi -i testsrc2=s=1280x720:d=5`, until the structure is right. Then run on the real source, which stays untouched.

## Decisions

- Same codec, size and timebase in every clip: use the `concat` demuxer with `-c copy`. There is no generation loss and no graph.
- Different clips: use the `concat` filter and accept a re-encode.
- Crossfade: `xfade` with `offset` equal to the first clip's length minus the fade, plus `acrossfade` for audio. The total shrinks by the fade length, which breaks subtitles timed against the originals.

## Pitfalls

- **`amix` lowers the level.** By default it scales inputs down, so two sources each lose about 6 dB. Set `normalize=0` and control peaks yourself with `volume` and `alimiter`.
- **Hidden conversions.** Filters that work in RGB pull in an automatic scaler. `-v verbose` prints `auto-inserting filter 'auto_scale_0'` with the formats on each side. Where that costs quality or uses the wrong matrix, write the `scale` and `format` yourself.
- **Semi-transparent logos with fringes**: overlay blends in YUV 4:2:0 by default. `overlay=format=auto` with an RGBA input keeps edges clean.
- **Escaping in `drawtext`** happens at three levels: option, graph and shell. Use `textfile=` rather than fighting quotes. If the filter is missing, the build lacks libfreetype.
- **`setpts` does not change audio speed.** Pair `setpts=PTS/1.5` with `atempo=1.5`.

## Verify

- `ffprobe -show_entries stream=codec_type,start_time,duration` shows audio and video starting at 0 and ending within a frame of each other. An untouched `trim` shows a start of 2.0 instead.
- Extract the frames at each seam (`-ss T -frames:v 1`) and look at them.
- Search the verbose log for `auto_scale` and `auto_aresample`, and account for each one.
- Compare `volumedetect` peaks before and after mixing.

## References

- [FFmpeg filters: filtergraph syntax and escaping](https://ffmpeg.org/ffmpeg-filters.html#Filtergraph-syntax-1)
- [FFmpeg filters: overlay](https://ffmpeg.org/ffmpeg-filters.html#overlay-1)
- [FFmpeg filters: concat](https://ffmpeg.org/ffmpeg-filters.html#concat)
