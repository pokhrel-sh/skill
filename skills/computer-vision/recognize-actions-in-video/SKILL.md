---
name: recognize-actions-in-video
description: Classify or localise actions in video with sound clip sampling, single-frame baselines, streaming decisions and leak-free splits. Use when a video model learns the background, short actions are missed, offline accuracy collapses on live streams, decoding starves the GPU, or alerts fire several times for one event.
license: MIT
metadata:
  subcategory: video
  technologies: pytorch, torchcodec, v-jepa, videomae
  stage: implement
  level: senior
  environment: gpu
  tools: python, ffmpeg
  outputs: clip definition, trained model, event-level evaluation
  related: estimate-human-pose, track-multiple-objects, build-realtime-vision-pipelines, split-data-for-honest-evaluation, use-foundation-vision-models
  version: '1.0'
  provenance: original
---

# Recognize actions in video

End state: results are given per event in continuous video, with false alarms per hour, not only as accuracy on trimmed clips.

## Decisions

| Situation | Start with |
|---|---|
| Action visible in one frame (cooking, swimming) | Image model on sampled frames |
| Body movement, fixed camera, little data | Keypoints over time with a small temporal model |
| Interaction with objects, fine motion | Video transformer or 3D network, fine-tuned |
| Start and end times needed | Temporal localisation on dense features |
| Several people at once | Track people first, classify each tube |

V-JEPA 2 code is MIT; the original VideoMAE repository is not under a permissive licence, while VideoMAE V2 code is MIT. Verify the terms for the weights and for the pretraining data.

## Workflow

1. **Define the event**: what starts it, what ends it, the shortest duration, and how close two events must be to count as one.
2. **Run a single-frame baseline and a shuffled-frame test.** If neither loses accuracy, your labels do not need motion, or the scene gives the answer away.
3. **Choose span before frame count.** Decide how many seconds the action takes, then sample enough frames across it. Sixteen frames in 0.5 s cannot show a lift that takes 3 s.
4. **Sample by timestamp**, since phone and network cameras have variable frame rates:

   ```python
   from torchcodec.decoders import VideoDecoder

   def clip(path, start_s, span_s=3.0, n=16):
       decoder = VideoDecoder(path)
       last = decoder.metadata.duration_seconds - 0.05
       times = [min(start_s + span_s * (i + 0.5) / n, last) for i in range(n)]
       return decoder.get_frames_played_at(seconds=times).data  # uint8, N x C x H x W
   ```

5. **Train with hard negatives** from the real cameras: sitting down, bending, tying shoes, empty scenes.
6. **Turn scores into events** with smoothing, separate on and off limits, a minimum length and a pause after each alert.

## Pitfalls

- **Trimmed datasets have no "nothing" class.** Live video is over 99% nothing, so a 1% false positive rate per window means constant alarms.
- **Clips of one recording in both splits** inflate results heavily. Split by source video, person and site.
- **Models learn the place.** Falls recorded only on a mat become a mat detector. Swap backgrounds, or test with staged events at a new site.
- **Horizontal flips change the label** for "turn left", and speed changes alter "walk" and "run".
- **Decoding is the usual bottleneck.** Seeking in long GOPs decodes many unused frames. Re-encode training clips to short GOPs at the target size, and watch GPU utilisation.
- **Averaging many views at test time** adds a few points in papers, and multiplies cost live. Report the single-view figure.
- **Overlapping windows give several detections of one event.** Merge before counting.
- **Bidirectional or centred windows see the future.** Live delay is at least half the window.

## Verify

- Annotate hours of continuous footage, and report event recall at a set number of false alarms per day, with detection delay.
- Break results down by camera, light and person.
- Replay the recordings through the production pipeline at real speed, and compare events with the offline result.
- Review each missed event as video. Decide whether sampling, detector or classifier caused it.

## References

- [TorchCodec documentation](https://meta-pytorch.org/torchcodec/stable/index.html)
- [V-JEPA 2](https://github.com/facebookresearch/vjepa2#readme)
- [Temporal Relational Reasoning in Videos](https://arxiv.org/abs/1711.08496)
