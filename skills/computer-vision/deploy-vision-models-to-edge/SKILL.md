---
name: deploy-vision-models-to-edge
description: Convert and run vision models on Jetson, phones, NPUs and small CPUs with accuracy checks, thermal tests and safe updates. Use when INT8 accuracy collapses, an NPU falls back to CPU, setInt8Calibrator or --fp16 workflows break on TensorRT 11, fps drops after ten minutes, or exported boxes are wrong.
license: MIT
metadata:
  subcategory: deployment
  technologies: tensorrt, onnx, litert, coreml, openvino
  stage: release
  level: senior
  environment: jetson, mobile, embedded
  tools: trtexec, onnxruntime, tegrastats
  outputs: converted model, parity report, sustained performance numbers, update procedure
  related: quantize-neural-networks, export-models-to-onnx, build-realtime-vision-pipelines, preprocess-images-without-artifacts, distill-models
  version: '1.0'
  provenance: original
---

# Deploy vision models to edge devices

End state: the model on the device matches the reference within an agreed loss, keeps its frame rate at operating temperature, and can be rolled back from a distance.

## Decisions

| Target | Runtime |
|---|---|
| NVIDIA Jetson | TensorRT, from ONNX |
| Android | LiteRT with GPU or vendor NPU delegate |
| iPhone, Mac | Core ML |
| Intel CPU, GPU, NPU | OpenVINO |
| Mixed fleet, easiest support | ONNX Runtime with an execution provider per device |

Pick the model on the target, not from a table of desktop latencies. Depthwise convolutions, attention and resize layers rank very differently on NPUs.

## Workflow

1. **Freeze the reference**: float model, preprocessing, 200 images with stored raw outputs and final detections.
2. **Export with a fixed input size**, and decide where decoding and suppression run. Keeping them outside the graph avoids unsupported operators, and must then be implemented identically everywhere.
3. **Convert in steps**: framework to ONNX, ONNX to float on the device, then lower precision. Compare after each step, so that the faulty one is known.
4. **Quantise explicitly.** Calibrate with 200 to 1,000 images from the real camera, including night and glare. Leave the detection head's last layers in float if the loss is there.
5. **Check operator placement**: execution provider logs, `trtexec --dumpProfile`, or the delegate's report. One unsupported layer in the middle can cost more in copies than the NPU saves.
6. **Ship as signed, versioned bundles**: model, preprocessing settings, thresholds and labels together. Start on a few devices.

## Pitfalls

- **TensorRT 11 removed implicit quantisation and weak typing.** `setInt8Calibrator`, dynamic ranges and the precision builder flags are gone. Precision must be in the ONNX file itself: Q/DQ nodes for INT8 and float16 types for FP16. Instructions written for version 8 to 10 do not apply, so check the version in your JetPack.
- **TensorRT engines are tied to the version and the GPU** they were built on. Build on the device, or per device type, and cache.
- **Box coordinates and scores in one output tensor share a scale.** With coordinates up to 640 and scores up to 1, INT8 rounds all scores to zero. Split the outputs. This is the classic "no detections after quantisation".
- **Calibration data with other preprocessing** gives wrong ranges, and no error.
- **Desktop INT8 speed-ups do not carry over.** Some GPUs run FP16 almost as fast, with no loss.
- **Short tests are cool tests.** Passive devices throttle after minutes. On Jetson, set the power mode with `nvpmodel`, and record with `tegrastats`.
- **The first inferences are slow** because of compilation and memory setup. Warm up, and leave them out of statistics but not out of start-up time.
- **Licences reach the device.** AGPL code or non-commercial weights in firmware concern each unit shipped.

## Verify

- Report mAP and recall per class for float, FP16 and INT8 on the device itself, including small objects, which suffer first.
- Match boxes between reference and device on the 200 images; list the worst ten by eye.
- Run for an hour in the housing at the highest ambient temperature. Record fps, power, temperature and clock.
- Interrupt an update at a random point. The device must start with the old bundle or the new one, never with a mixture.

## References

- [TensorRT 11.0 release notes](https://docs.nvidia.com/deeplearning/tensorrt/latest/getting-started/release-notes-11/11.0.0.html)
- [ONNX Runtime: quantization](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html)
- [LiteRT](https://ai.google.dev/edge/litert)
