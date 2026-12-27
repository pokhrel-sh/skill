---
name: measure-video-quality-objectively
description: Score encoded video against its source with VMAF, XPSNR or SSIM and turn the scores into encoder decisions. Use when comparing codecs or CRF values, when asked whether an encode looks as good as the original, when VMAF scores seem impossibly low or high, or when adding a quality gate to an encoding pipeline. Not for still images; see compress-images-without-visible-loss.
license: MIT
metadata:
  subcategory: video
  technologies: ffmpeg, vmaf, xpsnr, ssim
  stage: test
  level: senior
  environment: any
  tools: ffmpeg with libvmaf, python
  outputs: per-frame scores, bitrate-quality curve, pass threshold
  related: encode-adaptive-bitrate-ladders, transcode-video-with-ffmpeg, use-hardware-video-encoding, compress-images-without-visible-loss
  version: '1.0'
  provenance: original
---

# Measure video quality objectively

You want scores that move for the right reason: same frames, same resolution, right model, and a low percentile reported beside the mean.

## Workflow

1. **Calibrate the setup before trusting it.** Score the reference against itself. VMAF lands near 100, often just under it. Anything clearly lower means the inputs are not aligned.
2. **Run the comparison, distorted input first**:

   ```bash
   ffmpeg -nostats -i distorted.mp4 -i reference.mov -lavfi "
     [0:v]setpts=PTS-STARTPTS,scale=1920:1080:flags=bicubic,format=yuv420p[d];
     [1:v]setpts=PTS-STARTPTS,format=yuv420p[r];
     [d][r]libvmaf=model=version=vmaf_v0.6.1:n_threads=8:feature=name=psnr:log_fmt=json:log_path=vmaf.json" \
     -f null -
   ```

   Scale the distorted video up to the reference size, because that is what the viewer's screen does. Never scale the reference down.
3. **Report the tail.** `pooled_metrics` holds min, mean and harmonic mean. Compute the 1st percentile from `frames[].metrics.vmaf`; two seconds of blocking in a ten-minute clip hardly touch the mean.
4. **Compare curves, not points.** Encode at four or more rates per codec, fix the preset and record speed. "Better" means less bitrate at equal score, commonly summarised as BD-rate.
5. **Set the gate from people.** Have a few viewers mark the point at which they notice, on your content and screen, and use that score as the threshold.

## Decisions

| Question | Metric |
|---|---|
| Will viewers on a TV or laptop notice? | VMAF `vmaf_v0.6.1`, trained for 1080p at three screen heights |
| 4K at a closer distance | `vmaf_4k_v0.6.1` |
| Is the encoder really better, or just sharpening? | The NEG model, `vmaf_v0.6.1neg` |
| Fast check with no trained model | XPSNR (`xpsnr` filter in recent builds) |
| Did a supposedly lossless step change anything? | `framemd5`, not a perceptual score |

## Pitfalls

- **Swapped inputs give a believable wrong number.** On a synthetic test pattern, swapping turned 74 into 93 with no warning.
- **A one-frame offset** scored 30 on otherwise identical video. Suspect dropped or duplicated frames whenever a score collapses, and compare frame counts first.
- **VMAF can be gamed.** Adding `unsharp` to that same bad encode raised standard VMAF from 74 to 84, but NEG from 70 to 74. Use NEG for codec comparisons and for vendor claims.
- **Scores from different models or resolutions are not comparable.** The 4K model rates the same clip higher.
- **HDR and film grain** fall outside the training data of the default models. Treat those scores as relative at best, and look.
- **`n_subsample`** speeds up runs but can skip exactly the frames that fail.

## Verify

- The self-comparison is recorded with the results, along with the model name and the ffmpeg and libvmaf versions.
- Both inputs decode to the same number of frames (`ffprobe -count_frames`).
- Export the five lowest-scoring frames from source and encode and look at each pair. If they look fine, the metric or alignment is wrong; if high-scoring frames look bad, so is the model choice.
- Re-running the command gives the same score to the last digit.

## References

- [Netflix VMAF repository](https://github.com/Netflix/vmaf)
- [FFmpeg filters: libvmaf](https://ffmpeg.org/ffmpeg-filters.html#libvmaf-1)
- [FFmpeg filters: xpsnr](https://ffmpeg.org/ffmpeg-filters.html#xpsnr-1)
