---
name: port-games-across-platforms
description: Port a game between PC, Linux, Steam Deck, macOS, mobile and consoles by isolating platform services and testing input, suspend, storage, shaders and CPU differences early. Use when a build compiles for the new platform but crashes, assets are missing on Linux, behaviour differs on ARM, the console version loses saves on suspend, or certification fails. Not for build automation; see run-game-build-pipelines.
license: MIT
metadata:
  subcategory: production
  technologies: unity, unreal engine, godot, cpp, steam deck, android
  stage: migrate
  level: senior
  environment: target hardware
  tools: devkits, platform profilers, sanitizers
  outputs: platform layer, port risk list, certification checklist, device test results
  related: run-game-build-pipelines, optimize-games-for-low-end-hardware, build-versioned-save-systems, implement-rebindable-input-systems, set-game-frame-and-memory-budgets
  version: '1.0'
  provenance: original
---

# Port games across platforms

End state: gameplay code contains no platform checks, the game survives everything the operating system can do to it, and the certification list has been tested by you before the platform holder sees it.

## Workflow

1. **Prove feasibility in one or two weeks**: the heaviest scene running on real hardware, ugly but measured for memory, CPU and GPU. If CPU or memory is over by more than half, this is a redesign, not a port; say so now.
2. **Sort third-party code.** List every plugin, middleware and native library with its support for the target. A single missing binary often decides the schedule.
3. **Create the platform layer**: users, storage, achievements, friends, commerce, text entry, invitations, lifecycle. Provide a null implementation, so the game runs with none of it.
4. **Then content and performance**, then the user interface, then certification.

Console SDK documentation is confidential. Take requirements only from the platform holder's portal under your own agreement; public summaries are outdated.

## What differs

| Area | Check |
|---|---|
| File names | Linux and Android are case-sensitive; Windows is not. `Textures/Hero.PNG` loads on one only. Proton hides this, a native build does not |
| Lifecycle | Suspend can come at any instant, and the process may never resume. Save on the notification, not on quit |
| Sockets, GPU, audio | May be dead after resume; reconnect and recreate |
| Storage | Limited size, slow commits, no direct file paths; writes can fail when full |
| Input | Glyphs, touch, device removal in play, and confirm/cancel positions, which are swapped on Nintendo pads relative to Xbox |
| Graphics | Shader variants, texture formats (BC on desktop, ASTC on mobile), clip-space and precision rules |
| Clock | Players change it; sleep makes it jump |

## CPU differences between x86 and ARM

- **Memory ordering is weaker on ARM.** Lock-free code with missing acquire or release barriers works on x86 for years and corrupts data on phones, consoles or Apple silicon.
- **Out-of-range float-to-integer conversion** saturates on ARM and yields `0x80000000` on x86 for 32-bit. It is undefined behaviour in C++, and typically shows up in hash and tile-index code.
- **Plain `char` is unsigned** on Android and Linux ARM ABIs, but signed on x86 and on Apple platforms.
- **Fused multiply-add** may be used by default when compiling for ARM64, so physics and replays diverge between platforms.
- **16 KB memory pages** on newer Android devices need every native library to be aligned to match; Google Play requires support from apps that target Android 15 or later.

## Pitfalls

- **Scattered `#if PLATFORM` blocks** rot unnoticed because only one configuration compiles locally. Build all targets in CI from day one.
- **Cloud saves between platforms** carrying graphics settings: a Steam Deck then starts with the desktop's resolution. Store these per device.
- **Launchers and .NET dialogs** before the game cannot be used with a controller and count against Deck Verified status.
- **Porting from the released branch** while the main game continues to change. Merge every week.
- **Time for certification.** Plan for at least one failed submission.

## Verify

- Suspend and resume 50 times: in menus, loading, saving, online matches and cutscenes.
- Fill the storage, pull out the controller, switch the user, lose the network. Each gives a proper message.
- Rename assets to a different case on purpose; CI must catch it.
- Run ThreadSanitizer on the job system and lock-free queues.
- Play from beginning to end on the actual device, held as customers hold it, looking at text size, brightness and heat.

## References

- [Steam Deck and Steam Machine compatibility](https://partner.steamgames.com/doc/steamhardware/compat)
- [Steam hardware recommendations](https://partner.steamgames.com/doc/steamhardware/recommendations)
- [Android 16 KB page sizes](https://developer.android.com/guide/practices/page-sizes)
