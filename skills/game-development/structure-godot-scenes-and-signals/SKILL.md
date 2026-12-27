---
name: structure-godot-scenes-and-signals
description: Organise a Godot 4 project into self-contained scenes that call down and signal up, with resources for data and few autoloads. Use when get_node paths like ../../HUD break after moving a node, "Invalid access on a null instance" appears in _ready, editing one enemy's stats changes them all, or autoloads know about every scene. Not for frame-rate work; see optimize-godot-performance.
license: MIT
metadata:
  subcategory: godot
  technologies: godot, gdscript
  stage: design
  level: junior
  environment: godot editor
  tools: godot editor
  outputs: scene tree layout, signal contracts, resource types
  related: optimize-godot-performance, architect-game-state-and-scenes, implement-data-driven-game-content, extend-godot-with-gdextension
  version: '1.0'
  provenance: original
---

# Structure Godot scenes and signals

End state: any gameplay scene opens and runs alone with F6, a scene reaches outside itself only through signals or values handed to it, and moving a node breaks nothing.

## Workflow

1. **Run each scene by itself** (F6). Errors list its hidden dependencies: autoload lookups, `../` paths, `get_tree().root` access. This is the refactoring backlog.
2. **Apply one direction rule.** A parent calls methods on its children; a child emits a past-tense signal (`died`, `item_collected`) and does not know who listens. Siblings are wired by their common parent.
3. **Inject what a child needs** rather than letting it search:

   ```gdscript
   class_name Turret
   extends Node3D

   signal fired(projectile: Node3D)

   @export var stats: TurretStats
   var target: Node3D          # set by the level, never looked up here

   func _ready() -> void:
       assert(stats != null, "Turret needs TurretStats")
   ```

4. **Replace long paths** with `@export var health_bar: ProgressBar` or a unique name (`%HealthBar`). Unique names resolve only within the same scene file, which is a useful boundary: needing one across scenes means a method or signal is missing.
5. **Move tunable data into `Resource` classes** saved as `.tres`.
6. **Limit autoloads** to things with true application lifetime: settings, save, audio buses, scene switching. An autoload that holds `player` or `current_boss` is a global variable with a crash waiting at every scene change.
7. **Commit `.uid` files** next to scripts and shaders (Godot 4.4+). Ignoring them makes references break on other machines.

## Decisions

| Relationship | Use |
|---|---|
| One listener, known at edit time | Signal connected in the editor or in the parent's `_ready` |
| Many unrelated listeners | Small event autoload with typed signals, kept to app-level events |
| "Do this to all enemies" | Group plus `get_tree().call_group()` |
| Shared behaviour across node types | Child component node, not deeper inheritance |
| Data with no position or processing | `Resource` or `RefCounted`, not a Node |

## Pitfalls

- **`_ready` runs children first.** A child that reads its parent there sees an uninitialised one. Let the parent push values down, or `await owner.ready`.
- **Resources are shared.** All instances loading the same `.tres` hold one object, so `stats.health -= 10` damages every enemy and even persists in the editor session. Keep mutable state in the node, `duplicate()` it, or enable *Local to Scene*.
- **`change_scene_to_file` is deferred.** The old scene still exists on the next line, and `current_scene` may be null for a moment. Wait for `SceneTree.scene_changed` where your version has it.
- **Changing physics objects inside a physics signal** raises "Can't change this state while flushing queries". Use `call_deferred` or connect with `CONNECT_DEFERRED`.
- **Double connection.** Connecting both in the editor and in code logs an error; reconnecting in a re-entered `_enter_tree` does so as well. Guard with `is_connected`.
- **Editable Children** on an instance ties the parent to the child's internals, and those overrides vanish quietly if nodes are renamed.
- **`remove_child` without `queue_free`** leaves an orphan. `Node.print_orphan_nodes()` lists them in debug builds.

## Verify

- Every scene under the gameplay folder starts alone with no errors in the Output panel.
- A search for `"../../` and `get_node("/root` returns only documented exceptions.
- Damage one of three identical enemies; the other two keep full health.
- Load and leave a level twenty times while watching the Orphan Nodes and Object Count monitors; both return to baseline.
- Reparent the HUD in the editor and play: labels and bars still update.

## References

- [Scene organization](https://docs.godotengine.org/en/stable/tutorials/best_practices/scene_organization.html)
- [Scene unique nodes](https://docs.godotengine.org/en/stable/tutorials/scripting/scene_unique_nodes.html)
- [Resources](https://docs.godotengine.org/en/stable/tutorials/scripting/resources.html)
