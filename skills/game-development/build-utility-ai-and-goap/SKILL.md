---
name: build-utility-ai-and-goap
description: Build decision making that scores options (utility AI) or searches for action sequences (GOAP), and choose between them. Use when a behaviour tree needs endless special cases, NPCs dither between equally good actions, scores collapse to zero as considerations are added, planners cost too much per frame, or agents follow plans that are no longer valid. Not for fixed-priority behaviour; see build-behavior-trees.
license: MIT
metadata:
  subcategory: ai
  technologies: any
  stage: design
  level: senior
  environment: any
  tools: decision trace viewer
  outputs: scoring model or planner, tuning curves, decision traces
  related: build-behavior-trees, implement-grid-and-navmesh-pathfinding, balance-games-with-simulation-and-telemetry, build-real-time-strategy-units
  version: '1.0'
  provenance: original
---

# Build utility AI and GOAP

End state: every choice can be explained from a trace ("Heal 0.71 beat Flee 0.66"), adding an action needs no edits to the others, and decisions fit in a fixed time budget.

## Decisions

| Question | Utility AI | GOAP |
|---|---|---|
| What is decided | The best *single* next action | A *sequence* that reaches a goal |
| Fits | Needs simulation, combat choices, target selection | Puzzles of preconditions: get key, open door, take cover |
| Tuning | Curves; designers can shape them | Action costs; behaviour is indirect |
| Cost | Options times considerations | Graph search, can spike |
| Weak at | Multi-step intent | Smooth trade-offs by degree |

They combine well: utility picks the goal, a planner or behaviour tree carries it out. If two or three priorities describe the behaviour, neither is needed.

## Workflow

### Utility AI

1. **List decisions as (action, target) pairs.** "Attack A" and "attack B" are scored separately.
2. **Normalise each input to 0..1** with a documented range, then apply a response curve. Curves carry the design: hunger is ignorable until about 60% and then climbs steeply.
3. **Multiply considerations**, so any zero vetoes the option, and compensate for the count:

   ```python
   def score(considerations):
       total = 1.0
       for c in considerations:
           if c <= 0.0:
               return 0.0
           total *= c
       modification = 1.0 - 1.0 / len(considerations)
       return total + (1.0 - total) * modification * total
   ```

   Without this, five considerations at 0.9 give 0.59 and lose to a sloppy action with a single 0.7.
4. **Rank in buckets** (survival, combat, idle), and compare only within the highest bucket that has a valid option.
5. **Add commitment**: a bonus of about 10 to 25% for the current action, or a minimum duration, to stop dithering.
6. **Pick randomly among options near the top**, weighted by score, when predictability looks robotic.

### GOAP

1. **Keep the world state small**: a dozen or so symbolic facts, as a bitset. Positions are not facts; "at cover" is.
2. **Search backwards from the goal** with A*, using unmet conditions as the heuristic. Divide by the most conditions a single action can satisfy to keep it admissible.
3. **Check costly preconditions late**, such as path existence, only for actions on the current best plan.
4. **Replan on invalidation**: before each action recheck its preconditions, and drop the plan if they fail.
5. **Limit nodes per search and searches per frame**, and use a cheap default behaviour while waiting.

## Pitfalls

- **Raw inputs of differing scale.** Distance in metres overwhelms a health fraction. Normalise before weighting.
- **Tuning weights to fix a curve problem.** If an action wins only at the extremes, its curve shape is wrong.
- **Actions with overlapping effects in GOAP** multiply the branching factor. Prune those that dominate one another.
- **Plans that look stupid from outside.** The optimal plan may turn its back on the player. Put visible risk into action costs.
- **Everyone picks the same target.** Include a consideration for how many allies already chose it, or reserve targets.
- **Evaluating all agents on one frame** after an alarm. Queue decisions and accept 100 to 200 ms delay, which also reads as reaction time.

## Verify

- Store a trace with all inputs, curve outputs and scores for each decision, viewable for any agent and time.
- Sweep one input from 0 to 1 while holding others, and plot which action wins; look for gaps and slivers.
- Simulate 1,000 encounters headless. No action is chosen 0% of the time, and none dominates beyond the design intent.
- Assert that the planner returns within its node limit on the worst world state.
- Have playtesters describe what the NPC wanted. Mismatches show missing animation or barks more often than bad scoring.

## References

- [An Introduction to Utility Theory (Game AI Pro, chapter 9)](https://www.gameaipro.com/GameAIPro/GameAIPro_Chapter09_An_Introduction_to_Utility_Theory.pdf)
- [Three States and a Plan: The AI of F.E.A.R.](https://www.gamedevs.org/uploads/three-states-plan-ai-of-fear.pdf)
