---
name: optimize-enormous-asset-libraries
description: Reduce size and processing cost across thousands of models with an inventory, deduplication, tiered settings and a resumable cached pipeline that never touches originals. Use when a library is terabytes, nobody knows which assets matter, a batch job died halfway, or one global setting ruined some models. Not for single files; see simplify-meshes-with-quality-control.
license: MIT
metadata:
  subcategory: optimization
  technologies: gltf, python, gltf-transform
  stage: optimize
  level: staff
  environment: build farm
  tools: python, gltf-transform, object storage
  outputs: asset inventory, processing tiers, derived library, exception list
  related: enforce-3d-asset-standards, automate-headless-blender-pipelines, compress-gltf-textures-with-ktx2, build-content-addressable-storage, track-3d-asset-licenses
  version: '1.0'
  provenance: original
---

# Optimise enormous asset libraries

Treat it as a data pipeline with visual checks. Measure everything, change the few categories that hold most of the weight, and keep the ability to rerun.

## Workflow

1. **Inventory without modifying.** For each file store a content hash, format, bytes, triangles, draw calls, texture sizes, bounds, skin and animation flags, licence, last use and use count. `scripts/inspect_gltf.py --json` from `validate-and-repair-gltf-files` yields most of it for glTF.
2. **Rank by cost x usage**, not by file size. Cost for a shipped asset is memory and downloads; for an archive it is storage. Typically a small share of files dominates, and texture bytes exceed geometry.
3. **Remove duplicates at three depths**:

   | Level | Key | Catches |
   |---|---|---|
   | File | Hash of bytes | Copies |
   | Payload | Hash of decoded pixels, and of sorted vertex data | Re-exports whose timestamps or names differ |
   | Perceptual | Image hash of thumbnails from fixed cameras | Rescaled or recompressed variants; needs human review |

4. **Assign tiers by role**: hero, standard, background, collision only. Each tier has texture caps, error limits and codecs. A single setting for everything is how logos and faces get destroyed.
5. **Pilot 100 assets** chosen by stratified sampling, including the largest, smallest, transparent, skinned, multi-material and oddly scaled ones. Fix the tiers before the full run.
6. **Make each job a pure function.** Output key is the hash of source content, tool versions and settings. An existing key means skip. This makes the run resumable, and changing one tier reprocesses only that tier.
7. **Write to a temporary name, validate, then rename.** A worker killed mid-write must never leave a file that looks finished.
8. **Isolate workers** with memory and time limits, one asset per process. Quarantine an asset after two failures and carry on.
9. **Publish by manifest.** Consumers read a versioned map from asset ID to derived key, so rollback is one pointer change.

## Pitfalls

- **`gltf-transform optimize` changes structure by default**: it joins named meshes, merges solid colours into palettes, instances repeats, drops unused UVs and caps textures at 2048. Code that looks up a node by name breaks. Turn off `--join-named` or `--join` for anything scripted.
- **Bounding box per file is not world size** if units differ between vendors. Normalise units in the inventory first.
- **Optimising already lossy output** degrades it each time. Mark derived files so they can never be used as input.
- **A changed encoder version** alters every output. Pin versions and roll them out as a new tier.
- **Deleting originals to save money** ends the project's options. Move them to cold storage with checksums.
- **Deduplicating across licences** can put restricted content into a public package.

## Verify

- Reconcile counts: inputs equal outputs plus skipped plus quarantined.
- Render source and derived contact sheets with identical cameras. Review every asset with the largest image difference, plus a random sample from each tier, by looking at them.
- Rerun the whole job. It completes with zero assets processed.
- Compare the promised totals with measured memory, download size and load time in the product.

## References

- [glTF Transform](https://gltf-transform.dev/cli)
- [gltfpack](https://github.com/zeux/meshoptimizer/blob/master/gltf/README.md)
- [Git LFS](https://git-lfs.com/)
