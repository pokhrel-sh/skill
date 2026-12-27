---
name: enhance-degraded-images
description: Improve noisy, dark, blurred, hazy or low-resolution images for people or for a downstream model, without inventing evidence. Use when night footage is unreadable, denoising wipes out texture, CLAHE amplifies noise, or someone wants super-resolution on faces or licence plates. Not for resize and colour parity; see preprocess-images-without-artifacts.
license: MIT
metadata:
  subcategory: foundations
  technologies: opencv, pytorch
  stage: implement
  level: mid
  environment: any
  tools: opencv, python
  outputs: ordered enhancement chain, task-level comparison, disclosure note
  related: preprocess-images-without-artifacts, build-classical-opencv-pipelines, build-ocr-pipelines, evaluate-vision-models
  version: '1.0'
  provenance: original
---

# Enhance degraded images

End state: the enhancement improves a measured task or a viewer's rating, the original stays available, and generated detail is never presented as recorded detail.

## Workflow

1. **Name the purpose.** For human viewing, judge by preference and naturalness. For a model, judge only by the model's metric.
2. **Diagnose the cause.** Noise, low light, motion blur, defocus, compression, haze and low resolution need different tools, and combinations need an order.
3. **Fix capture first where possible**: exposure time, gain cap, infrared light, bitrate, cleaning the lens. Motion blur from a 1/15 s shutter cannot be undone reliably.
4. **Apply in physical order**: black level and defective pixels, denoise, deblur, white balance, tone and contrast, resize, sharpen last. Sharpening before denoising turns noise into texture.
5. **Use several frames when there is video.** Aligned temporal averaging of N frames reduces independent noise by the square root of N and adds real information, which no single-image method does.

```python
import cv2

def lift_shadows(bgr, clip=2.0, grid=(8, 8)):
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    light, a, b = cv2.split(lab)
    light = cv2.createCLAHE(clipLimit=clip, tileGridSize=grid).apply(light)
    return cv2.cvtColor(cv2.merge((light, a, b)), cv2.COLOR_LAB2BGR)
```

## Decisions

| Problem | First try | Then |
|---|---|---|
| Sensor noise | Temporal denoise, non-local means | Learned denoiser trained on this sensor |
| Low contrast | CLAHE on lightness | Exposure-aware tone curve |
| Blocks from compression | Raise bitrate; mild deblocking | Learned artefact removal |
| Small text or objects | Crop at native resolution, higher input size | Super-resolution, tested on the task |
| Detector weak at night | Train with matching degradations | Enhancement in front of the detector |

## Pitfalls

- **Better-looking images may lower accuracy.** Detectors learned from noisy, compressed data; smoothing removes the cues they use. Training with synthetic degradation frequently beats cleaning at inference.
- **Super-resolution invents plausible characters and faces.** A plate read from a generated image is a guess by the model's prior. Do not use it for identification or as evidence, and label such output.
- **PSNR rewards blur.** A smooth result can beat a sharper, more faithful one. Report a perceptual measure such as LPIPS, plus the task metric.
- **CLAHE on each RGB channel shifts colours**; use lightness only. High clip limits make flat areas blotchy.
- **Noise is not Gaussian after the camera's processing.** It is correlated and already smoothed, so models trained on synthetic Gaussian noise do little on real JPEGs.
- **Frame-by-frame enhancement flickers.** Smooth parameters over time, and reset them at scene cuts.
- **Automatic white balance on tinted scenes** removes the information you may need, for example smoke or skin colour.

## Verify

- Run the downstream model on original, enhanced and retrained variants of the same labelled set, split by light level. Keep enhancement only where it wins there.
- Subtract output from input and look at the difference: edges of objects in the residual mean detail was removed.
- Include already good images; the chain must leave them nearly unchanged.
- Measure latency, since a denoiser may cost more than the detector.

## References

- [OpenCV: image denoising](https://docs.opencv.org/4.x/d5/d69/tutorial_py_non_local_means.html)
- [OpenCV: histogram equalisation and CLAHE](https://docs.opencv.org/4.x/d5/daf/tutorial_py_histogram_equalization.html)
- [The perception-distortion tradeoff](https://arxiv.org/abs/1711.06077)
