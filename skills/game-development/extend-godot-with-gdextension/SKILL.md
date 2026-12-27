---
name: extend-godot-with-gdextension
description: Build, bind, ship and debug a C++ GDExtension for Godot 4 with godot-cpp, including version targeting and per-platform libraries. Use when a GDScript hot loop needs native speed, a C or C++ library must be wrapped, the editor says "GDExtension dynamic library not found", or an extension loads in the editor but not in an exported game.
license: MIT
metadata:
  subcategory: godot
  technologies: godot, gdextension, cpp, scons
  stage: implement
  level: senior
  environment: godot editor, native toolchain
  tools: scons, godot-cpp, native debugger
  outputs: extension library, gdextension manifest, platform build matrix
  related: optimize-godot-performance, design-stable-c-abi-libraries, bind-native-libraries-with-ffi, find-memory-bugs-with-sanitizers
  version: '1.0'
  provenance: original
---

# Extend Godot with GDExtension

End state: a class written in C++ appears in the editor like a built-in node, reloads after recompiling, and is present in every exported platform.

## Decisions

- **GDExtension or engine module?** Use GDExtension unless you need an engine API that it does not expose, or must change engine code. A module requires shipping custom export templates.
- **Is native code the fix?** It pays when a loop does much work per call. Crossing the boundary thousands of times per frame for trivial work can lose to typed GDScript, so expose batch methods taking packed arrays.
- **API version**: target the *lowest* Godot version that has the features you need. An extension built for 4.3 loads in 4.4, but not the reverse. godot-cpp 10 and later is versioned separately from the engine and targets 4.3 or newer.

## Workflow

1. **Add godot-cpp as a pinned submodule** and set the API version in your `SConstruct`, so a build never silently uses the newest:

   ```python
   env = SConscript("godot-cpp/SConstruct", {"api_version": "4.5"})
   env.Append(CPPPATH=["src/"])
   library = env.SharedLibrary(
       "project/bin/libsim{}{}".format(env["suffix"], env["SHLIBSUFFIX"]),
       source=Glob("src/*.cpp"),
   )
   Default(library)
   ```

2. **Declare the class** with `GDCLASS(FlowField, Node3D)`, and bind methods and properties in `static void _bind_methods()` using `ClassDB::bind_method(D_METHOD("solve", "goals"), &FlowField::solve)`.
3. **Register at scene level** in the initializer with `GDREGISTER_CLASS(FlowField)`, returning early for other levels. Use `GDREGISTER_RUNTIME_CLASS` if its `_process` should not run in the editor.
4. **Write the manifest**:

   ```toml
   [configuration]
   entry_symbol = "sim_library_init"
   compatibility_minimum = "4.5"
   reloadable = true

   [libraries]
   macos.debug = "res://bin/libsim.macos.template_debug.universal.dylib"
   macos.release = "res://bin/libsim.macos.template_release.universal.dylib"
   windows.debug.x86_64 = "res://bin/libsim.windows.template_debug.x86_64.dll"
   windows.release.x86_64 = "res://bin/libsim.windows.template_release.x86_64.dll"
   linux.debug.x86_64 = "res://bin/libsim.linux.template_debug.x86_64.so"
   linux.release.x86_64 = "res://bin/libsim.linux.template_release.x86_64.so"
   ```

5. **Build both targets**: `scons target=template_debug` for the editor and debug exports, `scons target=template_release` for release exports.
6. **Attach a native debugger** to the running game process rather than the editor, unless the bug is in tool code.

## Pitfalls

- **Works in the editor, missing in the export.** The editor loads the *debug* entry, so an absent *release* line or architecture shows up only in the shipped build.
- **Extension code runs in the editor.** A `_process` that moves nodes will edit the open scene. Check `Engine::get_singleton()->is_editor_hint()`.
- **Mixed allocators.** Create Godot objects with `memnew` and free them with `memdelete` or `queue_free`. Hold `RefCounted` types in `Ref<T>`; a raw pointer to one dangles.
- **Static `String`, `StringName` or `Ref` globals** construct before the engine interface exists and crash at load. Create them in the initializer, and release them in the terminator.
- **Float precision mismatch.** An engine built with double precision needs an extension built to match, using that engine's own `extension_api.json` from `godot --dump-extension-api`.
- **Touching the scene tree from a worker thread** corrupts state intermittently. Return results through `call_deferred`.
- **macOS refuses downloaded libraries** that are unsigned; sign them as part of the export.

## Verify

- Export a release build for each platform on a clean machine and call the class there.
- Recompile with the editor open; a changed method is available without restarting.
- Benchmark the GDScript version against the bound method with realistic batch sizes, including argument conversion.
- Open and close a scene holding the node 100 times under AddressSanitizer or a leak checker.

## References

- [godot-cpp getting started](https://docs.godotengine.org/en/stable/tutorials/scripting/cpp/gdextension_cpp_example.html)
- [About godot-cpp and version compatibility](https://docs.godotengine.org/en/stable/tutorials/scripting/cpp/about_godot_cpp.html)
- [godot-cpp repository](https://github.com/godotengine/godot-cpp)
