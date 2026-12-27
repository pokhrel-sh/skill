---
name: enforce-3d-asset-standards
description: Turn a studio's modelling guide into automated checks with clear limits, waivers and staged rollout for scale, naming, budgets, textures and licences. Use when assets arrive at random sizes, reviews repeat the same comments, budgets are ignored until release, or a new rule would fail half the library. Not for repairing individual files; see validate-and-repair-gltf-files.
license: MIT
metadata:
  subcategory: production
  technologies: gltf, python, ci
  stage: maintain
  level: senior
  environment: ci
  tools: python, gltf-transform
  outputs: versioned rule file, ci check, waiver register, failure messages
  related: validate-and-repair-gltf-files, automate-headless-blender-pipelines, track-3d-asset-licenses, inspect-3d-assets-from-multiple-angles, set-game-frame-and-memory-budgets
  version: '1.0'
  provenance: original
---

# Enforce 3D asset standards

A rule needs a number, a reason, a way to fix it and a way out. Everything else in the guide is advice, and should be labelled so.

## Workflow

1. **Measure the existing library before setting limits.** Plot triangles, texture sizes, bounds and draw calls by asset class. Put limits where the product needs them, then count how many files would fail.
2. **Define asset classes first.** One triangle limit for a teacup and a tower is meaningless.
3. **Write rules as data**, versioned beside the assets:

   ```json
   {
     "version": 3,
     "classes": {
       "prop_small": {"max_triangles": 5000, "max_draws": 2, "max_texture": 1024, "max_size_m": 1.0},
       "vehicle": {"max_triangles": 80000, "max_draws": 12, "max_texture": 2048, "max_size_m": 20.0}
     },
     "waivers": [
       {"asset": "statue_hero", "rule": "max_triangles", "limit": 140000, "expires": "2030-01-31", "owner": "env-team"}
     ]
   }
   ```

4. **Check the exported file**, since that is what ships:

   ```bash
   gltf-transform validate asset.glb
   python3 inspect_gltf.py asset.glb --max-triangles 5000 --max-draws 2 --max-texture 1024 --max-size 1.0
   ```

   `inspect_gltf.py` is in `validate-and-repair-gltf-files` and returns 1 when a limit is exceeded.
5. **Sort rules by severity.** Block: unreadable file, wrong units, missing licence, missing textures. Warn: over budget by under 20%, no tangents. Inform: naming.
6. **Roll out in three stages**: report only, then block new and changed files, then burn down the old ones. Blocking everything on day one teaches people to bypass the check.
7. **Run the same command in three places**: a menu item in the modelling tool, a pre-commit hook and CI. Artists should never learn of a failure from CI first.
8. **Write messages for artists**: "Height is 180 m, expected about 1.8 m. Apply scale, then re-export with units in metres", instead of an assertion.

## Rules worth automating

| Rule | Detects |
|---|---|
| World bounds within the class range, minimum as well as maximum | Centimetre and inch mistakes |
| Lowest point near zero, or pivot at the agreed place | Floating or sunken objects |
| No negative or uneven node scale | Lighting and physics errors |
| Colour space by slot suffix | Roughness stored as sRGB |
| Triangles per metre of size | Overdense small parts |

## Pitfalls

- **Checking only `.blend` or `.fbx` sources** misses export mistakes.
- **Blender drops custom properties on glTF export by default**, so class tags stored there disappear. Turn on Custom Properties, or keep a sidecar file.
- **Compressed geometry hides defects.** Validate before Draco or meshopt, then again after for decoding support.
- **Waivers without an expiry** become the real standard.
- **Automated rules cannot judge appearance.** A grey cube passes all of them, so keep a visual review step.

## Verify

- Maintain a small set of deliberately bad files, one per rule. Each must fail with the right message, and a good file must pass.
- Track failures by rule every month. A rule that never fires, or is always waived, is wrong or unnecessary.
- Attach multi-angle renders to each review and have a person look at them.

## References

- [Khronos asset creation guidelines](https://github.com/KhronosGroup/3DC-Asset-Creation/blob/main/asset-creation-guidelines/RealtimeAssetCreationGuidelines.md)
- [glTF Validator](https://github.com/KhronosGroup/glTF-Validator)
- [glTF Transform CLI](https://gltf-transform.dev/cli)
