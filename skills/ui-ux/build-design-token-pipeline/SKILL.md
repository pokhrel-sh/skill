---
name: build-design-token-pipeline
description: Set up design tokens as versioned source files that generate CSS, Swift, Kotlin and other outputs, with primitive, semantic and component tiers, themes and CI checks. Use when hex values are copied between Figma and code, when iOS and web disagree on spacing, when renaming a token breaks apps silently, or when Style Dictionary emits [object Object]. Not for deciding colour values; see build-accessible-color-system.
license: MIT
metadata:
  subcategory: systems
  technologies: style-dictionary, json, css
  stage: implement
  level: senior
  environment: node
  tools: style dictionary, node
  outputs: token source files, build configuration, generated artefacts, ci checks
  related: build-accessible-color-system, govern-design-systems, translate-figma-designs-to-code, implement-dark-mode-and-theming, define-spacing-and-layout-grid
  version: '1.0'
  provenance: original
---

# Build a design token pipeline

End state: one reviewed change in the token source yields every platform's output, and CI rejects broken references, failed contrast and unannounced removals.

## Workflow

1. **Choose the source of truth**: the repository, or Figma variables with an export that opens a pull request. Two-way sync ends in silent overwrites. Figma's Variables REST API is limited to full members of Enterprise organisations, so check the plan before designing around it.
2. **Write tokens in the DTCG format** (first stable version, 2025.10). Dimensions and colours are objects there, and names must not start with `$` or contain `{`, `}` or `.`:

   ```json
   {
     "color": {
       "$type": "color",
       "blue": { "600": { "$value": { "colorSpace": "srgb", "components": [0.145, 0.388, 0.922], "hex": "#2563eb" } } },
       "action": { "bg": { "$value": "{color.blue.600}", "$description": "Primary button fill" } }
     },
     "space": {
       "$type": "dimension",
       "2": { "$value": { "value": 8, "unit": "px" } }
     }
   }
   ```

3. **Keep three tiers.** Primitives name values, semantics name jobs and refer to primitives, component tokens exist only where a component must differ. Applications may use semantics, never primitives.
4. **Model themes as alternate semantic files** with identical key sets, built separately.
5. **Build with references preserved** for CSS, so that overriding one variable cascades:

   ```js
   import StyleDictionary from 'style-dictionary';

   const sd = new StyleDictionary({
     source: ['tokens/**/*.tokens.json'],
     platforms: {
       css: {
         transformGroup: 'css',
         buildPath: 'dist/',
         files: [{ destination: 'tokens.css', format: 'css/variables', options: { outputReferences: true } }],
       },
     },
   });
   await sd.buildAllPlatforms();
   ```

6. **Publish as a package** with generated files committed or attached, a changelog, and a deprecation list.
7. **Add CI checks**: unresolved references, equal keys between themes, contrast for declared pairs, and a diff of removed or renamed names.

## Pitfalls

- **Version mismatch with the spec.** Style Dictionary 4.4 fails on object dimensions with "[object Object] is not a valid number". Version 5 handles them for CSS and needs Node 22 or later, though its documentation says 2025.10 support is still incomplete.
- **Native units come out wrong without an error.** With 5.8.1, the built-in `ios-swift` group turns 8 `px` into `CGFloat(128.00)`: it assumes rem and multiplies by 16. Register your own size transform that reads `unit`, and assert on a known value.
- **Units are only `px` and `rem`** in the format. Percentages, `ch` or `clamp()` need an extension or a hand-written layer.
- **Names that hold values** (`blue-button`, `space-8`) at the semantic tier become lies after a redesign.
- **Renaming is breaking.** CSS fails silently: an unknown variable makes the declaration invalid at computed-value time. Ship the old name as an alias for a release.
- **Tokenising everything.** A value used once by one component is a constant.

## Verify

- Change one primitive and rebuild. The diff touches every platform and nothing else.
- Unit-test one colour, one dimension and one duration per platform against literal expected output.
- Point an alias at a missing name; the build exits with an error.
- Search applications for primitive names and raw hex. The count is tracked and falls.

## Rollback

Consumers pin a version, so reverting means publishing a patch with the previous values. Never republish the same version.

## References

- [Design Tokens Format Module 2025.10](https://www.designtokens.org/tr/2025.10/format/)
- [Style Dictionary configuration](https://styledictionary.com/reference/config/)
- [Style Dictionary built-in transforms](https://styledictionary.com/reference/hooks/transforms/predefined/)
- [Figma Variables REST API](https://developers.figma.com/docs/rest-api/variables-endpoints/)
