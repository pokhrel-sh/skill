---
name: clean-noisy-audio-recordings
description: Reduce hiss, hum, clicks, clipping and room noise in recordings using an ordered, non-destructive chain. Use when speech has background hum or fan noise, when denoising leaves watery or robotic artifacts, when a recording is clipped, or when preparing interviews for publication or transcription. Not for setting final level; see normalize-audio-loudness.
license: MIT
metadata:
  subcategory: audio
  technologies: ffmpeg
  stage: implement
  level: mid
  environment: any
  tools: ffmpeg, spectrogram viewer
  outputs: cleaned audio, removed-signal file, processing chain
  related: normalize-audio-loudness, build-ffmpeg-filter-graphs, synchronize-multi-source-recordings, choose-audio-codecs
  version: '1.0'
  provenance: original
---

# Clean noisy audio recordings

A good result is quieter between words and unchanged during them. Stop short of silence, since the ear forgives steady noise far more readily than processed speech.

## Discover

Look before filtering:

```bash
ffmpeg -i noisy.wav -lavfi showspectrumpic=s=1280x512:legend=1:scale=log spectrum.png
ffmpeg -nostats -i noisy.wav -af astats=measure_perchannel=none -f null -
```

- Horizontal lines at 50 or 60 Hz and their multiples: mains hum.
- Even haze: broadband hiss or air conditioning.
- Full-height vertical lines: clicks.
- Flat waveform tops and a peak level stuck just under 0 dB: clipping.
- Smearing after each word: room reverberation. None of the filters below fix that; move the microphone next time, or use a trained dereverberation model.

## Workflow

Order matters, because each stage assumes the previous defect is gone. Work in 24-bit PCM and never overwrite the original.

1. **Repair clipping** (`adeclip`), before any filter changes the flat tops that detection relies on.
2. **Remove clicks** (`adeclick`). Denoisers smear a click into a chirp.
3. **High-pass at 70 to 90 Hz** for speech.
4. **Notch the hum** at the fundamental and the harmonics you saw. Narrow notches (`w` as a Q of about 30) leave the voice alone.
5. **Reduce broadband noise** last among repairs, gently, 6 to 12 dB:

   ```bash
   ffmpeg -i noisy.wav -af "highpass=f=80,bandreject=f=120:width_type=q:w=30,bandreject=f=180:width_type=q:w=30,afftdn=nr=12:nf=-40:tn=1" \
     -c:a pcm_s24le clean.wav
   ```

   `tn=1` follows a slowly changing floor. If the file has a stretch of pure noise, teach the filter from it instead:

   ```bash
   ffmpeg -i noisy.wav -af "asendcmd=c='0.2 afftdn sn start; 1.8 afftdn sn stop',afftdn=nr=15:nf=-35" \
     -c:a pcm_s24le clean.wav
   ```

6. **De-ess, equalise, compress**, then set loudness. Compressing before denoising raises the noise floor you are about to fight.

## Decisions

- Steady noise (fan, hiss): spectral methods such as `afftdn`.
- Changing noise (traffic, crowd): a neural speech model such as `arnndn` with a model file you supply. Expect it to damage music.
- **For speech recognition, try no denoising first.** Modern recognisers are trained on noisy speech, and artifacts can raise the word error rate. Compare both on ten minutes with a reference transcript.
- Two passes of 6 dB usually sound better than one of 12.

## Pitfalls

- **Musical noise** (watery twinkling) means the reduction is too deep or the floor estimate too high. Lower `nr` before adding smoothing.
- **Gates chop word endings.** Use a limited range (`agate=range=0.1`), not full mute.
- **Stereo room recordings** lose their image if channels are cleaned with different noise profiles.
- **Cleaning after lossy compression** is less effective, because codec artifacts fluctuate like noise.

## Verify

- Listen to what you removed. Any intelligible speech in this file means the chain is too aggressive:

  ```bash
  ffmpeg -i noisy.wav -i clean.wav \
    -filter_complex "[1:a]volume=-1[i];[0:a][i]amix=inputs=2:normalize=0" removed.wav
  ```

- Measure RMS over the same silent second before and after. The drop should be close to the reduction you set.
- Compare at matched loudness. The louder version always sounds better.
- Check the first and last syllable of several sentences on headphones.

## References

- [FFmpeg filters: afftdn](https://ffmpeg.org/ffmpeg-filters.html#afftdn)
- [FFmpeg filters: arnndn](https://ffmpeg.org/ffmpeg-filters.html#arnndn)
- [FFmpeg filters: adeclip](https://ffmpeg.org/ffmpeg-filters.html#adeclip)
