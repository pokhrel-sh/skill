---
name: configure-ros-2-qos-and-dds
description: Choose ROS 2 QoS profiles, discovery scope and middleware settings so that topics connect and large messages survive the network. Use when ros2 topic list shows a topic but echo prints nothing, on "requesting incompatible QoS" warnings, when point clouds or images stall over Wi-Fi, or when robots on one LAN see each other's nodes. Not for clock sync between machines; see synchronize-clocks-with-ptp.
license: MIT
metadata:
  subcategory: ros
  technologies: ros2, dds, zenoh, fast-dds, cyclonedds
  stage: debug
  level: mid
  environment: linux
  tools: ros2 cli, sysctl, tcpdump
  outputs: QoS table per topic, middleware configuration, network settings
  related: structure-ros-2-packages-and-nodes, analyze-ros-bags, build-robot-perception-pipelines, synchronize-clocks-with-ptp
  version: '1.0'
  provenance: original
---

# Configure ROS 2 QoS and DDS

End state: each topic has a written profile with a reason, every subscriber matches its publisher, and discovery reaches exactly the machines it should.

## Workflow

1. **Read both ends before changing anything**: `ros2 topic info /TOPIC --verbose` prints the profile of every endpoint. On Lyrical, `ros2 service info --verbose` does the same for services.
2. **Apply the request-versus-offered rule.** The subscriber's request may not be stricter than the publisher's offer:

   | Publisher offers | Subscriber requests | Connects |
   |---|---|---|
   | best effort | reliable | no |
   | reliable | best effort | yes |
   | volatile | transient local | no |
   | transient local | volatile | yes, but without the stored sample |
   | default deadline | any finite deadline | no |

3. **Pick by data meaning.** Sensor streams: best effort, keep last 5. Commands: reliable, depth 1, plus a lifespan so stale ones expire. Maps, `robot_description` and static transforms: reliable and transient local, depth 1.
4. **Scope discovery.** Set `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` for development and `ROS_STATIC_PEERS` (semicolon-separated) for machines that must be reached. `ROS_LOCALHOST_ONLY` has been deprecated since Iron. Use a distinct `ROS_DOMAIN_ID` per robot; 0 to 101 avoids Linux ephemeral ports.
5. **Pin one middleware** with `RMW_IMPLEMENTATION` in every shell, service unit and container. Mixing vendors sometimes half works, which is worse than failing.
6. **Fix large-message loss at the IP layer.** A 1 MB sample is hundreds of UDP fragments, and losing one discards the lot:

   ```bash
   sudo sysctl -w net.ipv4.ipfrag_time=3
   sudo sysctl -w net.ipv4.ipfrag_high_thresh=134217728
   sudo sysctl -w net.core.rmem_max=2147483647
   ```

   Cyclone DDS additionally needs `SocketReceiveBufferSize min="10MB"` in its XML, because raising the kernel maximum does not raise what it asks for. Record the previous values, and persist the new ones in `/etc/sysctl.d/` only after they prove useful.
7. **On lossy Wi-Fi, stop sending raw data.** Compress, crop or downsample on the robot, or evaluate `rmw_zenoh_cpp`, which is Tier 1 since Kilted and expects a running router (`ros2 run rmw_zenoh_cpp rmw_zenohd`).

## Pitfalls

- **A stall of about 30 seconds is not a node bug.** It is the default `ipfrag_time`: incomplete fragments fill the 256 KB reassembly buffer and block everything until they expire. Best effort does not cure it.
- **"Latched" needs both sides.** A volatile subscriber to a transient-local map connects without complaint and waits forever if it started late.
- **`ros2 topic hz` under-reports large messages.** The Python deserialiser is the bottleneck; confirm with a C++ subscriber or `ros2 topic bw` before blaming the publisher.
- **Arrays of custom structs serialise slowly.** Parallel arrays of primitives, or a packed byte array as in `PointCloud2`, avoid a stall inside `publish()`.
- **Multicast is often filtered** by guest Wi-Fi, VPNs and Docker bridge networks, so ping works and discovery does not.
- **QoS cannot be overridden from YAML unless the node opted in** with `QosOverridingOptions`; otherwise the parameters are ignored.

## Verify

- `ros2 multicast receive` on one host and `ros2 multicast send` on the other succeed, when you rely on multicast discovery.
- Start the map subscriber ten seconds after the publisher; it still receives the map.
- During a two-minute run at full rate, `nstat -az | grep -i ReasmFails` does not grow on the receiver.
- Every endpoint of every safety-relevant topic appears in the QoS table, and a test asserts the match with `rclcpp::qos_check_compatible` or its Python equivalent.
- Bring up a second robot on the same LAN; `ros2 node list` on the first does not change.

## References

- [About Quality of Service settings](https://docs.ros.org/en/jazzy/Concepts/Intermediate/About-Quality-of-Service-Settings.html)
- [DDS tuning information](https://docs.ros.org/en/jazzy/How-To-Guides/DDS-tuning.html)
- [Improved dynamic discovery](https://docs.ros.org/en/jazzy/Tutorials/Advanced/Improved-Dynamic-Discovery.html)
