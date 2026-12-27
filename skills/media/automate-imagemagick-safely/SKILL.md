---
name: automate-imagemagick-safely
description: Run ImageMagick in scripts and servers with a restrictive policy, correct option order and no accidental overwrites. Use when batch-converting images from a shell script, when errors say "not authorized by the security policy" or "cache resources exhausted", when crops keep an odd canvas offset, when mogrify destroyed originals, or when processing user uploads.
license: MIT
metadata:
  subcategory: images
  technologies: imagemagick
  stage: implement
  level: mid
  environment: any
  tools: imagemagick
  outputs: batch script, policy.xml, processed copies
  related: compress-images-without-visible-loss, manage-color-profiles-in-images, handle-image-metadata-and-privacy, write-robust-bash-scripts, secure-file-uploads
  version: '1.0'
  provenance: original
---

# Automate ImageMagick safely

Two risks need handling: destroying your own files, and letting an untrusted file choose what the program does.

## Workflow

1. **Use the version 7 command, `magick`.** `convert` is a deprecated alias, and on Windows it collides with a disk utility. Check with `magick -version`.
2. **Write to a separate directory.** `mogrify` edits in place with no undo. If you want its speed, always give it `-path`:

   ```bash
   mkdir -p out
   magick mogrify -path out -auto-orient -resize '1600x1600>' -format webp -quality 82 -- *.jpg
   ```

   `>` means "only shrink"; unquoted, the shell treats it as a redirection.
3. **Mind the order**: settings that affect reading come first, then the input, then operators left to right, then the output.

   ```bash
   magick -define jpeg:size=800x800 in.jpg -auto-orient -thumbnail 400x400 out.jpg
   ```

   The `jpeg:size` hint lets the decoder scale down while reading. On a 12-megapixel test image it cut peak memory from 161 MB to 30 MB.
4. **Name the format explicitly for untrusted input.** Without a prefix the content decides which decoder runs, whatever the extension. With `jpg:upload.dat` a PNG in disguise fails with "Not a JPEG file".
5. **Install a policy.** Packaged builds may ship one that is wide open: check with `magick identify -list policy`. Deny everything, then allow what you use, in this order, because later rules win:

   ```xml
   <policymap>
     <policy domain="delegate" rights="none" pattern="*"/>
     <policy domain="coder" rights="none" pattern="*"/>
     <policy domain="coder" rights="read|write" pattern="{JPEG,PNG,WEBP}"/>
     <policy domain="path" rights="none" pattern="@*"/>
     <policy domain="resource" name="width" value="16KP"/>
     <policy domain="resource" name="height" value="16KP"/>
     <policy domain="resource" name="memory" value="256MiB"/>
     <policy domain="resource" name="map" value="512MiB"/>
     <policy domain="resource" name="disk" value="1GiB"/>
     <policy domain="resource" name="time" value="30"/>
   </policymap>
   ```

   Point `MAGICK_CONFIGURE_PATH` at its directory to apply it per service without touching the system file.
6. **Run uploads in a sandbox** as an unprivileged user with no network, and with a timeout enforced from outside.

## Pitfalls

- **"cache resources exhausted"** means a limit was reached, not that the machine lacks memory. Find out which image needs it before raising the limit for all.
- **"attempt to perform an operation not authorized by the security policy `PDF'"** is often a distribution default. PDF, PS and EPS go through Ghostscript, which has a long record of sandbox escapes. Prefer a dedicated PDF renderer over loosening the rule.
- **`-crop` keeps the virtual canvas**, so a crop reports `4000x3000+50+50` and later tools place it wrongly. Follow it with `+repage`.
- **`-strip` also removes the colour profile.** Convert to sRGB before it.
- **Multi-frame inputs** produce `out-0.jpg`, `out-1.jpg` and so on. Select one with `in.gif[0]`.
- **Filenames with a colon** are parsed as `FORMAT:name`, and `%d` as a sequence. Pass a safe temporary name to the tool.

## Verify

- The input directory's checksums are identical before and after the run.
- Output count equals input count, and every failure is listed with its file.
- With the policy active, an SVG and a `label:` input are refused with a non-zero exit, and a normal JPEG succeeds.
- Look at a portrait phone photo, a CMYK JPEG and a transparent PNG among the results. Those are the three that go wrong quietly.

## References

- [ImageMagick security policy](https://imagemagick.org/script/security-policy.php)
- [ImageMagick command-line processing and option order](https://imagemagick.org/script/command-line-processing.php)
- [ImageMagick resource limits](https://imagemagick.org/script/resources.php)
