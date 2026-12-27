---
name: track-3d-asset-licenses
description: Record the source, author, licence and changes of every model, texture, HDRI and animation, and block releases that break the terms. Use when a project mixes marketplace, Creative Commons and scanned assets, credits must be generated, an exporter stripped the copyright field, or somebody asks whether a model may be shipped. Not for software packages; see audit-software-license-compliance.
license: MIT
metadata:
  subcategory: production
  technologies: gltf, creative-commons, spdx
  stage: maintain
  level: mid
  environment: any
  tools: python, gltf-transform
  outputs: provenance records, credits file, release gate
  related: audit-software-license-compliance, enforce-3d-asset-standards, optimize-enormous-asset-libraries, handle-image-metadata-and-privacy, reconstruct-assets-with-photogrammetry
  version: '1.0'
  provenance: original
---

# Track 3D asset licences

Capture the evidence on the day of download. Listings are edited, removed and relicensed, and nobody can reconstruct what applied two years ago. This is engineering guidance, not legal advice; unclear cases go to counsel.

## Workflow

1. **Create a record per asset, beside the file:**

   ```yaml
   id: chair_oak_02
   source_url: https://example.com/models/123
   author: Jane Example
   licence: CC-BY-4.0
   retrieved: 2026-03-14
   evidence: evidence/chair_oak_02.pdf
   receipt: null
   original_sha256: HASH_OF_DOWNLOADED_FILE
   modifications: [retopologised, textures resized to 1024]
   derived_from: []
   contains: [wood_oak_4k, hdri_none]
   ```

2. **Save proof**: the page and licence text as PDF, and the receipt for paid items. A link is not proof.
3. **Use SPDX identifiers** such as `CC0-1.0` and `CC-BY-4.0`. For store licences, record name, version and date, because the terms change over time.
4. **Follow parts, not just files.** A model can carry a texture, font, logo or animation under other terms. The strictest one governs the package.
5. **Carry the record through processing** and write it into the deliverable.
6. **Generate credits from the records** during the build. For Creative Commons, give title, author, source and licence, and say what was changed.
7. **Gate the release**: any asset in the build without a record, or with a licence not on the approved list for this kind of product, stops it.

## Decisions

| Licence | Typical result for a commercial product |
|---|---|
| CC0 | Use freely; still record it. Trademark and privacy rights are not waived |
| CC BY | Allowed with attribution and a note of changes |
| CC BY-SA | Adaptations must carry the same licence; ask counsel before mixing |
| CC BY-NC | Not for commercial use |
| CC BY-ND | You may not share modified versions, and retopology is a modification |
| Editorial only | News and commentary; not advertising or products |
| Marketplace standard | Usually allowed inside a product, not as an extractable standalone file |

## Pitfalls

- **Tools strip metadata.** In testing, gltfpack and a Blender import and re-export both dropped `asset.copyright`; glTF Transform kept it. Restore it as the last step, or pass `export_copyright` in Blender.
- **"Free download" is not a licence.** With no stated terms, the default is all rights reserved.
- **Uploaders may not own what they post.** Models ripped from games or copied from products are common; a known brand from an unknown account is a warning sign.
- **Web viewers deliver the model file itself.** Terms that forbid redistribution of standalone files may rule out glTF on a public page. Check that clause specifically.
- **Some licences restrict engine, seat count, or use in machine-learning datasets.** Record those limits as fields.
- **Generated models** need the tool, plan, date and input sources recorded, since terms and copyright status vary by provider and country.

## Verify

- Pick ten shipped assets at random and trace each to its evidence in under a minute.
- Compare the build's file list with the records: no unknown entries.
- Run `scripts/inspect_gltf.py` from `validate-and-repair-gltf-files` on final files and check the `copyright` line.
- Read the generated credits as an author would: names are spelled correctly and links work.

## References

- [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/)
- [Recommended attribution practices](https://wiki.creativecommons.org/wiki/Recommended_practices_for_attribution)
- [SPDX licence list](https://spdx.org/licenses/)
- [KHR_xmp_json_ld metadata for glTF](https://github.com/KhronosGroup/glTF/blob/main/extensions/2.0/Khronos/KHR_xmp_json_ld/README.md)
