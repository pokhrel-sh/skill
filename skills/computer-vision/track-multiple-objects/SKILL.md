---
name: track-multiple-objects
description: Keep stable identities for many objects across video frames by tuning detection thresholds, association, motion and re-identification. Use when ids switch at crossings, counts are inflated, tracks die behind obstacles, sv.ByteTrack is missing after an upgrade, or a moving camera breaks tracking.
license: MIT
metadata:
  subcategory: video
  technologies: trackers, supervision, bytetrack, bot-sort
  stage: implement
  level: mid
  environment: gpu, any
  tools: python, trackeval
  outputs: tracker configuration, HOTA report, counting logic
  related: train-object-detectors, build-realtime-vision-pipelines, recognize-actions-in-video, implement-extended-kalman-filters, compute-optical-flow
  version: '1.0'
  provenance: original
---

# Track multiple objects

End state: identity errors are measured apart from detection errors, tracker parameters are in seconds, and business counts survive an identity switch.

## Decisions

| Situation | Start with |
|---|---|
| Fixed camera, normal frame rate | ByteTrack: motion only, two confidence levels |
| Moving camera | BoT-SORT, which compensates camera motion |
| Irregular motion, similar looks (dancers, players) | OC-SORT or C-BIoU |
| Long occlusion, distinct looks | Add appearance embeddings (re-identification) |
| Fewer than about 5 frames per second | Appearance or wide search; box overlap between frames is gone |

`trackers` (Apache-2.0) implements these with one `update(detections)` interface. BoxMOT covers more methods, but is AGPL-3.0. Recent `supervision` releases no longer contain `sv.ByteTrack`; use `ByteTrackTracker` from `trackers`.

## Workflow

1. **Measure the detector first.** With oracle boxes nearly any tracker works. If recall is poor, tune that.
2. **Pass low-confidence boxes through.** ByteTrack recovers occluded objects from them. A 0.5 filter in front of it switches off its main idea.
3. **Set time limits in seconds**, and convert by actual frame rate. "30 lost frames" is 1 s at 30 fps and 6 s at 5 fps.
4. **Call the tracker on every frame**, including frames without detections, so that prediction and ageing continue.
5. **Count with rules above identity**: a line with direction and hysteresis, or an entry and an exit zone, plus a minimum track length.

```python
import supervision as sv
from trackers import ByteTrackTracker

tracker = ByteTrackTracker()

def step(boxes_xyxy, scores, class_ids):
    detections = sv.Detections(xyxy=boxes_xyxy, confidence=scores, class_id=class_ids)
    return tracker.update(detections)
```

## Pitfalls

- **MOTA hides identity problems.** It is dominated by detection and can be high while ids switch constantly. HOTA separates detection (DetA) from association (AssA); IDF1 rewards long correct identities.
- **Skipping frames to save time** breaks overlap matching for fast objects long before it hurts detection.
- **Motion is modelled in image space.** Near the camera the same speed covers many more pixels, so one gate does not suit the full frame. Track in ground-plane coordinates if you have a calibrated fixed camera.
- **Re-identification degrades on uniforms, top views and small crops.** It then causes switches instead of preventing them. Test it by itself on your crops.
- **Classes that flicker** between car and truck split tracks when matching runs per class. Associate without class and vote over the track.
- **Duplicated detections create ghost tracks** beside real ones. Fix suppression upstream.
- **A reconnecting stream** jumps in time. Reset the tracker after gaps instead of letting it predict through them.
- **Persistent identities of people** may be biometric data under laws such as the GDPR. Keep ids per session, and involve a privacy specialist.

## Verify

- Annotate five clips of a minute with ids, including crossings and occlusions, and report HOTA, DetA, AssA and IDF1.
- Compare unique counts with a manual count for one busy and one quiet hour.
- Rerun at half the frame rate. A collapse shows how close the system is to its limit.
- Render ids with trails, and list each switch with its cause: missed detection, crossing, or re-entry.

## References

- [trackers](https://github.com/roboflow/trackers#readme)
- [ByteTrack](https://arxiv.org/abs/2110.06864)
- [HOTA metric](https://arxiv.org/abs/2009.07736)
- [TrackEval](https://github.com/JonathonLuiten/TrackEval)
