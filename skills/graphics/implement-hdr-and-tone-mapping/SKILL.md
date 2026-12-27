---
name: implement-hdr-and-tone-mapping
description: Build scene-referred exposure, tone mapping and HDR display output for scRGB, HDR10 and Apple EDR. Use when highlights clip to white, bright colours shift hue, auto-exposure pumps, HDR output looks washed out or dim, or the UI is blinding on an HDR monitor. For texture and working-space conversions see manage-color-in-rendering.
license: MIT
metadata:
  subcategory: image-quality
  technologies: hlsl, glsl, dxgi, vulkan, metal
  stage: implement
  level: senior
  environment: any
  tools: renderdoc, hdr display
  outputs: exposure pass, tone curve, hdr swapchain path, calibration screen
  related: manage-color-in-rendering, implement-post-processing-stack, build-direct3d-12-renderer, build-color-grading-pipelines
  version: '1.0'
  provenance: original
---

# Implement HDR and tone mapping

End state: lighting stays unclamped until one display transform, that transform knows the display's peak and white level, and SDR and HDR versions show the same scene intent.

## Workflow

1. **Keep scene colour in floating point** until the display transform, and find anything that clamps early, such as `saturate` in a material or an 8-bit intermediate.
2. **Meter exposure from a log-luminance histogram** rather than a plain average. Ignore the darkest half or so and the brightest few percent. Adapt exponentially in stops, faster to bright than to dark, using real frame time.
3. **Pick the operator by intent:**

   | Operator | Choose when |
   |---|---|
   | Khronos PBR Neutral | Product colours must match their base colour in sRGB |
   | AgX-style | Saturated bright lights must fade to white without hue skew |
   | ACES-style | A contrasty film look, or an ACES pipeline is mandated |
   | Parametric curve with adjustable peak | One curve must serve SDR and HDR displays |

4. **Create the HDR swapchain** on Windows with a flip-model swap effect and one of:
   - `R16G16B16A16_FLOAT` with `DXGI_COLOR_SPACE_RGB_FULL_G10_NONE_P709` (scRGB): value 1.0 is **80 nits**, linear, negatives allowed.
   - `R10G10B10A2_UNORM` with `DXGI_COLOR_SPACE_RGB_FULL_G2084_NONE_P2020` (HDR10): convert to Rec. 2020, then apply PQ on absolute nits divided by 10,000.
5. **Set the colour space explicitly** after `CheckColorSpaceSupport`. A 10-bit buffer without `SetColorSpace1` is interpreted as SDR gamma, which gives the washed-out picture.
6. **Read the display's peak** from `IDXGIOutput6::GetDesc1` and pass it to the curve. Provide a calibration screen, because reported values are often wrong.
7. **Composite UI separately** in SDR, then scale to the user's SDR white level, usually 200 nits or so, not to display peak. Under scRGB the factor is `sdrWhiteNits / 80`.
8. **On Apple platforms**, set `wantsExtendedDynamicRangeContent` on the layer, where 1.0 is SDR white. The available headroom changes with screen brightness, so read it every frame.

## Pitfalls

- Applying the SDR curve and then multiplying by peak brightness yields a bright SDR image, not HDR.
- Per-channel curves shift hue on saturated colours: blue lights turn purple, and orange fire turns yellow.
- Screenshots and most capture tools convert to SDR, so they cannot show an HDR fault.
- The desktop's HDR state can change while running. Handle display-change events and rebuild the swapchain.
- Grading lookup tables made for SDR input clip everything above 1.0. Author them in a log encoding.

## Verify

- Draw a luminance ramp with labelled nits beside a false-colour overlay. Patches must merge at the display's peak, not earlier.
- Read back the final buffer in RenderDoc: SDR white text in scRGB should be about 2.5 for a 200-nit setting.
- Compare the SDR and HDR versions side by side on two monitors. Mid-tones should match and only highlights should differ.
- Walk from a dark interior to daylight while recording exposure. It should settle without overshoot.

## References

- [Using DirectX with Advanced Color on HDR and SDR displays](https://learn.microsoft.com/en-us/windows/win32/direct3darticles/high-dynamic-range)
- [Khronos PBR Neutral tone mapper](https://github.com/KhronosGroup/ToneMapping/blob/main/PBR_Neutral/README.md)
- [Displaying HDR content in a Metal layer](https://developer.apple.com/documentation/metal/displaying-hdr-content-in-a-metal-layer)
