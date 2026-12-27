---
name: build-animation-state-machines
description: Build character animation graphs with responsive transitions, layers, blend spaces and events that stay readable as moves are added. Use when attacks start late or replay after the button, characters slide or moonwalk, Any State restarts a clip every frame, footstep events fire twice, or the animator has become a web of arrows. Not for foot planting or aiming adjustments; see blend-inverse-kinematics-in-games.
license: MIT
metadata:
  subcategory: presentation
  technologies: unity, unreal engine, godot, any
  stage: implement
  level: mid
  environment: any
  tools: animator window, frame stepping
  outputs: animation graph, parameter contract, transition tests
  related: blend-inverse-kinematics-in-games, build-kinematic-character-controllers, retarget-animations-between-skeletons, model-state-machines-explicitly, architect-game-state-and-scenes
  version: '1.0'
  provenance: original
---

# Build animation state machines

End state: gameplay decides and animation displays, input shows on screen within two or three frames, and adding a move does not require touching unrelated transitions.

## Decisions

- **Who is in charge?** Keep gameplay state in code and send the graph a small contract: speed, local direction, grounded, action ID, aim pitch. When the graph's current state is queried to decide whether the player may jump, both become fragile.
- **Root motion or in-place?** Root motion for committed moves (heavy attacks, vaults, climbing). In-place, code-driven movement for locomotion that must respond at once. Predicted multiplayer strongly favours in-place, since extracted motion has to be replayed.
- **Graph or direct play?** Locomotion suits a blend tree. One-off actions suit a direct call (`CrossFadeInFixedTime`, a montage) on a layer or slot, which avoids dozens of arrows.
- **Motion matching** replaces hand-built locomotion transitions when you own hours of dense motion capture and can afford its memory. It does not remove the need for action logic.

## Workflow

1. **Place locomotion first** as a 2D blend by local velocity, in real units. Author or measure each clip's speed, and scale playback so feet match the ground.
2. **Synchronise walk and run** by normalised foot phase. Otherwise the blend puts a left foot against a right foot, and the legs shuffle. Unreal: sync groups; Unity: matched cycle offsets with loops cut at the same foot.
3. **Set transitions from the player's view**: into an action 0.05 to 0.1 s, out of it 0.15 to 0.3 s, and interruptible.
4. **Layer the upper body** with a mask from the spine, and rotate partway through the spine to stop a hard break at the hips.
5. **Drive gameplay windows by data**: hit frames in ticks alongside the clip, not by clip events.
6. **Debug with the live graph** and a frame-stepped recording of the pressed button.

## Pitfalls

- **Unity's default transition has *Has Exit Time* on**, waiting for the current clip to near its end. This is the usual half-second delay. Turn it off for input-driven transitions.
- **Triggers persist until consumed.** An attack pressed in mid-air fires on landing. Reset the trigger when the action is refused, or send an action ID instead.
- **Any State with *Can Transition To Self*** restarts the clip while the condition is true, freezing on frame one.
- **Mixed *Write Defaults*** settings between states leave limbs stuck in poses from an earlier clip. Use one setting for the whole controller.
- **Events in blended clips.** Both the walk and run clips raise a footstep. Check `animationEvent.animatorClipInfo.weight`, or accept events from the dominant clip only.
- **Off-screen culling.** Animators stop updating bones when not visible, so weapon colliders and sockets freeze. Exempt characters with gameplay attached.
- **Speed parameter from input rather than motion** makes the character run against a wall.
- **In Unreal, logic in the Event Graph** runs on the game thread for every character. Move variable updates to thread-safe functions.

## Verify

- Film at 120 FPS or more, and count frames between the press and the first visible pose change for each action.
- Fuzz the controls for five minutes. Afterwards the graph is in the state matching gameplay, with nothing pending.
- Watch feet on a grid floor at slow walk, jog, run, strafe and backwards; no sliding larger than a few centimetres.
- Play every action from every locomotion state at 0.25x and look for pops at the first and last frame.

## References

- [Unity animation transitions](https://docs.unity.com/en-us/engine/6000.0/manual/animation-section/animation-mecanim/animation-animator-controller/animation-state-machines/class-transition)
- [Unity AnimationEvent](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/animationevent)
- [Unreal sync groups](https://dev.epicgames.com/documentation/en-us/unreal-engine/animation-sync-groups-in-unreal-engine)
- [Unreal animation optimisation](https://dev.epicgames.com/documentation/en-us/unreal-engine/animation-optimization-in-unreal-engine)
