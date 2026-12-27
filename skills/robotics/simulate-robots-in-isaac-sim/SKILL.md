---
name: simulate-robots-in-isaac-sim
description: Import, simulate and render robots in NVIDIA Isaac Sim with stable physics, ROS 2 bridging and correct GPU choice. Use when URDF imports collapse or jitter, when scripts written for omni.isaac.core or World break on 6.x, when the ROS 2 bridge fails to load, or when a cloud A100 or H100 cannot render. Not for lightweight CPU simulation; see simulate-robots-in-gazebo.
license: MIT
metadata:
  subcategory: simulation
  technologies: isaac-sim, openusd, physx, newton, ros2, python
  stage: test
  level: senior
  environment: linux gpu
  tools: isaac sim, ros2 cli, nvidia-smi
  outputs: robot USD asset, standalone script, ROS 2 graph
  related: simulate-robots-in-gazebo, close-sim-to-real-gap, train-reinforcement-learning-agents, describe-robots-with-urdf
  version: '1.0'
  provenance: original
---

# Simulate robots in Isaac Sim

End state: a versioned USD robot that stands and tracks joints, driven by a headless script, with ROS 2 topics visible from outside.

## Check the machine first

- **RT cores are mandatory.** A100 and H100 have none and are unsupported, whatever their memory size. Documentation for 6.3 lists an RTX 4080 with 16 GB as the minimum.
- Version 6.3 runs on Ubuntu 24.04, 26.04 and Windows 11. Ubuntu 22.04 and the ROS 2 Humble backend were dropped, so a Humble robot stays on an older release or moves to Jazzy.
- Compare the driver with the tested version on the requirements page before debugging a crash at start-up.

## Workflow

1. **Pin the release** and look up its migration page. Extensions were renamed from `omni.isaac.*` to `isaacsim.*` in 4.5. In 6.0, `isaacsim.core.api`, `.prims` and `.utils` were deprecated in favour of `isaacsim.core.experimental.*`. `World`, `Scene` and `BaseTask` have no single replacement; stepping belongs to `SimulationManager` and drawing to `RenderingManager`.
2. **Create the app before any other import.** `omni`, `pxr` and `isaacsim.core` modules do not exist until it runs:

   ```python
   from isaacsim import SimulationApp

   app = SimulationApp({"headless": True})

   from isaacsim.core.simulation_manager import SimulationManager

   SimulationManager.set_physics_dt(1.0 / 200.0)
   # open the stage, then step physics and render at separate rates
   app.close()
   ```

3. **Import the URDF** with `URDFImporter` and `URDFImporterConfig` from `isaacsim.asset.importer.urdf`. Set `fix_base` explicitly: `None` keeps what the source says, so an arm may fall over. Set `usd_path` too, so that the generated asset goes to a versioned location.
4. **Tune joint drives per joint.** Stiffness and damping in USD angular drives are per *degree*, so a value computed per radian is about 57 times too strong. Begin from real motor bandwidth and effort limits.
5. **Simplify collision** to primitives, then convex hulls. Use cylinders or spheres for wheels, and disable self-collision between neighbours.
6. **Bridge ROS 2** through `isaacsim.ros2.bridge`. Isaac Sim's Python is 3.12. Jazzy on Ubuntu 24.04 matches and can be sourced; Lyrical on Ubuntu 26.04 uses 3.14 and must *not* be sourced in the simulator's terminal, where the bundled libraries serve instead. Use the same `RMW_IMPLEMENTATION` and `ROS_DOMAIN_ID` outside.
7. **Choose the engine.** PhysX is the default. Newton is selectable with `SimulationManager.switch_physics_engine("newton")`, is marked experimental, and does not support closed kinematic loops.

## Pitfalls

- **Old quaternion helpers changed input order.** Euler functions in the experimental API take roll, pitch, yaw. Code that passed yaw first yields a wrong rotation without an error.
- **Editing drive targets in USD during play does nothing under Newton**; use the tensor API.
- **Physics rate and render rate are independent.** Reading a camera every physics step returns repeated frames.
- **A bridge that loads without data** usually has the timeline stopped, or a middleware mismatch.
- **First start compiles shaders for minutes.** Keep the cache in a volume in containers, or CI appears to hang.
- **Assets stream from the internet by default.** Mirror them for reproducible or offline work.

## Verify

- With drives holding the home pose, joints stay within 0.5 degrees for 10 simulated seconds, at the chosen step and at half of it.
- `ros2 topic hz /clock` from a second terminal or host shows a steady rate, and its time advances with the simulation.
- Look at a rendered frame from each camera. Successful capture does not mean correct exposure, pose or scale.
- `nvidia-smi` during the longest scenario stays below 90 percent of memory.
- A joint step response is saved next to that of the real robot, once those data exist, before the model is used for conclusions.

## References

- [Isaac Sim ROS 2 installation](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/install_ros.html)
- [Isaac Sim requirements](https://docs.isaacsim.omniverse.nvidia.com/latest/installation/requirements.html)
- [Core API migration in 6.0](https://docs.isaacsim.omniverse.nvidia.com/latest/migration_guides/isaac_sim_6_0/core_api_to_core_experimental.html)
- [Performance optimisation handbook](https://docs.isaacsim.omniverse.nvidia.com/latest/reference_material/sim_performance_optimization_handbook.html)
