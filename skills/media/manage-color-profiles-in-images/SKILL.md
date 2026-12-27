---
name: manage-color-profiles-in-images
description: Convert, embed and strip ICC profiles so photos keep their appearance across browsers, apps and print. Use when images look dull, washed out or oversaturated after upload or export, when Display P3 photos from phones change colour, when CMYK JPEGs show inverted or neon colours, or when deciding what profile to deliver. Not for GPU rendering pipelines; see manage-color-in-rendering.
license: MIT
metadata:
  subcategory: images
  technologies: icc, imagemagick, display-p3, srgb, cmyk
  stage: debug
  level: mid
  environment: any
  tools: imagemagick, exiftool
  outputs: colour-correct derivatives, conversion command, profile policy
  related: automate-imagemagick-safely, compress-images-without-visible-loss, handle-image-metadata-and-privacy, manage-color-in-rendering, convert-video-color-spaces
  version: '1.0'
  provenance: original
---

# Manage color profiles in images

Pixel numbers mean nothing without a profile. Nearly every "faded" or "neon" report is a profile that was dropped, assumed or applied twice.

## Discover

```bash
exiftool -G1 -s -ColorSpace -ICC_Profile:ProfileDescription -ColorSpaceData -ColorComponents "$IMG"
```

- `Display P3` present in the original and missing in the output: the pipeline stripped it without converting. This is the usual phone-photo complaint.
- No profile and no colour tag: browsers treat it as sRGB.
- `CMYK` or four components: a print file that needs a real conversion.

## Convert or assign

These are opposite operations, and ImageMagick uses one option for both:

- **Convert** changes the numbers and keeps the appearance.
- **Assign** keeps the numbers and changes the appearance. It is right only when you know the true source and the tag is missing or wrong.

`-profile X` **converts if the image already has a profile, and merely assigns if it does not.** An untagged red of `rgb(200,40,40)` given a P3 profile stayed 200,40,40 and became a more saturated colour. Naming the source first converted it to 184,56,49, which is the same red.

## Workflow

1. Keep the original with its embedded profile. Conversion to a smaller gamut cannot be undone.
2. **Deliver sRGB unless wide colour is a feature**, embedding the small profile or at least tagging it:

   ```bash
   # image already tagged (P3, Adobe RGB, CMYK)
   magick in.jpg -auto-orient -profile sRGB.icc -strip -profile sRGB.icc out.jpg
   # untagged, known to be sRGB
   magick in.png -profile sRGB.icc out.png
   ```

   In the first command `-strip` clears the private metadata after the pixels are converted, and the last option re-attaches the tag.
3. **For wide gamut delivery**, keep P3 pixels and the P3 profile together, and use 10-bit AVIF if gradients matter. Eight bits spread over a larger gamut band sooner.
4. **CMYK to screen**: convert with the embedded profile, or ask the printer which one applies. Do not let a library use its naive formula. Set `-intent relative -black-point-compensation` for photographs.
5. **Resize in the working space, then convert once.** Repeated conversion at 8 bits accumulates rounding errors.

## Pitfalls

- **Stripping before converting.** The untagged P3 file above decodes as 184,56,49 read as sRGB, visibly duller. The damage is reversible only while you still know it was P3.
- **EXIF `ColorSpace`** says only sRGB or "Uncalibrated". It is not a substitute for the ICC tag, and P3 phone files read as Uncalibrated.
- **CMYK JPEGs written by Adobe software store inverted values**, flagged by an APP14 marker. A tool that ignores it shows a negative.
- **PNG has several colour chunks.** `cICP` outranks `iCCP`, which outranks `sRGB` and `gAMA`. A stale chunk left by an editor can override the one you added.
- **CSS colours beside images.** A P3 photo next to a hex brand colour will not match unless both are defined in the same space.
- **Screenshots carry the monitor's own profile** on some systems. Convert them, or every reviewer sees a different tint.

## Verify

- Sample one saturated pixel through a profile-aware conversion of source and output into sRGB. They agree within 1 or 2 levels for in-gamut colours.
- View original and result side by side in a colour-managed browser on a wide-gamut screen; an sRGB-only monitor hides the fault.
- Check that the published file still names a profile, or is documented as untagged sRGB.
- Add one P3, one Adobe RGB, one CMYK and one untagged fixture to the pipeline's tests, with expected pixel values.

## References

- [ImageMagick: -profile option](https://imagemagick.org/script/command-line-options.php)
- [PNG specification, third edition: colour space chunks](https://www.w3.org/TR/png-3/)
- [CSS Color 4: untagged images](https://www.w3.org/TR/css-color-4/#untagged)
