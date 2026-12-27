---
name: automate-headless-blender-pipelines
description: Run Blender unattended in CI or on a farm with trustworthy exit codes, reproducible settings, isolation and output checks. Use when a job reports success but wrote nothing, a script error is ignored, output goes to the wrong folder, EEVEE fails on a server, or batches leak memory. Not for writing the Blender Python itself; see script-blender-with-python.
license: MIT
metadata:
  subcategory: production
  technologies: blender, python, bash, ci
  stage: operate
  level: senior
  environment: ci or render farm
  tools: blender
  outputs: job wrapper, pinned runtime, output checks, run manifest
  related: script-blender-with-python, enforce-3d-asset-standards, inspect-3d-assets-from-multiple-angles, optimize-enormous-asset-libraries, debug-ci-only-failures
  version: '1.0'
  provenance: original
---

# Automate headless Blender pipelines

Assume Blender will exit 0 whatever happens. Success is proven by the output, not by the process.

## Workflow

1. **Pin the exact Blender build** by version and archive checksum, unpacked per job. Point releases change defaults and exporters.
2. **Order arguments deliberately.** They are executed left to right:

   ```bash
   blender -b --factory-startup --offline-mode --python-exit-code 1 \
     "$INPUT" --python job.py -- --output "$OUT/model.glb"
   ```

   - `--python-exit-code` must come before `--python`. Placed after, an uncaught exception still exits 0, as it does with the flag missing.
   - `-o` must follow the `.blend` file, which otherwise overwrites it, and precede `-a` or `-f`.
   - Everything after `--` belongs to your script; read it from `sys.argv`.
3. **Guard the input.** If the `.blend` cannot be read, Blender 5.3 prints an error, skips the script and exits 0. Test that the file exists, and require a completion marker:

   ```bash
   set -euo pipefail
   test -s "$INPUT"
   rm -f "$OUT/model.glb" "$OUT/done.json"
   blender -b --factory-startup --python-exit-code 1 "$INPUT" --python job.py -- --output "$OUT/model.glb"
   test -s "$OUT/done.json"
   test -s "$OUT/model.glb"
   ```

   The script writes `done.json` as its last action, with counts, bounds, Blender version and settings.
4. **Process one asset per Blender process.** It isolates crashes, returns memory and allows a timeout for each. Start-up costs about a second or two and is usually worth it.
5. **Choose the renderer by machine.** Cycles runs on CPU only. EEVEE and Workbench need a working GPU driver or a software one. Baking works only in Cycles.
6. **Make renders repeatable**: fixed Cycles seed, sample count, thread-independent output format, and a named view transform.
7. **Load extensions explicitly.** `--factory-startup` skips user preferences, so add-ons that worked on your desktop are absent. Pass `--addons` or enable them in the script.

## Pitfalls

- **Drivers that need full Python are disabled by default** unless `-y` is passed; simple math on `frame` still works. Affected rigs render in a default pose with one console line. Only pass `-y` for files you trust, since it runs code embedded in them.
- **Missing linked libraries and textures** do not stop a render; missing textures are magenta. Fail the job if any image or library path does not resolve.
- **`bpy.ops` calls returning `{'CANCELLED'}`** raise nothing. Check the return value.
- **Relative `//` paths** are not expanded by the glTF and STL exporters, which then try to write to the filesystem root. Pass absolute paths.
- **Two jobs sharing one temporary or cache folder** overwrite each other. Set a per-job directory.
- **Colour or exporter defaults changing with an upgrade** alter every asset at once. Re-render a golden set before moving the pin.

## Verify

- Break it on purpose: raise in the script, pass a missing file, fill the disk, and kill the process. All four must turn the job red.
- Run the same input twice and compare hashes, or pixel differences for renders.
- Generate a contact sheet from the exported file as an artefact of each run and look at it for new asset types.
- Load an output in the target runtime at least once per Blender version.

## References

- [Command-line arguments](https://docs.blender.org/manual/en/latest/advanced/command_line/arguments.html)
- [Rendering from the command line](https://docs.blender.org/manual/en/latest/advanced/command_line/render.html)
- [Scene export operators](https://docs.blender.org/api/current/bpy.ops.export_scene.html)
