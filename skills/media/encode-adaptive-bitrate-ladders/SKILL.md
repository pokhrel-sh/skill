---
name: encode-adaptive-bitrate-ladders
description: Design and encode the set of renditions a streaming player switches between, with aligned keyframes and bitrates chosen from measured quality. Use when playback stalls or flickers at quality switches, when segments across renditions have different lengths, when choosing per-title ladders, or when top rungs waste bandwidth on simple content. Not for manifests and CDN setup; see deliver-hls-and-dash-streams.
license: MIT
metadata:
  subcategory: video
  technologies: ffmpeg, h264, hevc, av1, hls, dash
  stage: design
  level: senior
  environment: any
  tools: ffmpeg, ffprobe, libvmaf
  outputs: ladder table, encode command, keyframe alignment check
  related: deliver-hls-and-dash-streams, measure-video-quality-objectively, choose-video-codecs-and-containers, use-hardware-video-encoding, build-low-latency-live-streaming
  version: '1.0'
  provenance: original
---

# Encode adaptive bitrate ladders

A finished ladder has identical keyframe times in every rung, peaks the player can plan for, and no rung that a viewer could not tell from its neighbour.

## Workflow

1. **Fix the segment grid first.** Two-second closed GOPs and 4 to 6 second segments suit VOD. The segment length must be a multiple of the GOP length in every rung.
2. **Find the useful range per title.** Encode a representative minute at several CRF values and at each candidate resolution, score each against the source at source resolution, and plot bitrate against VMAF. For each bitrate keep the resolution with the highest score. That upper envelope is the ladder.
3. **Choose rungs along it**, typically 1.5 to 2 times apart in bitrate. Stop at the top where extra bits no longer move the score by a visible amount (about 6 VMAF points is commonly treated as one noticeable step). Cartoons and slides may top out at a fraction of what sport needs.
4. **Set the floor from real networks**: the 5th percentile of measured client throughput, less audio and overhead.
5. **Encode every rung from the mezzanine**, never from a higher rung:

   ```bash
   ffmpeg -i mezzanine.mov -filter_complex \
     "[0:v]split=3[a][b][c];[a]scale=-2:720[v0];[b]scale=-2:480[v1];[c]scale=-2:360[v2]" \
     -map "[v0]" -map "[v1]" -map "[v2]" -map 0:a:0 \
     -c:v libx264 -preset slow -pix_fmt yuv420p \
     -force_key_frames "expr:gte(t,n_forced*2)" -sc_threshold 0 -x264-params open-gop=0 \
     -crf:v:0 21 -maxrate:v:0 3000k -bufsize:v:0 6000k \
     -crf:v:1 22 -maxrate:v:1 1400k -bufsize:v:1 2800k \
     -crf:v:2 23 -maxrate:v:2 700k  -bufsize:v:2 1400k \
     -c:a aac -b:a 128k ladder.mkv
   ```

   Capped CRF lets easy scenes fall well below the cap while `maxrate` bounds the peak the manifest must advertise.
6. **Keep audio in its own rendition**, so a video switch never re-buffers sound.

## Decisions

- Small catalogue or few views per title: one fixed ladder with capped CRF already gives most of the per-title saving.
- Popular titles: per-title analysis, and add an AV1 or HEVC ladder beside H.264. Do not mix codecs in one switching set, because many players cannot switch codec without a decoder reset.
- Live: use a constant or tightly capped rate. CRF without a cap can exceed the uplink on a hard scene.

## Pitfalls

- **`-g 48` at mixed frame rates** gives different keyframe times at 24, 25 and 29.97 fps. Forcing by time, as above, does not.
- **Scene-cut keyframes** move independently per rung if detection stays enabled; alignment then fails only on some content.
- **Upscaled rungs.** A 720p source does not gain a 1080p rung. Cap the ladder at source height.
- **Rungs that differ only in resolution** at nearly equal bitrate make the player oscillate.

## Verify

- Keyframe times are identical across rungs:

  ```bash
  for i in 0 1 2; do
    ffprobe -v error -select_streams v:$i -skip_frame nokey \
      -show_entries frame=pts_time -of csv=p=0 ladder.mkv | md5sum
  done
  ```

- Measure the peak over any one segment for each rung. It stays below twice the average for VOD.
- VMAF per rung (mean and 1st percentile) is recorded with the clip name, and each step up is visible in a side-by-side.
- Throttle a real player to 1.5 times each rung's bitrate and confirm it settles on that rung without repeated switching.

## References

- [Apple HLS authoring specification](https://developer.apple.com/documentation/http-live-streaming/hls-authoring-specification-for-apple-devices)
- [x264 rate control in the FFmpeg wiki](https://trac.ffmpeg.org/wiki/Encode/H.264)
- [Netflix: per-title encode optimization](https://netflixtechblog.com/per-title-encode-optimization-7e99442b62a2)
