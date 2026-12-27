---
name: synchronize-clocks-with-ptp
description: Synchronise Linux hosts to sub-microsecond accuracy with PTP, hardware timestamps, ptp4l and phc2sys, and prove the error bound. Use when event timestamps from different machines appear out of order, NTP offset is too large, ptp4l logs tx timestamp timeouts, a clock is exactly 37 seconds off, or a regulation requires traceable time. Not for logical ordering without clocks; see design-distributed-locks-with-fencing.
license: MIT
metadata:
  subcategory: low-latency
  technologies: ptp, linuxptp, linux
  stage: operate
  level: senior
  environment: linux servers and ptp-capable network
  tools: ptp4l, phc2sys, pmc, ethtool
  outputs: ptp configuration, offset monitoring, holdover and failure plan
  related: build-low-latency-trading-path, use-kernel-bypass-networking, handle-time-zones-and-calendars-correctly, investigate-intermittent-network-problems
  version: '1.0'
  provenance: original
---

# Synchronize clocks with PTP

End state: the system clock of each host stays within a stated bound of a traceable source, the bound is monitored independently, and loss of the source raises an alarm before the bound is exceeded.

## Choose the method

| Required error | Method |
|---|---|
| About 1 ms on a LAN | NTP with chrony |
| Tens of microseconds | chrony with hardware timestamping |
| Below 1 microsecond | PTP with hardware timestamps on hosts and boundary or transparent clocks in switches |

In cloud VMs, look for a provider's PTP hardware clock device before building anything. Multicast PTP generally does not work in virtual networks.

## Workflow

1. **Check the NIC**: `ethtool -T IFACE` must list `hardware-transmit`, `hardware-receive` and a PTP hardware clock index. Software stamping includes scheduler noise.
2. **Agree the profile with the network team**: domain number, transport (L2 or UDP), delay mechanism (E2E or P2P) and message rates. All must match along the path. `ptp4l` defaults to E2E.
3. **Prevent hosts from becoming the source.** Set `clientOnly 1`. Otherwise, when the grandmaster vanishes, the election promotes a random server and everyone follows it.
4. **Start `ptp4l`** to discipline the NIC clock, then `phc2sys` to carry it to the system clock:

   ```bash
   ptp4l -i "$IFACE" -s -m -f /etc/linuxptp/ptp4l.conf
   phc2sys -a -r -m
   ```

5. **Disable chrony or ntpd's control of the system clock**, or let chrony use the NIC clock as a reference instead of `phc2sys`. Two disciplining daemons fight, and the offset saws.
6. **Set the step policy.** `first_step_threshold` is 20 microseconds by default and applies only to the first update; `step_threshold` is 0, so later errors are slewed, which takes long for big offsets.
7. **Monitor** with `pmc -u -b 0 'GET TIME_STATUS_NP'` and `'GET CURRENT_DATA_SET'`, exporting offset, path delay, port state and grandmaster identity.

## Reading symptoms

- **Exactly 37 seconds off:** PTP distributes TAI, the system clock keeps UTC. The current offset was not taken from the grandmaster. `phc2sys -a` obtains it from `ptp4l`; a manual setup needs `-w` or an explicit `-O`.
- `timed out while polling for tx timestamp`: raise `tx_timestamp_timeout` from its default of 10 ms, then suspect the driver.
- State stuck in `LISTENING`: wrong domain, blocked multicast (224.0.1.129, UDP 319 and 320), or IGMP snooping without a querier.
- Constant offset of hundreds of nanoseconds that never averages out: asymmetric paths. PTP assumes equal delay both ways and cannot detect otherwise.
- Offset grows with traffic: a switch in the path does not support PTP.

## Pitfalls

- **The offset reported by `ptp4l` is its own estimate.** It cannot reveal asymmetry or a wrong grandmaster.
- Link aggregation can send requests and replies over different cables.
- Leap seconds: decide between step and smear, and never mix smeared and unsmeared sources.
- An unprotected PTP domain trusts any announcement. Restrict it by VLAN and switch filtering.

## Verify

- Compare pulse-per-second outputs of two hosts on an oscilloscope, or timestamp the same packet at two hosts through a tap.
- Disconnect the grandmaster's antenna, then the grandmaster. Clients switch to the backup, or alarm within the holdover time computed from oscillator drift.
- Run at full network load for a day and report the 99.9th percentile and maximum offset.
- For regulated trading in the EU, keep evidence of traceability to UTC. Delegated Regulation (EU) 2025/1155 replaced 2017/574 (RTS 25), and its clock provisions apply from 2 March 2026; confirm the accuracy class with compliance.

## References

- [ptp4l manual](https://linuxptp.nwtime.org/documentation/ptp4l/)
- [phc2sys manual](https://linuxptp.nwtime.org/documentation/phc2sys/)
- [Linux timestamping documentation](https://docs.kernel.org/networking/timestamping.html)
- [Commission Delegated Regulation (EU) 2025/1155](https://eur-lex.europa.eu/eli/reg_del/2025/1155/oj)
