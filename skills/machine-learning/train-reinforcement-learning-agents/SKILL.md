---
name: train-reinforcement-learning-agents
description: Train and evaluate RL agents with a validated environment, reward audit, tuned baselines, correct time-limit handling and multi-seed statistics. Use when a custom Gymnasium environment does not learn, when reward rises but behaviour is wrong, when results vary wildly between seeds, or when a saved PPO policy acts randomly after loading. Not for language-model preference tuning.
license: MIT
metadata:
  subcategory: modeling
  technologies: gymnasium, stable-baselines3, pytorch
  stage: implement
  level: senior
  environment: any
  tools: python
  outputs: validated environment, multi-seed learning curves, evaluation protocol
  related: debug-neural-network-training, tune-hyperparameters-efficiently, manage-random-streams-reproducibly, verify-and-validate-simulations, compare-models-statistically
  version: '1.0'
  provenance: original
---

# Train reinforcement learning agents

End state: a policy that beats a random and a scripted agent across many seeds in a separate evaluation environment, with its reward confirmed by watching it.

## Workflow

1. **Try not to use RL.** If the dynamics are known, model-predictive control or a solver is easier to verify. If actions do not affect later states, it is a contextual bandit.
2. **Validate the environment before training.** Run `check_env`, then random actions for 10,000 steps, then a scripted policy. If a scripted expert cannot score well, no learner will.
3. **Check the horizon against gamma.** The effective horizon is about `1 / (1 - gamma)`: 0.99 sees around 100 steps. A goal 1,000 steps away is invisible, so repeat actions or raise gamma.
4. **Scale the interface**: continuous actions in [-1, 1], observations normalised, reward of order 1.
5. **Overfit something small.** One fixed start state must be solved quickly. If it is not, there is a bug, not a tuning problem.
6. **Scale up with vector environments**, and log episode length, entropy, approximate KL and explained variance as well as reward.
7. **Evaluate separately**: fixed evaluation seeds, deterministic policy, at least five training seeds and preferably ten.

## Decisions

| Problem | Start with |
|---|---|
| Fast simulator, any action type | PPO |
| Continuous actions, expensive steps | SAC |
| Small discrete action set, off-policy data | DQN family |
| Only logged data | Offline RL, with behaviour cloning as the baseline |
| Sparse reward with demonstrations | Pre-train by cloning, then fine-tune |

## Pitfalls

- **`terminated` and `truncated` are different.** A time limit is a truncation, and the value of the final state must still be bootstrapped. Merging them as `done` teaches that running out of time is death.
- **Vector environments autoreset on the *next* step by default** in Gymnasium 1.x, so the action sent just after an episode ends is ignored. Custom buffers must mask that transition.
- **`VecNormalize` statistics are not in the policy file.** Save and load them, then set `training = False` and `norm_reward = False` for evaluation. This is the usual cause of a loaded policy that acts at random.
- **Reward hacking looks like success on the curve.** Record videos at the best checkpoint. Log each reward term by itself.
- **Potential-based shaping keeps the optimal policy; arbitrary bonuses do not.** Use `gamma * phi(next) - phi(current)`.
- **Reporting the best of N seeds.** Use the interquartile mean with a stratified bootstrap interval across seeds.

```python
from stable_baselines3.common.vec_env import VecNormalize

eval_env = VecNormalize.load("vecnorm.pkl", eval_venv)
eval_env.training = False
eval_env.norm_reward = False
```

## Verify

- Random, scripted and learned policies appear on one chart, in the true task metric rather than the shaped reward.
- Reload the checkpoint in a new process: evaluation return matches the figure logged at save time.
- Perturb the dynamics (mass, delay, noise) by 10-20% and report the drop before anyone mentions hardware.

## References

- [Gymnasium: handling time limits](https://gymnasium.farama.org/tutorials/gymnasium_basics/handling_time_limits/)
- [Stable-Baselines3: RL tips and tricks](https://stable-baselines3.readthedocs.io/en/master/guide/rl_tips.html)
- [Agarwal et al.: Deep RL at the edge of the statistical precipice](https://arxiv.org/abs/2108.13264)
