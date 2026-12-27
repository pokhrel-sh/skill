---
name: implement-game-camera-systems
description: Build follow, third-person, first-person and side-scrolling cameras that are smooth at any frame rate, avoid walls and do not cause nausea. Use when the player model jitters against the camera, damping feels different at 30 and 144 FPS, the camera clips into walls or pops behind pillars, pixel art shimmers while scrolling, or screen shake drifts the view.
license: MIT
metadata:
  subcategory: core-systems
  technologies: any, unity, unreal engine, godot
  stage: implement
  level: mid
  environment: any
  tools: frame stepping, screen recording
  outputs: camera rig, collision handling, shake and comfort settings
  related: implement-fixed-timestep-loops, build-kinematic-character-controllers, add-juice-and-feedback, implement-game-accessibility-options, implement-rebindable-input-systems
  version: '1.0'
  provenance: original
---

# Implement game camera systems

End state: the target stays steady on screen at every frame rate, the camera never shows the inside of geometry, and each comfort-affecting motion has a setting.

## Workflow

1. **Compute the camera last**, after the target's *rendered* transform is final for the frame. If the target moves in fixed steps, follow its interpolated transform. Most "jittery player" reports are a camera and target updating on different clocks.
2. **Build it as a pipeline of pure stages**: desired pose, framing (dead zone, look-ahead), damping, collision, additive effects (shake, recoil), lens. Store the pose *before* effects, or shake accumulates into permanent drift.
3. **Damp independently of frame rate:**

   ```python
   import math

   def damp(current, target, half_life, dt):
       return target + (current - target) * math.exp(-math.log(2.0) * dt / half_life)
   ```

   `lerp(a, b, 0.1)` once per frame converges about 2.4 times faster at 144 FPS than at 60. Half-life in seconds also gives designers a unit they understand. Use a critically damped spring where velocity continuity matters.
4. **Keep look input out of the damping.** Rotation from mouse or stick applies directly on the same frame; only position follows softly. Damped aiming feels like input lag.
5. **Resolve collision with a sphere cast** from the target's shoulder to the desired position, using a radius larger than the near-plane half diagonal. Pull in at once and return slowly (start near 0.3 to 0.5 s) so passing pillars does not pump the zoom.
6. **Fade or hide the character** when the camera comes closer than roughly its own radius.
7. **Blend between cameras** by interpolating the pivot, orbit angles and distance rather than positions, which would cut through walls.

## Decisions

| Game | Framing rule |
|---|---|
| Platformer | Horizontal look-ahead with a dead zone; follow vertically only after landing or beyond a threshold |
| Third-person shooter | Shoulder offset, narrower field of view while aiming, crosshair traced from the camera and *then* from the muzzle |
| Top-down or strategy | Bounded pan, zoom towards the cursor, no roll |
| Pixel art | Snap to the texel grid at the lowest resolution, then apply the sub-pixel remainder when upscaling |

**Unity Cinemachine**: leave Update Method on Smart Update and Blend Update on Late Update unless you see judder; use Fixed Update for both only when the target is moved in fixed steps without interpolation.

## Pitfalls

- **A sphere cast that starts inside geometry** reports no hit in most engines. Check for overlap at the pivot first, and move the pivot inwards.
- **Occluders that should not push.** Exclude small props, foliage, triggers and other characters from the camera layer.
- **Gimbal trouble at the poles.** Clamp pitch to about ±85° or keep yaw and pitch as separate scalars; never read them back from Euler angles.
- **Shake as random offsets per frame** depends on frame rate and reads as noise. Sample smooth noise over time, prefer rotation to translation in 3D, and scale by squared trauma that decays.
- **Teleports and cuts** sweep the damped camera through the level. Provide a `snap()` that also resets velocity and motion-vector history.
- **Field of view quoted without an axis.** Vertical 60° is about 91° horizontal at 16:9, so mixing them gives a nauseating or zoomed view.

## Verify

- Record at 30, 60 and 144 FPS with a constant-speed target. Its screen position varies by less than a pixel or two.
- Back the camera into corners, doorways, low ceilings and foliage while rotating, and step through the capture for clipped walls.
- Play for 20 minutes with someone prone to motion sickness; shake, bob, blur and field of view must each be adjustable.
- Check 4:3, 16:9, 21:9 and split screen for lost framing.

## References

- [Frame-rate independent damping using lerp](https://www.rorydriscoll.com/2016/03/07/frame-rate-independent-damping-using-lerp/)
- [Cinemachine Brain update methods](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/CinemachineBrain.html)
- [Cinemachine Deoccluder](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/CinemachineDeoccluder.html)
