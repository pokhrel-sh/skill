---
name: use-hardware-video-encoding
description: Move encoding and decoding onto NVENC, Quick Sync, VAAPI, AMF or VideoToolbox without losing quality control or falling back to software unnoticed. Use when ffmpeg encodes are too slow or saturate the CPU, when errors say "Impossible to convert between the formats", "No capable devices found" or "OpenEncodeSessionEx failed", or when a GPU encode looks worse than x264 at the same bitrate.
license: MIT
metadata:
  subcategory: video
  technologies: ffmpeg, nvenc, qsv, vaapi, videotoolbox
  stage: optimize
  level: senior
  environment: gpu, linux, macos, windows
  tools: ffmpeg, nvidia-smi, vainfo
  outputs: hardware encode command, throughput and quality comparison
  related: transcode-video-with-ffmpeg, measure-video-quality-objectively, build-low-latency-live-streaming, encode-adaptive-bitrate-ladders
  version: '1.0'
  provenance: original
---

# Use hardware video encoding

The goal is a measured trade: more streams per machine at a bitrate penalty you have quantified, with frames that stay in GPU memory from decode to encode.

## Baseline

Measure the software encode first on the same clip: `-benchmark` wall time, CPU percentage, output bitrate and VMAF. Without these four numbers you cannot say what the hardware cost you.

## Decisions

- **Live, screen capture, many concurrent streams**: hardware. Latency and density matter more than bits.
- **VOD watched many times**: software at a slow preset, unless the hardware codec is a generation newer (hardware AV1 against software H.264 can win).
- **Archive or mezzanine**: software or lossless.

Quality controls do not share a name or a scale:

| Encoder | Constant quality | Note |
|---|---|---|
| `h264_nvenc`, `hevc_nvenc`, `av1_nvenc` | `-rc vbr -cq N -b:v 0` | Without `-b:v 0` the default bitrate can cap it |
| `*_qsv` | `-global_quality N` | |
| `*_vaapi` | `-qp N` | Frames need `format=nv12,hwupload` first |
| `*_videotoolbox` | `-q:v 1..100`, higher is better | Apple silicon only; Intel Macs need `-b:v` |

Copying `-crf 20` onto any of these does nothing useful.

## Workflow

1. **List what the build and the device support**: `ffmpeg -hwaccels`, `ffmpeg -encoders`, `ffmpeg -h encoder=hevc_nvenc`, and `vainfo` on Linux. A build may list an encoder that the GPU lacks.
2. **Keep frames on the device**, or copies over PCIe eat the gain:

   ```bash
   ffmpeg -hwaccel cuda -hwaccel_output_format cuda -i "$IN" \
     -vf scale_cuda=-2:720 -c:v h264_nvenc -preset p6 -tune hq \
     -rc vbr -cq 23 -b:v 0 -maxrate 6M -bufsize 12M -c:a copy "$OUT"
   ```

   The macOS equivalent is `-hwaccel videotoolbox -hwaccel_output_format videotoolbox_vld` with `scale_vt`.
3. **Bridge deliberately** when a filter exists only on the CPU: `hwdownload,format=nv12,FILTER,hwupload_cuda`.
4. **Match quality, then compare speed.** Raise the bitrate until VMAF equals the software baseline and note the percentage.
5. **Find the density limit** by adding concurrent jobs until any one drops below real time. Decoder, encoder and copy engines saturate separately; `nvidia-smi dmon -s u` shows `enc` and `dec` columns.

## Pitfalls

- **"Impossible to convert between the formats supported by the filter"** means a CPU filter such as `scale` received GPU frames. Swap in the device's own scaler.
- **Silent software decode.** `-hwaccel auto` and unsupported profiles (H.264 4:4:4, for example) drop to the CPU and still exit 0. Run once with `-v verbose` and look for the hardware `pix_fmt`.
- **"OpenEncodeSessionEx failed: out of memory"** on a GeForce card usually means the driver's cap on concurrent sessions, not memory. Workstation and data-centre cards differ; check NVIDIA's matrix.
- **Containers** need the driver's video capability as well as compute: `NVIDIA_DRIVER_CAPABILITIES=compute,video,utility`.
- **Driver upgrades change output.** Pin the driver and rerun the quality comparison after each change.

## Verify

- Before and after table: wall time, CPU percentage, streams per host, bitrate at equal VMAF, and 1st-percentile VMAF.
- The verbose log shows a hardware pixel format on both sides of every filter.
- Inspect fast motion, dark gradients and text, where fixed-function encoders lose most.
- Unplug or mask the GPU in staging. The job fails loudly or uses a fallback that you chose.

## References

- [NVIDIA: using FFmpeg with NVIDIA GPU acceleration](https://docs.nvidia.com/video-technologies/video-codec-sdk/13.0/ffmpeg-with-nvidia-gpu/index.html)
- [NVIDIA video encode and decode support matrix](https://developer.nvidia.com/video-encode-decode-support-matrix)
- [FFmpeg wiki: hardware acceleration](https://trac.ffmpeg.org/wiki/HWAccelIntro)
