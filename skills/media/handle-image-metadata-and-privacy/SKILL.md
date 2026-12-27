---
name: handle-image-metadata-and-privacy
description: Remove location, device and personal data from images and video before sharing while keeping orientation, colour and rights information. Use when users upload photos that will be public, when photos appear sideways or change colour after stripping EXIF, when auditing files already published, or when asked whether images leak GPS coordinates.
license: MIT
metadata:
  subcategory: images
  technologies: exif, xmp, iptc, exiftool
  stage: implement
  level: mid
  environment: any
  tools: exiftool, ffmpeg
  outputs: metadata policy, sanitised copies, audit report
  related: conduct-privacy-impact-assessment, build-image-transformation-service, manage-color-profiles-in-images, secure-file-uploads
  version: '1.0'
  provenance: original
---

# Handle image metadata and privacy

Decide field by field what survives, then prove on the published bytes that nothing else did.

## Decisions

| Data | Public copy | Why |
|---|---|---|
| GPS, capture time, serial numbers, owner name, maker notes | Remove | Identify a home, a routine or a person |
| Embedded thumbnail and preview | Remove | May show the picture before it was cropped or blurred |
| Orientation | Apply to pixels, then drop | Viewers disagree on whether to honour it |
| ICC profile | Keep, or convert to sRGB | Its loss shifts colour |
| Copyright, creator, licence | Keep if the owner wants it | Rights notices; in some jurisdictions knowingly removing them has legal consequences, so ask counsel |
| Content Credentials (C2PA) | Decide explicitly | Any edit invalidates or drops them |

## Workflow

1. **See everything**, including duplicates and embedded documents: `exiftool -a -G1 -s -ee "$FILE"`.
2. **Remove all, then copy back an allowlist.** A blocklist misses the next vendor's tag:

   ```bash
   exiftool -all= -tagsfromfile @ -Orientation -ICC_Profile -Copyright -o clean/ "$FILE"
   ```

   ExifTool cannot rotate pixels, so this route keeps the orientation tag. `-o` writes a new file and leaves the source alone. ExifTool prints "ICC_Profile deleted" as a warning even though the next argument restores it; confirm from the output file.
3. **In a pipeline that re-encodes anyway**, bake in the rotation while decoding and write no metadata. In ImageMagick `-auto-orient` alone keeps GPS; it only resets the orientation tag.
4. **Video carries location too.** Phone clips store it in the container:

   ```bash
   ffmpeg -i in.mp4 -map 0:v -map '0:a?' -c copy -map_metadata -1 out.mp4
   ```

   Mapping only video and audio also drops timed metadata tracks, which some action cameras and drones use for a continuous GPS trace.
5. **Restrict the originals.** If you keep them, use a private bucket with separate access and a retention period. Users asking for deletion expect the original, derivatives, CDN copies and backups to be covered.
6. **Sweep what is already public** with `exiftool -r -if '$GPSLatitude' -p '$Directory/$FileName' DIR`, then replace files and purge the CDN.

## Pitfalls

- **ExifTool leaves `photo.jpg_original` beside the edited file.** It still holds the coordinates, and a folder sync publishes it. Use `-o`, or `-overwrite_original` on a disposable copy.
- **Motion and live photos** append a whole video after the JPEG data, with its own metadata and audio.
- **ExifTool edits to PDF are reversible**: the old metadata stays in the file until it is rewritten by another tool.
- **Pixels leak as well.** Badges, reflections, house numbers and screens survive stripping. A blur can sometimes be undone; cover with solid colour.
- **Filenames** such as `IMG_20260412_0815.jpg` reveal date and sequence. Generate names.
- **The platform strips it anyway** is not a policy. Direct messages, email attachments and original-quality downloads often keep everything.

## Verify

- On files fetched from the public URL, not from the build directory, `exiftool -a -G1 -s` lists only allowlisted groups.
- A fixture with GPS, a thumbnail, XMP and maker notes passes through every upload path, including avatars and chat attachments, and a test asserts their absence.
- Orientation 6 and 8 fixtures display upright in two browsers and one native viewer.
- A P3 fixture keeps its colour, checked by sampled pixel.

## References

- [ExifTool FAQ and documentation](https://exiftool.org/faq.html)
- [ExifTool application options](https://exiftool.org/exiftool_pod.html)
- [CIPA: Exif standard documents](https://www.cipa.jp/e/std/std-sec.html)
