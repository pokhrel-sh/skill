---
name: build-behavior-trees
description: Build game AI behaviour trees with correct running, abort and memory semantics, event-driven reactivity and usable debugging. Use when an NPC finishes an attack on a dead target, twitches between two branches, restarts a sequence every tick, ignores the player until a task ends, or the tree has become unreadable. Not for score-based or planned decisions; see build-utility-ai-and-goap.
license: MIT
metadata:
  subcategory: ai
  technologies: any, unreal engine, behaviortree.cpp
  stage: implement
  level: mid
  environment: any
  tools: behaviour tree debugger
  outputs: behaviour tree, task library with abort handling, decision log
  related: build-utility-ai-and-goap, implement-grid-and-navmesh-pathfinding, build-animation-state-machines, implement-steering-and-crowds, test-with-model-based-state-machines
  version: '1.0'
  provenance: original
---

# Build behavior trees

End state: any running task can be interrupted on any tick and leaves nothing behind, higher-priority behaviour takes over promptly, and a log explains why each decision was made.

## Decisions

- **Is a tree right?** Use a state machine for five or so modes with clear transitions, a behaviour tree for prioritised behaviour with fallbacks, and utility scoring when many options compete by degree. Unreal's StateTree combines selector-style choice with explicit transitions and suits agents with strong modes.
- **Memory or reactive composites?** This choice causes most bugs:

| Composite | On each tick | Use for |
|---|---|---|
| Sequence with memory | Resumes at the running child | Steps that must not repeat: aim, fire, reload |
| Reactive sequence | Rechecks from the first child, halting the running one on failure | A condition guarding an action |
| Fallback with memory | Does not reconsider earlier options | Trying alternatives once |
| Reactive fallback | Re-evaluates higher priorities | The top of the tree: flee, fight, patrol |

## Workflow

1. **Write priorities as a sentence**: "flee if badly hurt, otherwise fight if I see an enemy, otherwise investigate, otherwise patrol". That is the root fallback.
2. **Define the task contract**: `on_start`, `on_tick` returning Success, Failure or Running, and `on_halt`. Halting must cancel the path request, stop the montage and release claimed cover or tokens.
3. **Separate sensing from deciding.** Perception services write facts to a blackboard at 5 to 10 Hz; conditions only read. Conditions that raycast make cost proportional to tree size.
4. **Record facts with a timestamp**, such as `last_seen_at` and `last_seen_pos`, not `can_see_player`. Behaviour can then outlast a momentary break in sight.
5. **Add hysteresis to every threshold**: start fleeing at 25% health and stop at 40%; chase within 15 m and give up beyond 20 m.
6. **React to events.** Let blackboard changes trigger re-evaluation and abort lower branches (observer aborts in Unreal decorators) instead of ticking the whole tree each frame.
7. **Stagger the rest** across frames, and lower the tick rate with distance.

## Pitfalls

- **Halt is not implemented**, so an interrupted attack still deals damage from its animation event. Test interruption for every task.
- **Returning Success from "start moving".** The sequence then goes on to attack from across the map. Return Running until arrival.
- **Instant failure loops.** A failing leaf under a repeat-until-success burns its whole budget each tick. Add a cooldown.
- **State stored in the node object** when tree assets are shared leaks between agents. Keep it in per-agent memory; Unreal task nodes are shared unless instancing is enabled.
- **Blackboard keys as global variables.** Give each a writer and an expiry, and clear the target when the actor is destroyed.
- **Deep condition nesting.** When the same check appears in several branches, lift it to a guard on the subtree.
- **Every agent attacks together.** Trees choose individually; coordinate through attack tokens owned by a group manager.

## Verify

- Unit test each task by halting it on its first, middle and last tick, then checking for leftover movement, animation or reservations.
- Hold an agent exactly at each threshold for 30 s; branch changes stay under a set rate, such as one per second.
- Destroy the target during every task.
- With 200 agents, compare AI milliseconds per frame with staggering on and off.
- Watch from the player's view with the active branch shown above each agent. If observers cannot tell why it acts, add a tell such as a bark or pause.

## References

- [BehaviorTree.CPP basics](https://www.behaviortree.dev/docs/learn-the-basics/BT_basics)
- [BehaviorTree.CPP sequence variants](https://www.behaviortree.dev/docs/nodes-library/SequenceNode)
- [Unreal behavior trees](https://dev.epicgames.com/documentation/en-us/unreal-engine/behavior-trees-in-unreal-engine)
- [Unreal StateTree overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/overview-of-state-tree-in-unreal-engine)
