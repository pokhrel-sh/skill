---
name: reduce-game-installation-size
description: Shrink a game's download, install and patch size by measuring the shipped build, re-encoding the heaviest assets, splitting optional content and keeping pack files patch-friendly. Use when a small patch downloads gigabytes on Steam, the build doubles for no clear reason, unused assets ship, or an app bundle exceeds Google Play limits. Not for runtime memory; see optimize-unity-addressable-asset-memory.
license: MIT
metadata:
  subcategory: production
  technologies: unity, unreal engine, godot, steam, android
  stage: optimize
  level: mid
  environment: any
  tools: build report, steampipe, play console
  outputs: size breakdown, asset encoding changes, delivery split, patch size test
  related: optimize-unity-addressable-asset-memory, compress-gltf-textures-with-ktx2, choose-audio-codecs, reduce-mobile-app-download-size, run-game-build-pipelines
  version: '1.0'
  provenance: original
---

# Reduce game installation size

End state: you know the ten largest contributors of the *shipped* build, download, installed and patch size each have a limit in CI, and side-by-side views show no loss anyone would notice.

## Workflow

1. **Separate four numbers**: download, installed, peak during update, and patch from the previous version. A fix for one can worsen another: strong whole-archive compression shrinks the download and ruins patches.
2. **Measure the build, not the project folder.** Unity re-encodes every texture on import, so replacing a PSD by a PNG changes nothing. Read the Editor log's build summary or the BuildReport; in Unreal inspect the cooked output with Size Map and the Asset Audit window.
3. **Look for accidents first**: development content, debug symbols, duplicated bundle dependencies, everything under a `Resources` folder (which Unity always includes), uncompressed audio, 4K textures on small props, cinematics in several resolutions.
4. **Re-encode by category:**

   | Content | Usual win |
   |---|---|
   | Textures | Halve the resolution where texel density exceeds the rest of the scene; block formats with rate-distortion optimisation (Oodle Texture RDO in Unreal) |
   | Audio | Compress all but the shortest sounds; mono for 3D sources |
   | Animation | Error-based key reduction with a tighter tolerance on hands and feet |
   | Video | One master at sensible bitrate; use in-engine cutscenes where possible |
   | Lightmaps | Lower density outside player reach |

5. **Split what not everyone needs**: voice languages as separate Steam depots, high-resolution textures as optional DLC, later chapters as asset packs.
6. **Test the patch** by building twice, once with a one-asset change, and compare the bytes each store would send.

## Patch-friendly packs

- SteamPipe compares files in chunks of about 1 MB. An archive whose contents shift by a few bytes resends everything behind the change.
- Keep asset order stable, group files by level or feature, and add new packs for new content instead of rewriting old ones.
- Do not write build timestamps or absolute offsets throughout the archive.
- For Unreal `.pak` files, Valve recommends a patch padding alignment of 1 MB (`-patchpaddingalign=1048576 -blocksize=1048576`).
- Encrypting or compressing a pack *as a whole* makes unchanged content look new.

## Store limits

Google Play currently allows 500 MB for the base module, 1.5 GB per asset pack, and 4 GB for modules plus install-time packs together, all measured as compressed download. Above 200 MB, users on mobile data see a warning. App Store builds are limited to 4 GB uncompressed. Verify these in the consoles before planning, because they have changed several times.

## Pitfalls

- **RDO gains nothing until a lossless compressor runs over the result.** The texture is the same size in memory and in an uncompressed pack.
- **Double compression.** Already compressed audio and video inside a compressed archive cost load time and save almost nothing.
- **Deleting "unused" assets by static search** misses those loaded by a string path. Run a full play-through with missing-asset errors made fatal.
- **Install-time Android packs need free space of at least twice their size**; large ones produce install failures that look like store problems.
- **Several texture formats in one mobile build.** Use texture format targeting so each device downloads one.

## Verify

- Compare old and new assets in the game, at the closest camera distance and on the largest screen, switching between them.
- Install from the store's beta branch on a clean machine, then update from the previous version, recording download, disk writes and duration.
- Play offline with only the base content. Missing optional packs give a clear message and no crash.
- Fail CI when download or patch size rises by more than an agreed percentage without a note.

## References

- [SteamPipe: content structure and Unreal notes](https://partner.steamgames.com/doc/sdk/uploading)
- [Google Play app size limits](https://support.google.com/googleplay/android-developer/answer/9859372)
- [Unity: reducing build file size](https://docs.unity.com/en-us/engine/6000.0/manual/building-and-publishing/reducing-filesize)
- [Unreal: Oodle Texture](https://dev.epicgames.com/documentation/en-us/unreal-engine/oodle-texture-in-unreal-engine)
