---
name: use-kernel-bypass-networking
description: Move packet processing out of the kernel stack with DPDK, AF_XDP or a vendor library, after proving the kernel is the limit. Use when a service drops packets at millions per second, an AF_XDP socket silently runs in copy mode, DPDK finds no ports, or socket latency jitter breaks the budget. Not for tuning ordinary TCP; see tune-tcp-for-high-latency-links.
license: MIT
metadata:
  subcategory: low-latency
  technologies: dpdk, af_xdp, ebpf, linux
  stage: implement
  level: staff
  environment: linux with supported nic
  tools: dpdk, ethtool, perf
  outputs: bypass decision record, packet loop, throughput and latency report
  related: build-low-latency-trading-path, synchronize-clocks-with-ptp, build-event-loops-with-epoll-and-kqueue, optimize-for-numa, tune-linux-kernel-parameters
  version: '1.0'
  provenance: original
---

# Use kernel bypass networking

End state: line rate, or the required packet rate, on a counted number of cores with zero unexplained drops, and operations staff who can still observe the interface.

## Prove the need first

Try these within a day: `recvmmsg`, UDP GRO, more receive queues with one thread pinned per queue, larger rings (`ethtool -G`), and busy polling. Compute the budget: at 10 Gb/s with 64-byte frames, 14.88 million packets arrive per second, or 67 ns each. If your packets average 800 bytes, the kernel may be sufficient.

## Decisions

| Option | Choose when | Give up |
|---|---|---|
| XDP program | Drop, count, redirect or load balance early | Complex state; verifier limits |
| AF_XDP | User-space processing while the kernel keeps the interface | A little speed; driver support varies |
| DPDK | Highest rates, complete control of the NIC | Kernel tools, sockets, and whole cores spent on polling |
| Vendor library (Onload, VMA) | Existing socket application, supported NIC | Portability |

Do not bypass for TCP unless you adopt a user-space TCP stack. Writing one is a separate project.

## Workflow

### AF_XDP

1. Steer the flows to a queue: `ethtool -N DEV flow-type udp4 dst-port PORT action QUEUE`. A socket is bound to one queue and sees nothing that arrives on others.
2. **Bind with `XDP_ZEROCOPY`** so that failure is explicit. With no flag, the kernel quietly falls back to copy mode.
3. Keep the FILL ring stocked. An empty fill ring drops packets even when the consumer is idle.
4. Set `XDP_USE_NEED_WAKEUP` and call `poll` or `sendto` only when the flag asks.
5. Read `XDP_STATISTICS` for the drop reason.

### DPDK

1. Enable the IOMMU, reserve huge pages on the NIC's NUMA node, and bind the port with `dpdk-devbind.py -b vfio-pci PCI_ADDRESS`. **The interface disappears from Linux at that moment.** Never bind the port that carries your SSH session. Some drivers, such as mlx5, stay bound to the kernel driver.
2. Create the mempool on the same NUMA node, and one queue pair per core.
3. Process in bursts of 32, prefetching the next packets.
4. Free every mbuf on every path. A leak appears minutes later as receive failure with `rx_nombuf` rising.

## Pitfalls

- "No Ethernet ports" from DPDK usually means wrong binding, missing huge pages, or a poll-mode driver not linked in.
- A polling core shows 100 percent CPU at zero load. Alert on empty-poll ratio, not on CPU.
- Firewall rules, `tcpdump` and interface counters no longer see the traffic. Provide a capture and statistics path before going live.
- RSS splits a flow's two directions among different cores unless the hash key is symmetric.
- IP fragments lack ports, so they hash elsewhere.
- You now own ARP, ICMP and VLAN handling. A silent host stops receiving once the switch or neighbour entry expires.

## Verify

- Generate load from a second machine with TRex or pktgen at the smallest frame size, and record packets per second per core with zero loss for 10 minutes.
- Generator sent equals application received plus counted drops. No packet is unaccounted for.
- Latency percentiles at 50 and 90 percent of maximum load.
- Kill the process and confirm the documented recovery, including returning the NIC to the kernel driver.

## References

- [AF_XDP kernel documentation](https://docs.kernel.org/networking/af_xdp.html)
- [DPDK Linux drivers and vfio-pci](https://doc.dpdk.org/guides/linux_gsg/linux_drivers.html)
- [XDP tutorial](https://github.com/xdp-project/xdp-tutorial)
