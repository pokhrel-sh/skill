---
name: compress-gltf-textures-with-ktx2
description: Convert glTF textures to KTX2 with Basis Universal, picking ETC1S or UASTC per texture role and checking file size, GPU memory and artefacts. Use when mobile browsers crash on texture memory, KTX2 files came out larger than the JPEGs, normal maps look blocky, or gltfpack says it was built without BasisU support. Not for flat web images; see optimize-web-images-and-fonts.
license: MIT
metadata:
  subcategory: optimization
  technologies: gltf, ktx2, basis-universal, gltf-transform
  stage: optimize
  level: mid
  environment: any
  tools: gltf-transform, ktx, gltfpack
  outputs: ktx2 glb, size and memory table, artefact comparison
  related: author-pbr-materials, optimize-enormous-asset-libraries, validate-and-repair-gltf-files, manage-gpu-memory-and-streaming, optimize-webgl-applications
  version: '1.0'
  provenance: original
---

# Compress glTF textures with KTX2

KTX2 reduces GPU memory, by a factor of 4 or more against decoded PNG, JPEG or WebP. Download size may go up. Decide which of the two you are fixing first.

## Workflow

1. **Baseline** with `gltf-transform inspect input.glb`, which lists resolution, slot, file size and GPU size for every texture. A 2048 x 2048 JPEG of any quality takes about 21 MiB once decoded with mips.
2. **Resize before encoding.** Halving resolution saves 75%, more than any codec setting. Dimensions must be multiples of 4; use powers of two for safety.
3. **Install KTX-Software**, which provides the `ktx` command that glTF Transform calls. The npm build of gltfpack has no Basis support; use the native release from the meshoptimizer repository.
4. **Encode data textures as UASTC, then colour as ETC1S.** The second command skips images that are already KTX2.

   ```bash
   gltf-transform uastc input.glb step1.glb \
     --slots "{normalTexture,occlusionTexture,metallicRoughnessTexture}" \
     --level 2 --rdo --rdo-lambda 0.5 --zstd 18
   gltf-transform etc1s step1.glb output.glb --quality 200
   ```

5. **Check loader support.** The file now requires `KHR_texture_basisu`. In three.js this means configuring `KTX2Loader` with the transcoder path and calling `detectSupport` before loading.
6. **Compare images** at 1:1 for every texture that covers a large part of the screen.

## Decisions

| Texture | Start with | Switch when |
|---|---|---|
| Base colour, emissive | ETC1S, quality 128-200 | Gradients band or skin blotches: use UASTC |
| Normal | UASTC | Never ETC1S for close views |
| Packed occlusion, roughness, metallic | UASTC, at half resolution | ETC1S if the asset is always small on screen |
| UI, text, line art | UASTC or leave as PNG | - |

If download size matters and memory does not, WebP is smaller. It saves nothing on the GPU.

## Pitfalls

- **UASTC files are large.** On DamagedHelmet, 3.8 MB of JPEG-based GLB became 2.3 MB with all ETC1S, and 9.4 MB with the mixed recipe at level 4. GPU memory fell to a quarter in both cases.
- **`--rdo-lambda` does nothing without `--rdo`.** Zstandard then has little to compress.
- **`--level 4` is dramatically slower** than the default 2 for about 0.8 dB by the tool's own table.
- **`npx gltf-transform ... --slots "{a,b}"` can fail with "Too many arguments"**, because npx passes the command through a shell that expands the braces. Install the CLI and call it directly.
- **Encoding from JPEG** compresses its artefacts again. Go back to the PNG source.
- **Blender 5.3's own KTX2 export wrote images without mip levels** in testing, and kept the original images as a fallback. Encode after export instead.
- **The Khronos validator may not know this extension** and warn about `image/ktx2`. Use `ktx validate --gltf-basisu FILE.ktx2` on extracted images.

## Verify

- Run `scripts/inspect_gltf.py` from `validate-and-repair-gltf-files`: every texture is `ktx2`, has mip levels, and the memory estimate dropped as planned.
- Render the original and the compressed file with the same camera and light from several angles, including one at grazing incidence on a glossy area.
- Load on the weakest target phone and record memory, transcode time and first render.

## References

- [KHR_texture_basisu](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_texture_basisu/README.md)
- [Khronos KTX artist guide](https://github.com/KhronosGroup/3D-Formats-Guidelines/blob/main/KTXArtistGuide.md)
- [KTX-Software](https://github.com/KhronosGroup/KTX-Software)
- [glTF Transform CLI](https://gltf-transform.dev/cli)
