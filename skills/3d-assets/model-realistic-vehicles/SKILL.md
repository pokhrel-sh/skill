---
name: model-realistic-vehicles
description: Model cars, trucks and motorcycles whose proportions, surface reflections, wheels and glass hold up beside a photograph. Use when a car model looks like a toy, reflections wobble along the body, wheels look wrong in the arches, or blueprints disagree with each other. Not for handling and physics; see simulate-arcade-and-realistic-vehicles.
license: MIT
metadata:
  subcategory: modeling
  technologies: blender
  stage: implement
  level: senior
  environment: blender
  tools: blender, reference photographs, manufacturer specifications
  outputs: vehicle model with separated wheels and panels, dimension sheet, reflection renders
  related: model-hard-surface-assets-in-blender, simulate-arcade-and-realistic-vehicles, critique-3d-model-realism, set-up-lookdev-turntables, track-3d-asset-licenses
  version: '1.0'
  provenance: original
---

# Model realistic vehicles

A convincing vehicle is won in the order proportion, surface, stance, detail. Work done out of that order gets thrown away.

## Workflow

1. **Write the dimension sheet from the manufacturer's specification**: length, width without mirrors, height, wheelbase, front and rear track, ground clearance, tyre size. These numbers overrule any blueprint.
2. **Derive the wheel from the tyre code.** For `225/45R17` the outer diameter is 17 x 25.4 + 2 x 225 x 0.45 = 634 mm, and the section width is 225 mm. Wrong wheel size is the usual reason a good body looks like a toy.
3. **Audit the blueprints.** Measure wheelbase divided by length in the side view and in the top view. If the ratios differ from the specification by more than about 1%, correct the image non-uniformly or discard it. Free blueprint sheets often mix model years.
4. **Match a photograph as a second check.** Read the focal length from EXIF, convert it to 36 mm equivalent, and place the camera until four wheel-centre and roof points align. Blueprints cannot reveal errors in depth.
5. **Build the body as continuous surfaces first**, with doors, bonnet and wings as one skin under subdivision. Use as few control loops as the curve allows. Every extra loop is a chance to dent a reflection.
6. **Cut panels only after the reflections flow.** Extract each panel, give it a returned edge with thickness, and set shut lines from photographs. Modern cars are typically 3-5 mm; older ones are wider and less even.
7. **Set the stance**: tyre-to-arch gap, slight negative camber where the real car has it, and a contact patch that is flattened, not tangent to the ground.
8. **Model depth where light enters**: lamp housings with reflector and lens, a grille with darkness behind it, a cabin with seats and a steering wheel, glass with thickness and tint.
9. **Prepare moving parts.** Each wheel is a separate object with its origin on the axle. The brake caliper is parented to the hub, not the spinning wheel.

## Pitfalls

- **Judging the body in matte clay.** Paint exposes curvature errors that diffuse shading hides, so inspect with stripes from the first surface pass.
- **Mirroring everything.** Fuel door, exhaust, wipers, steering wheel, badges and number plate are asymmetric.
- **Black void behind the glass.** An empty interior is visible from almost every angle.
- **Chrome with nothing to reflect** looks grey. Evaluate it under an environment that has a horizon and bright panels.
- **Unmodelled tread and sidewall** give away close shots; the sidewall lettering matters more than tread depth at eye height.
- **Badges and body designs are protected.** Check trademark and design rights before shipping a recognisable car commercially.

## Verify

- Turn on `check_reflection_horizontal`, then `check_reflection_vertical` MatCaps and orbit: highlights run unbroken from front wing to rear wing across the shut lines.
- Measure the model against every row of the dimension sheet.
- Render front three-quarter at 85 mm equivalent from bumper height, rear three-quarter, pure side, top and a low wheel close-up, then place each beside a photo taken from the same position.
- Spin each wheel 360 degrees. No wobble, and no contact with the arch at full steering lock.

## References

- [Blender cameras: focal length and sensor](https://docs.blender.org/manual/en/latest/render/cameras.html)
- [Khronos real-time asset creation guidelines](https://github.com/KhronosGroup/3DC-Asset-Creation/blob/main/asset-creation-guidelines/RealtimeAssetCreationGuidelines.md)
- [PhysicallyBased material database](https://physicallybased.info/)
