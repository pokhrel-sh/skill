---
name: implement-game-audio-with-middleware
description: Integrate FMOD Studio or Wwise with clean event ownership, voice limits, mixing, banks and loudness targets. Use when sounds keep playing after an object is destroyed, event instances leak, one hundred explosions turn to noise, 3D sounds play at the origin, builds are silent while the editor works, or music transitions are off the beat. Not for writing DSP; see build-realtime-audio-processing.
license: MIT
metadata:
  subcategory: presentation
  technologies: fmod studio, wwise, unity, unreal engine
  stage: implement
  level: mid
  environment: any
  tools: fmod studio profiler, wwise profiler, loudness meter
  outputs: audio event map, bank layout, voice and mix budget
  related: add-juice-and-feedback, build-realtime-audio-processing, normalize-audio-loudness, implement-game-accessibility-options, set-game-frame-and-memory-budgets
  version: '1.0'
  provenance: original
---

# Implement game audio with middleware

End state: code says *what happened* and designers decide how it sounds, every looping instance has an owner that stops it, and the busiest fight stays readable within a fixed voice count.

## Workflow

1. **Agree a naming and parameter contract** before anyone integrates: `event:/Weapons/Rifle/Fire`, parameters `Surface`, `Distance`, `Health` with ranges. Keep event references in data assets, not string literals in code.
2. **Split by lifetime:**

   ```csharp
   // One-shot: fire and forget. The event must end by itself.
   RuntimeManager.PlayOneShot(fireEvent, transform.position);

   // Loop or controllable: the component owns it.
   void OnEnable() {
       engine = RuntimeManager.CreateInstance(engineEvent);
       RuntimeManager.AttachInstanceToGameObject(engine, gameObject);
       engine.start();
   }
   void OnDisable() {
       engine.stop(FMOD.Studio.STOP_MODE.ALLOWFADEOUT);
       engine.release();
   }
   ```

   `release` marks the instance for destruction once it has *stopped*. It does not stop it, so a looping event played as a one-shot runs for the rest of the session.
3. **Limit voices per event** (start at 3 to 5 for gunshots and impacts) with a stealing rule: quietest or furthest for ambience, oldest for weapons. Global limits alone cut dialogue.
4. **Mix in buses with ducking**: dialogue lowers music and effects through a sidechain; critical cues sit in a bus that nothing ducks. Drive snapshots for pause, low health and underwater from game state.
5. **Lay out banks by when they are needed**: a permanent bank for UI and player, one for each level or character. Load asynchronously behind the loading screen, including sample data for sounds that must be instant.
6. **Vary repeated sounds**: 4 to 6 recordings, no immediate repeats, pitch within about ±1 semitone.
7. **Let audio lead music sync.** Schedule gameplay from the middleware's beat and marker callbacks, which arrive on another thread; pass them to the main thread through a queue.

## Pitfalls

- **3D event without a position.** It plays at the world origin, loud in one place and silent elsewhere. Set attributes before start and update them each frame.
- **Works in the editor, silent in a build.** Banks were not copied, the strings bank is missing when looking up by path, or a platform's banks were never built. Log the result code of every load and lookup.
- **Listener on the camera in a third-person game** puts attenuation far from the character. Position from the character, orientation from the camera is a usual compromise.
- **Low virtual-voice threshold with looping ambience** restarts sounds from the beginning when they return. Choose the virtualisation that resumes at the elapsed time for loops.
- **Pause by time scale does not affect middleware.** Pause the gameplay bus explicitly, leaving UI and music.
- **Mono sources imported as stereo** ignore part of the spatialisation and double memory.
- **Mixing on studio monitors only.** Check television speakers, headphones, a phone and night mode.

## Verify

- Load and unload a level ten times. Instance and voice counts in the live profiler come back to the baseline.
- Play the loudest scene and *listen*: enemy wind-ups and dialogue are still identifiable. Then mute everything else in turn to find the masker.
- Measure integrated loudness over 30 minutes of representative play. Console practice is around -24 LUFS ±2, and -18 for portable devices.
- Remove one bank from a build. The game logs an error and continues.

## References

- [FMOD Studio API: EventInstance](https://www.fmod.com/docs/2.03/api/studio-api-eventinstance.html)
- [FMOD for Unity: RuntimeManager](https://www.fmod.com/docs/2.03/unity/api-runtimemanager.html)
- [ITU-R BS.2434: loudness practice including games](https://www.itu.int/dms_pub/itu-r/opb/rep/R-REP-BS.2434-2018-PDF-E.pdf)
