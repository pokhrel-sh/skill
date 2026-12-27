---
name: blend-inverse-kinematics-in-games
description: Add runtime IK for feet, hands, aiming and look-at on top of authored animation without popping, knee flips or hyperextension. Use when feet hover or sink on slopes and stairs, a hand misses the weapon grip or door handle, elbows flip, legs snap straight at full reach, or IK looks fine until the character moves. Not for robot arms; see solve-inverse-kinematics.
license: MIT
metadata:
  subcategory: presentation
  technologies: unity, unreal engine, godot, any
  stage: implement
  level: mid
  environment: any
  tools: bone debug drawing, frame stepping
  outputs: IK layer, weight curves, reach and surface tests
  related: build-animation-state-machines, rig-characters-for-games, build-kinematic-character-controllers, solve-inverse-kinematics, retarget-animations-between-skeletons
  version: '1.0'
  provenance: original
---

# Blend inverse kinematics in games

End state: contacts are exact when a limb is planted, the authored performance is untouched when it is not, and no frame shows a pop between the two.

## Decisions

| Task | Solver |
|---|---|
| Arm or leg | Two-bone analytic: exact, cheap, stable |
| Spine, tail, tentacle | FABRIK or CCD with angle limits |
| Look-at and aim | Rotation spread over spine, neck, head (for example 20/30/50%) with per-bone limits |
| Full body reach, climbing | Full-body solver such as the one in Unreal's IK Rig; costlier, so for few characters |

## Workflow

1. **Get the order right.** Animation pose, then pelvis, then feet, then spine and aim, then hands, and finally cloth and skinning. Hands come last because every earlier step moves the shoulders. In Unity, scripts that change bones run in `LateUpdate`, or use animation jobs; `OnAnimatorIK` is only called when *IK Pass* is ticked on that layer.
2. **Trace for ground** from about knee height above the animated foot straight down. Take position and normal, and ignore the character's own colliders and small debris.
3. **Offset instead of replacing.** Foot target = animated foot + (ground height − character plane height). This preserves the lift of each step. Setting the foot *to* the ground glues it down mid-stride.
4. **Lower the pelvis** by the greatest downward offset of either foot, or the lower leg cannot reach. Smooth it with a spring, and never raise it above the animated height.
5. **Weight by contact.** Author a foot-planted curve per clip, or derive one from foot speed and height. Full weight when planted, low while swinging, zero when airborne.
6. **Give the solver a pole vector** from the *animated* knee or elbow direction, not from a fixed point in the world.
7. **Limit the reach softly.** From roughly 95% of the limb length, ease the target back so the joint never becomes fully straight.
8. **Smooth targets, not bones.** Damp the ground offset and normal in character space, and reset on teleport.

## Pitfalls

- **Snap at full extension.** Near a straight limb a millimetre of target movement turns the knee by several degrees. That is step 7, not a smoothing problem.
- **Smoothing in world space** makes the feet drag behind a running character. Smooth only the vertical offset relative to the root.
- **Capsule on stairs.** The controller rises in steps while the feet are smoothed, so the body bobs. Smooth the visual root separately from the capsule.
- **Left hand on a weapon driven from the right.** Parent the grip target to the weapon *after* the right arm is final. One evaluation too early looks like a hand trailing by a frame.
- **Rolling the foot to a steep normal** breaks the ankle. Clamp to about 30 to 40° and blend out beyond walkable slopes.
- **Aim offset plus aim IK** applied together overshoots. Use authored poses for the broad motion and IK for the last few degrees.
- **Traces for distant characters.** Two casts each for a hundred NPCs is wasted; disable IK by level of detail, fading the weight rather than switching.

## Verify

- Build a test course: stairs both ways, 10° to 40° slopes, kerbs, a moving platform. Look from the side at ground level with feet, targets and poles drawn.
- Step through frames of a plant and a lift-off. No joint changes by more than about 10° between frames unless the clip does.
- Measure the distance from sole to ground when planted: under a centimetre while standing.
- Compare with IK off on flat ground. The two must be indistinguishable.

## References

- [Unity OnAnimatorIK](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/monobehaviour/onanimatorik)
- [Unity Animation Rigging](https://docs.unity3d.com/Packages/com.unity.animation.rigging@1.3/manual/index.html)
- [Unreal IK Rig](https://dev.epicgames.com/documentation/en-us/unreal-engine/ik-rig-in-unreal-engine)
