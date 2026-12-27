---
name: build-fpga-soc-with-axi
description: Connect custom logic to a processor on an FPGA SoC over AXI, with correct handshakes, DMA, cache coherency and interrupts. Use when an AXI transfer hangs the CPU, DMA buffers contain stale data, register reads return a bus error, or streaming throughput is far below the theoretical figure. Not for general RTL style; see write-synthesizable-verilog.
license: MIT
metadata:
  subcategory: hardware
  technologies: fpga, axi, zynq, embedded linux
  stage: implement
  level: senior
  environment: fpga soc
  tools: vivado or quartus, axi protocol checker
  outputs: block design, register map, dma driver, throughput measurement
  related: write-synthesizable-verilog, close-fpga-timing, cross-clock-domains-safely, write-linux-kernel-modules
  version: '1.0'
  provenance: original
---

# Build an FPGA SoC with AXI

End state: software controls the block through a documented register map, bulk data moves by DMA at a measured fraction of the bus limit, and no software action can hang the interconnect.

## Workflow

1. **Choose the interface by traffic.** AXI4-Lite for registers, AXI4-Stream for continuous data, full AXI4 for addressed bursts. Do not move bulk data through AXI4-Lite: every word costs a full round trip.
2. **Write the register map as data** (SystemRDL or a table) and generate the RTL, C header and documentation from it. Hand-kept copies diverge.
3. **Implement the slave so it always responds.** Decode unknown addresses to `SLVERR` with a normal response. An unanswered transaction stalls the processor's load instruction, and a Linux system freezes with no log.
4. **Place an AXI protocol checker** on each new master and slave in simulation, and keep one in the first hardware build with an ILA.
5. **Bring up in order**: read a constant ID register, write and read a scratch register, single-word DMA, long DMA, then interrupts.
6. **Pick the memory port.** On Zynq, HP ports are fast but not cache-coherent; ACP and HPC ports are coherent. With a non-coherent port the driver flushes before the device reads and invalidates before the CPU reads.
7. **Use the kernel DMA API** (`dma_alloc_coherent`, or `dma_map_single` with sync calls) rather than `/dev/mem`. It handles the cache maintenance and IOMMU for you.

## Handshake rules that cause hangs

- A master must not wait for `READY` before asserting `VALID`. A slave may wait for `VALID`.
- `AW` and `W` are independent. A slave that waits for the address before accepting data deadlocks against a master doing the opposite. Accept both in either order.
- `B` is sent only after the last write data beat is accepted.
- A burst must not cross a 4 KB address boundary. INCR length is at most 256 beats, WRAP at most 16.
- `TLAST` marks the packet end. An AXI DMA receive channel in simple mode without it never completes, which looks like a missing interrupt.

## Pitfalls

- **Throughput near one tenth of expected** usually means one outstanding transaction. Bandwidth is roughly outstanding bytes divided by latency, so allow several outstanding bursts before widening the bus.
- Unaligned or small transfers waste beats. Align DMA buffers to the bus width and to the cache line, otherwise invalidating a buffer discards a neighbour's data.
- Reading a clear-on-read register from a debugger or `devmem` changes state. Prefer write-one-to-clear for status bits.
- Clock or power gating the programmable logic while software touches its registers hangs the bus just like a missing slave. Check the fabric clock and reset before debugging RTL.
- Writes are posted. After clearing an interrupt, read the register back before returning, or the handler fires twice.
- `volatile` does not order accesses to different devices. Use `readl` and `writel` or explicit barriers.

## Verify

- Simulation runs with random `READY` gaps on all five channels, and the checker reports no violation.
- Access an unmapped address from software. The result is an error, not a freeze.
- Transfer a counting pattern of 1 GB with the CPU cache under load and find zero mismatches.
- Compare measured MB/s with `clock x width`, and record the outstanding-transaction setting used.
- Reload the driver and reconfigure the logic 100 times without a stuck transfer.

## References

- [AMBA AXI protocol specification](https://developer.arm.com/documentation/ihi0022/latest)
- [Linux DMA API guide](https://docs.kernel.org/core-api/dma-api-howto.html)
- [AXI DMA product guide, PG021](https://docs.amd.com/r/en-US/pg021_axi_dma)
