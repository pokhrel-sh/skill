---
name: fix-game-visual-quality-problems
description: Diagnose why a game looks flat, washed out, plastic, shimmering or like a prototype, by isolating lighting, colour space, materials, scale and aliasing in order. Use when metals render black, colours look faded or too dark, objects seem to float, textures sparkle in motion, pixel art is blurry, or the scene looks cheap despite good assets. Not for game feel; see add-juice-and-feedback.
license: MIT
metadata:
  subcategory: presentation
  technologies: unity, unreal engine, godot, any
  stage: debug
  level: mid
  environment: any
  tools: renderdoc, buffer visualisation, screenshot comparison
  outputs: diagnosed causes, before and after captures, scene checklist
  related: manage-color-in-rendering, implement-physically-based-shading, fix-shadow-artifacts, choose-antialiasing-techniques, critique-3d-model-realism
  version: '1.0'
  provenance: original
---

# Fix game visual quality problems

End state: each complaint is traced to one stage and fixed there, and captures from fixed cameras show the improvement in every lighting condition the game uses.

## Workflow

1. **Set up five fixed cameras** covering typical play, including one in motion. Capture "before". Judging from a wandering editor view leads to circular tweaking.
2. **View single buffers**: albedo, normal, roughness, lighting only. Whichever first looks wrong is the stage to fix.
3. **Work in this order**, since each step alters how later ones appear:
   1. *Colour space and tone mapping.* Linear workflow, with one tone mapper at the end.
   2. *Scale.* Place a 1.8 m capsule beside doors, stairs and props. Wrong scale gives a toy look that no lighting repairs.
   3. *Exposure and key light.* One dominant source, clear direction, ambient low enough for shadows to show.
   4. *Contact.* Shadows or occlusion where objects meet the ground.
   5. *Materials.* Roughness variety, plausible albedo.
   6. *Reflections*, then *atmosphere*, and post-processing at the very end.
4. **Squint test.** Blur the capture heavily and turn it grey. The player and the goal must still stand out; if not, it is a composition problem and no shader will solve it.
5. **Change one thing, capture, compare** by flipping between images.

## Symptoms

| Seen | Usual cause |
|---|---|
| Metals black | Nothing to reflect: no probe, no skylight capture |
| Washed out or milky | sRGB texture read as linear, two tone mappers, or fog too dense |
| Too dark with harsh falloff | Project in gamma space with assets made for linear |
| Surface lighting looks inside out | Normal map green channel flipped (OpenGL or DirectX convention) |
| Blotchy or odd highlights | Roughness, metallic or normal map imported as sRGB |
| Everything plastic | Constant roughness near 0.5; no small-scale variation |
| Sparkle in motion | Missing mipmaps, or specular aliasing from sharp normal maps at low roughness |
| Floating objects | Shadow bias too high, shadow distance too long for its resolution, no ambient occlusion |
| Bands in sky and fog | 8-bit gradient without dithering |
| Flickering surfaces far away | Near plane too small for the depth range, or two coplanar faces |
| Blurry pixel art | Bilinear filtering, compression, or non-integer scaling |

## Pitfalls

- **Bloom, vignette and colour grading as a cure.** They hide the problem on one screen and exaggerate it on another. Switch all post effects off while diagnosing.
- **Albedo too dark or bright.** Non-metals normally lie between about 30 and 240 in sRGB; charcoal-black paint swallows all light, and pure white glows.
- **Assets from different packs** disagree in texel density, saturation and level of stylisation. Unify them through one grade of albedo and roughness, or drop the outliers. Consistency beats individual quality.
- **Uniform ambient light** removes all form. If everything is visible from everywhere nothing attracts attention.
- **Perfect edges and tiling.** Add bevels, decals and vertex-painted variation where the camera is close.
- **Judging in the editor** at a different quality level or resolution scale from the build.
- **Temporal smearing** taken for blurry textures: compare with the antialiasing disabled and the camera still.

## Verify

- Compare the five captures before and after at 100% zoom, and then as thumbnails.
- Pan slowly at the target resolution and watch foliage, wires and tiled floors.
- Check the *build* on an ordinary uncalibrated monitor, a television and a phone, bright and dark.
- Ask someone new "what would you look at first?" for each camera, and compare with your intent.
- Confirm that GPU time remains in budget on minimum hardware.

## References

- [Unity colour spaces](https://docs.unity.com/en-us/engine/6000.0/manual/materials-and-shaders/graphics-color/color-spaces)
- [Godot stretch and integer scaling](https://docs.godotengine.org/en/stable/tutorials/rendering/multiple_resolutions.html)
- [Filament: physically based rendering](https://google.github.io/filament/Filament.html)
