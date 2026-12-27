---
name: analyze-ros-bags
description: Record, inspect, repair and query rosbag2 files so a field failure can be reproduced and measured. Use when a bag has gaps or missing topics, when replay behaves differently from the robot, when a recording is corrupt after a power cut, or when turning bags into regression tests or dataframes. Handles MCAP and SQLite storage.
license: MIT
metadata:
  subcategory: ros
  technologies: ros2, rosbag2, mcap, python
  stage: debug
  level: mid
  environment: linux
  tools: ros2 bag, mcap cli, rosbags
  outputs: recording profile, bag health report, extracted dataset
  related: configure-ros-2-qos-and-dds, validate-robot-sensor-fusion, manage-robot-transforms-with-tf2, build-robot-perception-pipelines
  version: '1.0'
  provenance: original
---

# Analyze ROS bags

End state: you know whether the bag is complete before drawing conclusions from it, and the failing interval replays the same way each time.

## Workflow

1. **Check integrity first.** `ros2 bag info BAG` for counts, duration and storage type. For MCAP, `mcap doctor FILE` finds a truncated or unindexed file, and `mcap recover IN -o OUT` salvages what was flushed before power loss. If only `metadata.yaml` is missing, `ros2 bag reindex BAG`. Work on a copy.
2. **Look for gaps per topic**, using header stamps as well as receive times:

   ```python
   from pathlib import Path
   from rosbags.highlevel import AnyReader
   from rosbags.typesys import Stores, get_typestore

   def gaps(bag, topic, factor=3.0):
       store = get_typestore(Stores.ROS2_JAZZY)
       with AnyReader([Path(bag)], default_typestore=store) as r:
           conns = [c for c in r.connections if c.topic == topic]
           stamps = [t for _, t, _ in r.messages(connections=conns)]
       dts = [(b - a) / 1e9 for a, b in zip(stamps, stamps[1:])]
       nominal = sorted(dts)[len(dts) // 2]
       return [(stamps[i], d) for i, d in enumerate(dts) if d > factor * nominal]
   ```

3. **Separate recording loss from robot loss.** If every topic pauses together, the disk or CPU stalled. If one does, look at its publisher or QoS. Lyrical publishes counts on `events/rosbag2_messages_lost`; record that topic too.
4. **Replay with simulated time**: `ros2 bag play BAG --clock 200 --start-paused`, with `use_sim_time:=true` on every node under test. Remap or exclude the outputs those nodes should regenerate, otherwise recorded and new values interleave on one topic.
5. **Cut the interesting window** into its own bag with `ros2 bag convert` and an output-options YAML, and commit that small file as a regression fixture.

## Recording that is worth analysing

- **MCAP is the default storage** since Iron. Use `--storage-preset-profile fastwrite` when the CPU is tight and compress afterwards.
- Split with `-b BYTES` or `-d SECONDS`, so that a crash loses one segment. Lyrical adds `--max-bag-files` for a ring buffer on disk.
- For rare faults use `--snapshot-mode` with a bounded cache and trigger `/rosbag2_recorder/snapshot` when the fault fires. The cache is double-buffered, so plan for twice `--max-cache-size` in RAM.
- Always include `/tf`, `/tf_static`, `/rosout`, `/diagnostics`, `/parameter_events` and the commanded topics, not only sensors.

## Pitfalls

- **After a split, later files lack `/tf_static` and the map**, since those were published once. Newer rosbag2 has `--repeat-all-transient-local`; check `ros2 bag record --help` for it, or keep the first segment with every cut.
- **Playback reuses the recorded QoS.** A node that requests something stricter gets nothing; supply `--qos-profile-overrides-path`.
- **`--use-sim-time` while recording writes nothing until the first `/clock` message arrives**, which looks like a dead recorder.
- **Bag order is receive order.** Causality questions need header stamps, and those only compare across machines with synchronised clocks.
- **A replay is open loop.** The recorded robot does not react to new commands, so controllers cannot be judged this way; use a simulator for that.

## Verify

- Message count divided by duration is within a few percent of the nominal rate for every critical topic.
- Two replays of the same window through a deterministic node give identical outputs; if not, note the source of nondeterminism before using the bag as a test.
- The reproduction shows the original symptom at the same header stamp.
- Command topics are remapped away from real drivers during replay: `ros2 topic info /cmd_vel --verbose` lists no hardware subscriber. Do this on a machine that is off the robot's network.

## References

- [rosbag2 README](https://github.com/ros2/rosbag2/blob/rolling/README.md)
- [MCAP command line tool](https://mcap.dev/guides/cli)
- [Overriding QoS for recording and playback](https://docs.ros.org/en/jazzy/How-To-Guides/Overriding-QoS-Policies-For-Recording-And-Playback.html)
