---
name: close-sim-to-real-gap
description: Find and reduce the differences between simulated and real robot behaviour through system identification, latency modelling, domain randomisation and staged deployment. Use when a policy or controller works in simulation and fails on the robot, when a walking policy trembles on hardware, or when nobody knows which mismatch matters. Not for running the simulator; see simulate-robots-in-isaac-sim.
license: MIT
metadata:
  subcategory: simulation
  technologies: python, mujoco, isaac-sim, gazebo
  stage: optimize
  level: senior
  environment: any
  tools: simulator, data logger, python
  outputs: gap report, identified parameters, randomisation ranges, deployment gates
  related: simulate-robots-in-isaac-sim, calibrate-simulation-parameters, train-reinforcement-learning-agents, model-robot-dynamics
  version: '1.0'
  provenance: original
---

# Close the sim-to-real gap

End state: a ranked list of mismatches with measured size, simulation parameters fitted to logs, and a deployment ladder with written criteria.

## Workflow

1. **Replay real commands in simulation.** Record joint targets, states and IMU on the robot, feed the same targets open loop to the simulator, and overlay the responses. This isolates plant error from policy error. Do it with a plain sine sweep before any learned policy.
2. **Measure latency end to end**, from the physical event to the changed actuator output, including filters. Toggle a target and look for motion onset. Tens of milliseconds missing in simulation explain most trembling.
3. **Fix in order of effect**:

   | Order | Mismatch | Remedy |
   |---|---|---|
   | 1 | Delay and control rate | Model as a random delay buffer around the measured value |
   | 2 | Actuator: torque-speed curve, saturation, friction, rotor inertia | Identify per joint, or fit an actuator network from logs |
   | 3 | Observations: noise, bias, scaling, missing samples | Copy the driver's real processing, including its filter |
   | 4 | Mass and centre of mass | Weigh; suspend or balance to locate the centre |
   | 5 | Contact and friction | Randomise; hard to identify and varies by floor |

4. **Randomise around identified values**, not in place of identification. Start narrow, at the confidence interval of your fit, and widen until simulated performance falls slightly. Ranges that are too wide produce timid, energy-hungry behaviour.
5. **Constrain the policy**: penalise action rate and torque, limit the action range, and filter the output the same way in both worlds.
6. **Export and compare numerically.** Run recorded observations through the training-side network and the deployed one. The outputs must match to about 1e-5. Joint order and normalisation constants are the usual culprits.
7. **Deploy by gates**, below.

## Deployment gates

1. Policy runs on the robot computer with motors off; actions are logged and look like those in simulation.
2. Robot suspended or on a stand, torque limited to a third. The operator holds a stop that cuts motor power, checked immediately beforehand.
3. On the ground, with a slack tether and soft floor, for ten seconds, then one minute.
4. Full torque and free operation, only after three clean trials at the previous level.

An independent monitor stops the robot on joint limit, attitude, temperature or stale observations at every gate.

## Pitfalls

- **Zero-error simulated state hides estimator failure.** Base velocity is perfect in simulation and poor in reality. Train with the real estimator's output or without that input.
- **Tuning gains on hardware until it works** makes the simulator wrong in a new way. Change the simulator to match, then retrain.
- **An actuator model fitted at one voltage and temperature** fails on a low battery. Log both.
- **Matching trajectories does not identify parameters uniquely.** Mass and friction trade off. Use motions that separate them, and check on motions that were not used for the fit.
- **Contact exploits**, such as vibrating feet that slide, show in simulated contact forces. Look at rendered video at slow speed before believing the reward.

## Verify

- Normalised tracking error between simulated and real responses is reported per joint, before and after, on held-out motions.
- An ablation shows what each change contributes; those without effect are removed.
- Success rate in simulation with randomisation predicts the rate on the robot within the confidence interval of at least 20 real trials.
- Repeating the test on a second robot of the same type passes. One robot can be overfitted too.

## References

- [Domain randomization for transferring networks](https://arxiv.org/abs/1703.06907)
- [Sim-to-real transfer with dynamics randomization](https://arxiv.org/abs/1710.06537)
- [Learning agile and dynamic motor skills for legged robots](https://arxiv.org/abs/1901.08652)
