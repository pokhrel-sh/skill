---
name: build-3d-web-games-with-threejs
description: Build a 3D browser game on Three.js with a clean loop, disposed resources, instancing, correct colour and compressed assets. Use when GPU memory climbs between levels, instances vanish at screen edges, textures look washed out, the first shot freezes the game, or a Three.js upgrade changes the lighting. Not for 2D; see build-browser-games-with-phaser-or-pixi.
license: MIT
metadata:
  subcategory: other-engines
  technologies: three.js, webgl, webgpu, javascript
  stage: implement
  level: mid
  environment: browser
  tools: browser devtools, renderer.info, gltf-transform
  outputs: game loop and scene structure, asset pipeline, memory and draw-call checks
  related: build-browser-games-with-phaser-or-pixi, optimize-webgl-applications, compress-gltf-textures-with-ktx2, render-massive-instanced-scenes, build-webxr-experiences
  version: '1.0'
  provenance: original
---

# Build 3D web games with Three.js

End state: levels load and unload with GPU resource counts returning to baseline, the simulation is independent of rendering, and the first use of every effect is free of hitches.

## Discover

- Read the exact `three` version. Releases change behaviour with only about ten releases of deprecation warnings, so pin it and upgrade in steps with the migration guide open. Lighting changes land in ordinary releases: r188 altered how ambient light and occlusion affect metals.
- Decide the renderer: `WebGLRenderer` is the conservative choice. `WebGPURenderer` falls back to WebGL 2 by itself, but needs node materials instead of `onBeforeCompile` or raw GLSL.

## Workflow

1. **Own one loop** through `renderer.setAnimationLoop`. For `WebGPURenderer` this also waits for asynchronous initialisation; with a hand-written loop you must `await renderer.init()`.
2. **Step the simulation at a fixed rate**, and copy interpolated transforms to meshes. Use `Timer` with `timer.connect(document)` rather than the deprecated `Clock`, so a hidden tab does not return a delta of several minutes.
3. **Keep gameplay state outside `Object3D`.** Meshes are a view; saving, tests and a server cannot depend on them.
4. **Set colour once.** Colour and emissive maps need `texture.colorSpace = THREE.SRGBColorSpace`; normal, roughness and metalness maps must stay linear. `GLTFLoader` does this, `TextureLoader` does not.
5. **Prepare assets offline** as glTF with meshopt or Draco geometry and KTX2 textures. A 4K PNG that downloads as 3 MB occupies about 85 MiB of GPU memory with mipmaps.
6. **Batch repeats.** `InstancedMesh` for one geometry many times; `BatchedMesh` for different geometries sharing a material.
7. **Warm up before play**: `await renderer.compileAsync(scene, camera)` with one of each effect present, behind the loading screen.
8. **Unload explicitly.** Removing an object from the scene frees nothing on the GPU:

   ```js
   function disposeTree(root) {
     root.traverse((o) => {
       o.geometry?.dispose();
       for (const m of [o.material].flat().filter(Boolean)) {
         for (const v of Object.values(m)) if (v?.isTexture) v.dispose();
         m.dispose();
       }
     });
     root.removeFromParent();
   }
   ```

   Do not use it on assets shared with the next level; reference-count those.

## Pitfalls

- **Instances disappear together.** The bounding sphere is computed once. After moving instances with `setMatrixAt`, set `instanceMatrix.needsUpdate = true` and call `computeBoundingSphere()`, or the group is culled by its old position.
- **Render targets, shadow maps and post-processing passes** hold the largest allocations and need their own `dispose()`.
- **Z-fighting from a tiny near plane.** Moving `near` from 0.01 to 0.1 recovers far more depth precision than lowering `far`.
- **`renderer.info` resets per render call.** With post-processing it reports only the last fullscreen pass. Set `info.autoReset = false` and reset once per frame.
- **Allocating vectors in the loop** causes collection pauses. Reuse scratch objects.
- **Raycasting against render meshes** tests every triangle. Use simplified colliders or a physics library.
- **Uncapped pixel ratio.** Clamp to about 2 and offer a render-scale option.

## Verify

- Load and unload the same level ten times. `renderer.info.memory.geometries` and `.textures` return to the same numbers.
- `renderer.info.render.calls` in the busiest view meets the budget set for your lowest device.
- Compare a screenshot with the asset in a reference glTF viewer; washed-out or dark colours indicate a colour-space error.
- Trigger every effect in a fresh profile while recording performance, and look for long tasks at first use.
- Simulate loss with `renderer.forceContextLoss()`, and confirm the game shows a recovery path.

## References

- [WebGLRenderer](https://threejs.org/docs/pages/WebGLRenderer.html)
- [WebGPURenderer](https://threejs.org/docs/pages/WebGPURenderer.html)
- [InstancedMesh](https://threejs.org/docs/pages/InstancedMesh.html)
- [Three.js migration guide](https://github.com/mrdoob/three.js/wiki/Migration-Guide)
