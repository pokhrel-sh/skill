---
name: build-browser-games-with-phaser-or-pixi
description: Build 2D browser games on Phaser or PixiJS with correct scene lifecycle, scaling, batching, audio unlock and teardown. Use when choosing between Phaser and Pixi, when speed differs on 144 Hz screens, listeners fire twice after restarting a scene, new Application() draws nothing in Pixi v8, or a Phaser 3 project moves to v4. Not for 3D; see build-3d-web-games-with-threejs.
license: MIT
metadata:
  subcategory: other-engines
  technologies: phaser, pixijs, typescript, webgl
  stage: implement
  level: mid
  environment: browser
  tools: browser devtools, vite
  outputs: playable game shell, scene structure, asset atlases
  related: build-3d-web-games-with-threejs, implement-fixed-timestep-loops, architect-game-state-and-scenes, optimize-webgl-applications
  version: '1.0'
  provenance: original
---

# Build browser games with Phaser or Pixi

End state: the game plays at the same speed on 60, 120 and throttled 30 Hz displays, survives a tab switch and a scene restart, and stays inside a known draw-call budget on a mid-range phone.

## Decisions

| | Phaser | PixiJS |
|---|---|---|
| What it is | Game framework: scenes, input, physics, audio, tilemaps | Rendering library: scene graph, textures, ticker |
| Choose when | It is a game and you want conventions | You have your own simulation, or a UI-heavy or embedded product |
| Physics | Arcade for boxes and circles; Matter for rotation and joints | Bring your own |

Check the installed major version first. Most online samples are for Phaser 3 and Pixi 7. In Phaser 4, FX and masks became one filter system, `setTintFill` was removed, and `DynamicTexture` needs an explicit `render()`. In Pixi 8, setup is asynchronous.

## Workflow

1. **Start the renderer properly.** Pixi 8 ignores options given to the constructor:

   ```js
   const app = new Application();
   await app.init({ resizeTo: window, autoDensity: true,
                    resolution: Math.min(devicePixelRatio, 2) });
   document.body.appendChild(app.canvas);
   ```

   The cap of 2 matters: a phone with a ratio of 3 shades more than twice as many pixels for little visible gain.
2. **Fix the units of time.** Pixi's `ticker.deltaTime` is a frame multiplier (1.0 at 60 FPS), and `ticker.deltaMS` is milliseconds. Phaser passes `delta` in milliseconds to `update`.
3. **Pack sprites into atlases** with 2 px extrusion to prevent seams. Pixi batches up to 16 textures at once, depending on hardware; every change of object type breaks the batch, so order the tree sprite, sprite, graphic, graphic.
4. **Choose scaling early**: a fixed logical size with `Phaser.Scale.FIT` for action games, or an extended field of view for exploration. Set `pixelArt: true` for nearest filtering.
5. **Structure Phaser scenes** as Boot, Preload, Game and a parallel UI scene. Reset run state in `init()`, because the constructor runs only once per game while the scene restarts many times.
6. **Unlock audio** on the first pointer or key event; browsers keep the context suspended until then.
7. **Drive menus and text with DOM** when they need accessibility or text input.

## Pitfalls

- **Double jumps after a restart.** Listeners added on `this.game.events`, `this.scale` or `window` outlive the scene. Remove them in the `shutdown` event, which is distinct from `destroy`.
- **Rewriting `Text` each frame** redraws a canvas and uploads a texture. Use bitmap text for scores and timers.
- **Arcade physics tunnelling.** It steps at 60 Hz by default, so a bullet above roughly its own size plus the wall's thickness per step passes through. Raise `fps`, enlarge the body, or raycast.
- **Moving Arcade sprites with `x +=`** bypasses velocity and breaks collision separation.
- **Returning to a hidden tab.** `requestAnimationFrame` stops. Pause on `visibilitychange`, and never award offline time from an unclamped delta.
- **Compressed textures look upside down after moving to Phaser 4**, which expects them flipped in Y.
- **SPA leaks.** Unmounting a route needs `game.destroy(true)` or `app.destroy()`; browsers drop the oldest WebGL context after about 16.

## Verify

- Run at 60 Hz and 120 Hz, and with 6x CPU throttling; a timed run across the level takes the same time.
- Restart the game scene 20 times and watch listener count and heap in the Performance monitor.
- On a real phone, check notch overlap, multi-touch, rotation and the first sound.
- Look at sprite edges while the camera scrolls for bleeding, shimmer or half-pixel blur.

## References

- [Phaser 3 to 4 migration guide](https://github.com/phaserjs/phaser/blob/master/changelog/v4/4.0/MIGRATION-GUIDE.md)
- [PixiJS v8 migration guide](https://pixijs.com/8.x/guides/migrations/v8)
- [PixiJS performance tips](https://pixijs.com/8.x/guides/concepts/performance-tips)
