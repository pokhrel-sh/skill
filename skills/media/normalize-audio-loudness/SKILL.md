---
name: normalize-audio-loudness
description: Bring audio or video soundtracks to a target integrated loudness and true-peak ceiling with a two-pass measurement. Use when episodes or clips play at different volumes, when a platform rejects or turns down a master, when ffmpeg loudnorm makes audio pump or outputs a 192 kHz file, or when asked for -14, -16 or -23 LUFS. Not for removing noise; see clean-noisy-audio-recordings.
license: MIT
metadata:
  subcategory: audio
  technologies: ffmpeg, ebu-r128, itu-r-bs1770
  stage: implement
  level: mid
  environment: any
  tools: ffmpeg
  outputs: normalised audio, measured loudness report
  related: clean-noisy-audio-recordings, choose-audio-codecs, transcode-video-with-ffmpeg, build-ffmpeg-filter-graphs
  version: '1.0'
  provenance: original
---

# Normalize audio loudness

Each file should reach the target by one constant gain, so its dynamics are untouched, and the delivered (encoded) file should be the one you measured.

## Decisions

Take the target from the destination's current delivery spec. Common starting points:

| Destination | Integrated | True peak |
|---|---|---|
| European broadcast (EBU R128) | -23 LUFS | -1 dBTP |
| US broadcast (ATSC A/85) | -24 LKFS | -2 dBTP |
| Podcasts | -16 LUFS | -1 dBTP |
| Music streaming services | about -14 LUFS playback level | -1 dBTP |

Services that normalise on playback turn loud masters down. Crushing a master to -8 LUFS therefore costs dynamics and gains no loudness there.

## Workflow

1. **Measure**, leaving the source alone:

   ```bash
   ffmpeg -nostats -hide_banner -i "$IN" \
     -af loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json -f null -
   ```

2. **Apply with the measured values and `linear=true`**, setting the sample rate explicitly:

   ```bash
   ffmpeg -i "$IN" -af "loudnorm=I=-16:TP=-1.5:LRA=11:measured_I=$I:measured_TP=$TP:measured_LRA=$LRA:measured_thresh=$THRESH:offset=$OFFSET:linear=true:print_format=summary" \
     -ar 48000 -c:a pcm_s24le "$OUT"
   ```

3. **Read `Normalization Type` in the second pass.** `Linear` is what you asked for. `Dynamic` means the filter gave up and is riding the gain.
4. **If it says Dynamic**, one of two conditions failed: the source's loudness range exceeds the `LRA` you gave, or the needed gain would push the peak past `TP`. Raise `LRA` to at least the measured value. For the peak case, limit the peaks first or accept a quieter result.
5. **Encode from the normalised lossless file**, then measure again. Lossy encoding can raise true peaks, which is why the working ceiling is -1.5 and not -1.

## Pitfalls

- **One pass is a compressor.** `loudnorm` without measured values always runs dynamically. That suits a live feed and audibly pumps on speech with pauses.
- **192 kHz surprises.** Dynamic mode upsamples for peak detection and leaves the output there, unless `-ar` follows.
- **Mono speech reads 3 LU low.** A mono file measures 3 LU below the same signal played from two speakers. Use `dual_mono=true` when mono will be heard as centred stereo, or mono episodes come out 3 LU louder than stereo ones.
- **Peak normalisation is not loudness normalisation.** One door slam sets the peak and leaves the speech quiet.
- **Albums, or scenes of one programme**: measure the whole and apply a single gain. Per-track processing destroys intended contrast.
- **Very quiet files** may ask for 25 dB of gain, which brings the noise floor along. Clean first.

## Verify

- `ffmpeg -nostats -i "$FINAL" -af ebur128=peak=true:framelog=quiet -f null -` on the delivered file: integrated within 0.5 LU of target, true peak at or below the ceiling.
- `LRA` of output and input agree within about 1 LU when the type was Linear.
- A batch report lists every file with input, output and type, and flags each Dynamic for a listen.
- Play three normalised files back to back without touching the volume.

## References

- [FFmpeg filters: loudnorm](https://ffmpeg.org/ffmpeg-filters.html#loudnorm)
- [EBU R128](https://tech.ebu.ch/publications/r128)
- [ITU-R BS.1770](https://www.itu.int/rec/R-REC-BS.1770/en)
