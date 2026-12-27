---
name: optimize-applications-for-limited-hardware
description: Make software usable on low-memory, slow-CPU or slow-storage machines such as single-board computers, kiosks, old laptops and small VMs. Use when an app is fine on developer machines but swaps, stutters or overheats on the target, when a Raspberry Pi gets slower over time, when SD cards wear out, or when setting minimum requirements. Not for microcontrollers; see fit-firmware-in-constrained-memory.
license: MIT
metadata:
  subcategory: startup
  technologies: linux, arm, systemd, zram
  stage: optimize
  level: mid
  environment: linux, embedded
  tools: systemd-run, vmstat, vcgencmd
  outputs: target device profile, resource limits, degraded mode, before and after on device
  related: reduce-memory-footprint, reduce-electron-memory-and-startup, fit-firmware-in-constrained-memory, reduce-server-startup-time, diagnose-disk-io-bottlenecks
  version: '1.0'
  provenance: original
---

# Optimize applications for limited hardware

Pick the weakest device you promise to support, put one on your desk, and treat its numbers as the only ones that count.

## Baseline

On the device, after 60 minutes of the main scenario rather than one, record: time to usable, the slowest common interaction at p95, peak memory, major page faults, CPU frequency, temperature and bytes written per hour.

```bash
vmstat 5 12                                   # si/so above zero: swapping
cat /proc/pressure/memory
cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq
vcgencmd get_throttled                        # Raspberry Pi
```

On the Pi, `0x0` is healthy. Bit 0 means under-voltage now and bit 2 throttled now; bits 16 and 18 say the same happened since boot.

## Find the limiter

| Evidence | Limiter | First move |
|---|---|---|
| Swap activity, high memory pressure | RAM | Load less; one process instead of several |
| Frequency drops after minutes | Heat or power supply | Spread work out, better supply or heatsink |
| CPU idle, stalls on writes | SD card or eMMC | Fewer syncs, write to RAM first |
| One core full, others idle | Single thread | Move decoding or parsing off the main thread |
| Smooth until a full-screen effect | GPU fill rate or memory bandwidth | Lower resolution, fewer blended layers |

"Slower after an hour" is generally heat, a leak or a filled write cache. The table separates them.

## Workflow

1. **Simulate limits for daily work**, so regressions show before device testing:

   ```bash
   systemd-run --user --scope -p MemoryMax=700M -p MemorySwapMax=0 -p CPUQuota=60% ./app
   ```

   This reproduces shortage, not a slower architecture: caches, memory bandwidth and storage remain those of your machine.
2. **Remove before optimising.** Unused services, a full desktop session, a second browser process, debug logging and background indexers often return more memory than any code change.
3. **Set hard bounds**: cache sizes, worker counts and image resolutions derived from total RAM at start-up instead of constants chosen on a workstation.
4. **Design a degraded mode**: smaller previews, lower frame rate, fewer animations, work on demand. Switch on measured memory or frame time, not on model name.
5. **Protect flash storage.** Batch writes, keep logs in RAM with a size limit (`Storage=volatile` in journald), and mount with `noatime`. Database syncs on each small change are both the slowest and the most wearing pattern.
6. **Use compressed RAM swap (zram)** in place of swap on an SD card.
7. **Build for the CPU**: enable NEON on ARM, check that crypto and codec libraries use hardware paths, and compile elsewhere.

## Pitfalls

- **Unified memory**: the GPU's share comes out of the same RAM. A 1 GB board may offer noticeably less to applications.
- **32-bit against 64-bit user space**: 32-bit saves memory on pointer-heavy programs; 64-bit has faster crypto and arithmetic. Measure with your workload.
- **Cheap SD cards** differ by an order of magnitude in random writes. Specify the model you validated.
- **OOM killer choices**: without `OOMScoreAdjust` the display server may be killed instead of your cache process.

## Verify

- The same 60-minute scenario on the device, before and after, with all baseline columns.
- An overnight run at the highest expected room temperature, inside the real enclosure.
- Cut power 20 times during writes. The application starts and data is intact each time.
- Documented minimum requirements equal a configuration that passed, not an estimate.

## References

- [systemd: resource control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html)
- [Raspberry Pi: vcgencmd get_throttled](https://www.raspberrypi.com/documentation/computers/os.html#get_throttled)
- [Linux: zram](https://docs.kernel.org/admin-guide/blockdev/zram.html)
