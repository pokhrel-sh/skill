---
name: synchronize-multi-source-recordings
description: Align separately recorded cameras and audio recorders of the same event by cross-correlating their sound, including clock drift over long takes. Use when an external recorder must replace camera audio, when multicam clips line up at the start but slip by the end, when there was no clap or timecode, or when automating alignment for many files. Not for one file whose own audio is late; see fix-audio-video-sync.
license: MIT
metadata:
  subcategory: audio
  technologies: ffmpeg, python
  stage: implement
  level: senior
  environment: any
  tools: ffmpeg, python3
  outputs: offset and drift per device, aligned files
  related: fix-audio-video-sync, clean-noisy-audio-recordings, build-ffmpeg-filter-graphs
  version: '1.0'
  provenance: original
---

# Synchronize multi-source recordings

Every device gets two numbers against one reference: an offset and a clock ratio. One offset alone is enough only for short takes.

## Why drift matters

Consumer recorders run on free-running clocks that differ by tens of parts per million. At 50 ppm the error reaches 180 ms after an hour, well past visible lip-sync error, although the first minute looked perfect.

## Workflow

1. **Choose the reference**: the device that ran longest without stopping and has the clearest sound, usually the audio recorder. Cameras often split long takes into files; join those losslessly before measuring.
2. **Measure** with the bundled script. It correlates several windows and fits a line through the offsets:

   ```bash
   python3 scripts/measure_offset.py recorder.wav camera_b.mp4 --max-offset 300 --points 7
   ```

   It needs ffmpeg on `PATH` and only reads its inputs. `offset_at_start_s` is positive when the event occurs later in the second file. `drift_ppm` is that file's clock error against the reference.
3. **Check the fit before using it.** `residual_ms` under 1 to 2 ms in all windows means a clean linear drift. A step between windows means dropped samples or a paused device: split there and align each part.
4. **Correct the audio-only device** where possible, since resampling audio is invisible and retiming video is not. For a file with a positive offset and a ratio of `1 + drift_ppm / 1e6`:

   ```bash
   ffmpeg -ss "$OFFSET" -i camera_b_audio.wav \
     -af "aresample=192000,asetrate=192000*$RATIO,aresample=48000" -c:a pcm_s24le aligned.wav
   ```

   A negative offset needs leading silence instead: `adelay=MILLISECONDS:all=1`.
5. **Keep the originals and store the numbers** in a sidecar file, so an editor can apply them non-destructively.

## Pitfalls

- **`asetrate` takes whole hertz.** At 48 kHz one step is 21 ppm, or 75 ms per hour. Going through 192 kHz cuts that to about 5 ppm.
- **`atempo` is the wrong tool for this.** Its overlap windows cannot represent such small changes accurately; on a 100 ppm test file it left about half the drift.
- **Distance adds real delay.** Sound travels about 34 cm per millisecond, so a camera 20 m from the stage hears everything 58 ms late. Correlation aligns the sounds, which leaves that camera's picture early by the same amount. Subtract the distance when lip-sync on that angle matters.
- **Repetitive sound** (music with a loop, applause, a metronome) produces several equal peaks. A `confidence` near 1 marks those windows; move or lengthen them.
- **Automatic gain and noise suppression** on phones reshape the waveform. Onset-based matching tolerates this, sample-level matching less so.
- **Timecode drifts as well** unless devices are locked together or re-jammed every few hours.

## Verify

- Run the script again on the aligned file: offset under 5 ms at the start and drift under 2 ppm.
- Mix reference and aligned track at equal level. Hollow comb filtering is acceptable, a distinct echo is not. Listen at the start, middle and end.
- Look at a plosive or a hand clap on every angle near the end of the longest take.
- Test the pipeline on a pair with a known shift that you created, so a sign error shows up before real footage does.

## References

- [FFmpeg filters: axcorrelate](https://ffmpeg.org/ffmpeg-filters.html#axcorrelate)
- [FFmpeg filters: asetrate](https://ffmpeg.org/ffmpeg-filters.html#asetrate)
- [SciPy: signal.correlate](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.correlate.html)
