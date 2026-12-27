---
name: compress-images-without-visible-loss
description: Find the smallest file for each image at which no viewer notices a difference, by searching encoder quality against a perceptual metric. Use when images are too heavy, when one quality setting makes some pictures ugly and others bloated, when red text or line art looks smeared, or when choosing between JPEG, WebP, AVIF, JPEG XL and PNG. Not for responsive markup; see optimize-web-images-and-fonts.
license: MIT
metadata:
  subcategory: images
  technologies: jpeg, webp, avif, jpeg-xl, png
  stage: optimize
  level: mid
  environment: any
  tools: cwebp, imagemagick, ssimulacra2
  outputs: compressed derivatives, per-image quality settings, size report
  related: optimize-web-images-and-fonts, build-image-transformation-service, automate-imagemagick-safely, manage-color-profiles-in-images, measure-video-quality-objectively
  version: '1.0'
  provenance: original
---

# Compress images without visible loss

Fix the perceived quality and let the encoder setting vary per image. A fixed quality number does the reverse.

## Workflow

1. **Keep the originals read-only.** All derivatives come from them, never from an earlier derivative.
2. **Resize first.** Serving 4000 px to a 400 px slot wastes more than any codec saves. Judge quality at the final pixel size.
3. **Sort by content**, because the right format depends on it:

   | Content | Start with |
   |---|---|
   | Photographs | AVIF or WebP with a JPEG fallback |
   | Screenshots, text, flat colour | Lossless WebP or optimised PNG |
   | UI art with few colours | Palette PNG (`pngquant`), then `oxipng` |
   | Logos and icons | SVG |
   | Existing JPEGs with no better source | Lossless recompression only (`jpegtran -copy icc -optimize -progressive`, or JPEG XL transcoding) |

4. **Search quality per image.** Binary-search the encoder's quality until the metric just clears the bar. SSIMULACRA 2 publishes calibrated anchors: 70 is high quality where an average viewer sees no artifacts without the original beside it, and 80 is where a side-by-side comparison at 1:1 stops revealing the difference. Use 80 for product and portfolio images, 70 for feeds.
5. **Cap the search** (for example WebP 60 to 92). If the top of the range still fails, choose lossless or another format for that image.
6. **Skip any output larger than its input.** It happens often with small PNGs.

## Pitfalls

- **Quality 80 means something different in each encoder.** Never carry the number from JPEG to WebP or AVIF, or between two JPEG encoders.
- **Chroma subsampling destroys thin coloured detail.** A one-pixel pure red line saved as JPEG at quality 90 with 4:2:0 decoded as `srgb(141,47,48)`; with 4:4:4 it was `srgb(252,0,0)`. Use `-sampling-factor 4:4:4` for text and graphics.
- **Lossy WebP is always 4:2:0.** `-sharp_yuv` reduces the bleeding but does not remove it. Lossless WebP and AVIF at 4:4:4 avoid it.
- **WebP stops at 16383 pixels per side**, and `cwebp` fails with `BAD_DIMENSION`. Long screenshots hit this.
- **ImageMagick's SSIM direction changed.** In current 7.1 releases `compare -metric SSIM` prints 0 for identical images and rises with distortion. Test it on a file against itself before scripting a threshold.
- **Stripping metadata can shift colours**, since the ICC profile goes too. Convert to sRGB before stripping.
- **Dark gradients** band long before global metrics complain. Check them by eye on a bright screen.

## Verify

- A report lists original bytes, new bytes, score and chosen quality per image, plus the total. Lossless paths score as identical.
- View the ten lowest-scoring images and ten random ones at 100% zoom, flipping between original and result in place.
- Decode every output once; a truncated upload otherwise ships as a half-grey picture.
- Compare the page's transferred bytes and Largest Contentful Paint before and after. AVIF that decodes slowly on cheap phones can lose the time it saved.

## References

- [SSIMULACRA 2 score scale](https://github.com/cloudinary/ssimulacra2)
- [cwebp manual](https://developers.google.com/speed/webp/docs/cwebp)
- [MDN: image file type and format guide](https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Formats/Image_types)
