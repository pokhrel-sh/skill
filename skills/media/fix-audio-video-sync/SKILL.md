---
name: fix-audio-video-sync
description: Diagnose and repair lip-sync errors by separating a constant offset from drift and from local jumps. Use when audio is ahead of or behind the picture, when sync is fine at the start but wrong by the end, when a screen recording goes out of sync after editing, or when sync breaks after concatenating clips. Not for aligning separate recorders; see synchronize-multi-source-recordings.
license: MIT
metadata:
  subcategory: video
  technologies: ffmpeg
  stage: debug
  level: mid
  environment: any
  tools: ffmpeg, ffprobe
  outputs: sync diagnosis, corrected file, measured offset before and after
  related: synchronize-multi-source-recordings, transcode-video-with-ffmpeg, build-ffmpeg-filter-graphs, record-media-in-browsers
  version: '1.0'
  provenance: original
---

# Fix audio and video sync

Classify the error before touching anything. The three kinds have different causes, and the fix for one makes another worse.

## Discover

Measure the error near the start, middle and end, using a clap, a door or a plosive ("p", "b") that is visible and audible. Then read the timing data:

```bash
ffprobe -v error -show_entries \
  stream=codec_type,start_time,duration,r_frame_rate,avg_frame_rate,sample_rate -of compact "$IN"
```

| Error at start, middle, end | Kind | Likely cause |
|---|---|---|
| Same everywhere | Offset | Capture latency, lost start time, codec priming |
| Grows steadily | Drift | Variable frame rate forced to constant, wrong sample rate, 23.976 against 24 |
| Fine, then jumps | Discontinuity | Dropped packets, joined clips, timestamp reset |

Useful signatures: 23.976 treated as 24 drifts 3.6 s per hour. 44.1 kHz played as 48 kHz drifts by 8.8% and also raises pitch. `r_frame_rate` differing from `avg_frame_rate` points to variable frame rate, normal for phones and screen recorders.

## Workflow

1. **Work on a copy.** Write the measured error in milliseconds at three points as the baseline.
2. **Offset**: shift one stream without re-encoding. This delays audio by 250 ms:

   ```bash
   ffmpeg -i "$IN" -itsoffset 0.25 -i "$IN" -map 0:v -map 1:a -c copy fixed.mp4
   ```

   A negative value advances it.
3. **Variable frame rate**: convert to constant before editing, dropping or repeating frames against the clock: `-fps_mode cfr -r 30 -c:a copy`. Never fix it with `setpts=N/30/TB`, which numbers frames evenly and creates the very drift you are chasing.
4. **Drift from a clock or rate mismatch**: resample the audio by the measured ratio with `aresample=192000,asetrate=192000*RATIO,aresample=48000`. The ratio is the audio duration divided by the video duration for the same events.
5. **Gaps from lost audio packets**: `-af aresample=async=1:first_pts=0` inserts silence where timestamps have holes, instead of pulling later audio forward.
6. **Joined clips**: make each clip's audio and video equal in length first (`apad` with `-shortest`). Twenty milliseconds of mismatch per clip adds up over a hundred clips.

## Pitfalls

- **Players disagree on edit lists.** An MP4 can carry an offset as an edit list, which some players and most editors ignore. If one application shows sync and another does not, bake the offset in by re-encoding the audio.
- **`atempo` for tiny corrections** is imprecise. In a test at 100 ppm it removed only about half the drift; the resampling route left under 1 ppm.
- **Your monitor lies.** Bluetooth headphones and TV processing add 100 to 300 ms. Judge on wired output or by measuring waveforms and frames.
- **`-shortest` with copied streams** can cut a little past or before the true end because of buffering. Check the tail.

## Verify

- Repeat the three-point measurement. ITU-R BT.1359 puts the detectability thresholds at about 45 ms with sound early and 125 ms with sound late, so aim within those everywhere.
- The stream durations differ by less than a frame plus one audio packet.
- Open the result in a browser, VLC and an editor, because edit-list handling differs between them.
- Re-check after any later remux or concatenation step.

## References

- [FFmpeg filters: aresample](https://ffmpeg.org/ffmpeg-filters.html#aresample-1)
- [ffmpeg options: itsoffset and fps_mode](https://ffmpeg.org/ffmpeg.html#Main-options)
- [ITU-R BT.1359: relative timing of sound and vision](https://www.itu.int/rec/R-REC-BT.1359/en)
