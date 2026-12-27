---
name: build-webxr-experiences
description: Ship VR and AR in the browser with WebXR and Three.js or Babylon.js, including session start, input, reference spaces, frame rate and non-headset fallback. Use when requestSession is rejected, the Enter VR button never appears, content sits at the wrong height, or a headset browser drops frames. Not for native headset apps; see build-openxr-applications.
license: MIT
metadata:
  subcategory: xr
  technologies: webxr, three.js, javascript
  stage: implement
  level: mid
  environment: browser
  tools: three.js, webxr emulator
  outputs: webxr page, input handling, fallback mode
  related: hold-xr-frame-rate-and-comfort, build-openxr-applications, handle-browser-compatibility-and-polyfills, compress-gltf-textures-with-ktx2
  version: '1.0'
  provenance: original
---

# Build WebXR experiences

End state: one URL that offers VR or AR where supported, remains a usable 3D page elsewhere, and holds the headset's frame rate.

## Workflow

1. **Serve over HTTPS.** `navigator.xr` exists only in secure contexts, so a LAN address over HTTP has no XR at all. For a USB-connected Quest, `adb reverse tcp:5173 tcp:5173` lets the headset open `localhost`, which counts as secure.
2. **Feature-detect with `isSessionSupported`** and show the button only then. Its presence does not guarantee that a session starts.
3. **Request the session inside the click handler.** `requestSession` needs transient user activation, and awaiting a fetch or asset load beforehand can consume it.

   ```javascript
   button.addEventListener("click", async () => {
     const session = await navigator.xr.requestSession("immersive-vr", {
       requiredFeatures: ["local-floor"],
       optionalFeatures: ["hand-tracking", "layers"],
     });
     await renderer.xr.setSession(session);
   });
   ```

4. **List as required only what you cannot work without.** One unsupported required feature rejects the whole request.
5. **Render from the session's loop**: `renderer.setAnimationLoop(fn)`. `window.requestAnimationFrame` may stop or run at the page's rate during an immersive session.
6. **Set scale and foveation before and during the session.** `renderer.xr.setFramebufferScaleFactor()` works only while no session is active; `setFoveation(0..1)` works while presenting. Choose a rate from `session.supportedFrameRates` with `updateTargetFrameRate`.
7. **Handle input through `inputSources`** and the `select` and `squeeze` events, so that controllers, hands and gaze-pinch all work. Read `targetRayMode` instead of assuming controllers.

## Decisions

- Ray for pointing: `getController(i)`. Model in the hand: `getControllerGrip(i)`. They are different spaces.
- Move the player by offsetting a parent rig or the reference space. Writing to the camera position has no effect during a session.
- AR on iOS Safari: do not plan on `immersive-ar`; provide a USDZ Quick Look link as the fallback.
- Text and video: composition layers stay sharper than textures in the scene, when `layers` is granted.

## Pitfalls

- An embedding iframe needs `allow="xr-spatial-tracking"`, or support is reported as absent.
- Models exported in centimetres look normal on a flat page and enormous in the headset. One unit is one metre.
- `local` puts the origin near the head, `local-floor` at the floor. Choosing `local` in a scene built for a floor sinks the user to eye level at y=0.
- `getPose` returns `null` when tracking is lost or the session is `visible-blurred`. Guard it every frame.
- Textures uploaded on first sight cause a hitch. Call `renderer.compileAsync` and upload textures before entering.
- Garbage created per frame, such as a new `Vector3` in the loop, turns into periodic judder.
- `transmission` materials and shadow maps cost another scene pass and are drawn at headset resolution.

## Verify

- Run on a physical headset through remote debugging (`chrome://inspect`) and record the frame time during a full head turn.
- Test with controllers, then with hands only, then with the headset removed and replaced mid-session.
- Desktop and phone without XR show orbit controls and the same content.
- Automate session start and a `select` event using an emulated device in CI.

## References

- [WebXR Device API specification](https://immersive-web.github.io/webxr/)
- [Three.js WebXRManager](https://threejs.org/docs/pages/WebXRManager.html)
- [WebXR Device API on MDN](https://developer.mozilla.org/en-US/docs/Web/API/WebXR_Device_API)
