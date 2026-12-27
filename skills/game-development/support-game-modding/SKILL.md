---
name: support-game-modding
description: Open a game to mods with a stable data and scripting API, a real sandbox, load order, save compatibility and Workshop distribution. Use when players already patch your files, mods break on each update, two mods conflict, saves die after a mod is removed, or you need to know if running community Lua or DLLs is safe. Not for organising your own content data; see implement-data-driven-game-content.
license: MIT
metadata:
  subcategory: production
  technologies: lua, steam workshop, unity, godot, unreal engine
  stage: design
  level: senior
  environment: any
  tools: steamworks sdk, lua
  outputs: mod format, api surface, sandbox tests, load order resolver
  related: implement-data-driven-game-content, build-versioned-save-systems, design-security-boundaries-and-sandboxing, embed-javascript-engines, prevent-path-traversal
  version: '1.0'
  provenance: original
---

# Support game modding

End state: a mod that worked last month still loads after your patch or says exactly why not, scripts reach only what the API grants, and removing any mod leaves a save that opens.

## Decisions

| Level | Players can | Risk |
|---|---|---|
| Data (JSON, tables, textures) | Add items, levels, translations | Low: parser bugs and oversized assets |
| Sandboxed scripts | Add behaviour | Medium: sandbox holes, endless loops |
| Native code (.NET assemblies, DLLs, engine packages with code) | Anything | Full trust; same as running a stranger's program |

Ship your own content through the data level first. If the base game does not use the format, it will never be good enough for others. Loading a .NET assembly cannot be sandboxed in the process, and Godot's PCK files can carry scripts, so tell players plainly.

## Workflow

1. **Give each mod a manifest**: unique ID, version, game API version, dependencies, incompatible mods. Namespace every identifier as `modid:item`.
2. **Prefer patches to replacements.** A mod that ships a full copy of `weapons.json` reverts your balance update and conflicts with all others. Support add, change field and remove operations, applied in load order.
3. **Resolve load order** topologically by dependencies, then by user order, and display the result. Report *which two* mods touch the same field.
4. **Version the API apart from the game.** Mark deprecated functions with a log warning for at least one major update, and offer an opt-in preview branch before each release.
5. **Build the script environment from nothing**, adding only what is safe:

   ```lua
   local env = { math = safe_math, string = safe_string, pairs = pairs, ipairs = ipairs, game = api }
   local chunk, err = load(source, "@" .. mod_id, "t", env)
   ```

   Mode `"t"` refuses precompiled bytecode. The default `"bt"` accepts it, and Lua's manual warns that crafted bytecode can crash the interpreter.
6. **Limit time and memory**: an instruction-count hook to abort runaway scripts, and a custom allocator with a ceiling for each state.
7. **Isolate failures.** Call hooks in protected mode, attribute the error to the mod, and disable it after repeated faults.
8. **Record active mods in each save**, and retain unknown data as opaque placeholders so that it returns when the mod does.

## Sandbox holes that are easily missed

- `("x"):rep(1e9)` works even if `string` is absent from the environment, because strings share a metatable. The hook does not interrupt a single C call either, so the memory limit has to catch it.
- `getmetatable("").__index` hands out the *real* `string` table, which one mod can alter for everyone. Lock it with `__metatable`.
- LuaJIT does not normally run count hooks inside compiled traces. Disable the JIT for untrusted code.
- `require`, `io`, `os`, `debug`, `loadfile` and `dofile` stay out, along with any API function that accepts a file path without normalising it.

## Workshop notes

- Read content only after `DownloadItemResult_t` arrives, and check its app ID, since the callback is delivered for other games too.
- Check `m_bUserNeedsToAcceptWorkshopLegalAgreement` after creating an item; until accepted, the item stays hidden and authors report a failed upload.
- Items update by themselves. In multiplayer compare mod IDs and content hashes at join, not just names.

## Pitfalls

- **Archives with `../` paths** or symbolic links write outside the mod folder.
- **Crash reports flooded by mods.** Attach the mod list and a "modded" flag to every report.
- **Exposing internal objects directly.** Each refactoring then breaks mods. Hand out opaque handles.

## Verify

- Keep a malicious test mod in CI: endless loop, huge allocation, file access, path escape, bytecode. All are contained and reported.
- Run ten popular mods against every release candidate, and *play* a level with them.
- Save with three mods, remove one, load, save, add it back. Its items reappear.
- Ask someone outside the team to make a new weapon using only the public documentation.

## References

- [Lua 5.4 manual: load and debug.sethook](https://www.lua.org/manual/5.4/manual.html)
- [Steam Workshop implementation guide](https://partner.steamgames.com/doc/features/workshop/implementation)
- [Godot: exporting packs, patches and mods](https://docs.godotengine.org/en/stable/tutorials/export/exporting_pcks.html)
