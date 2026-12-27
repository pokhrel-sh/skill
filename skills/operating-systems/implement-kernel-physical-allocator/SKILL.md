---
name: implement-kernel-physical-allocator
description: Build a physical frame allocator from a firmware memory map, going from an early bump allocator to a buddy or bitmap design with zones and per-CPU caches. Use when a kernel corrupts itself after allocating frames, cannot find contiguous DMA memory, or loses the framebuffer, ACPI tables or its own page tables. Not for user-space heaps; see build-arena-and-pool-allocators.
license: MIT
metadata:
  subcategory: kernel
  technologies: c, rust, x86-64, aarch64
  stage: implement
  level: senior
  environment: kernel
  tools: qemu, host unit tests, addresssanitizer
  outputs: frame allocator, memory map parser, stress test
  related: implement-page-tables-and-paging, build-hobby-kernel-boot-path, build-arena-and-pool-allocators, optimize-for-numa
  version: '1.0'
  provenance: original
---

# Implement a kernel physical allocator

End state: every usable frame has exactly one owner, contiguous blocks can be obtained when needed, and double frees are caught at the call that commits them.

## Workflow

1. **Normalise the memory map.** Firmware entries can be unsorted, overlapping and not page-aligned. Sort them, let the most restrictive type win on overlap, then round usable ranges inwards and reserved ranges outwards.
2. **Subtract what the map does not mention**: the kernel image, initrd, boot modules and the metadata you are about to create. Keep frame 0 reserved so that zero can mean "no frame", and keep the low 1 MiB back if you will start other CPUs, because the startup IPI needs a page there.
3. **Run a bump allocator first.** Its only customers are the frame metadata array and the page tables that map it. Record its high-water mark and hand the remainder to the real allocator once, with no way back.
4. **Create per-frame metadata**: state, order, reference count, list links. At 64 bytes per 4 KiB frame that is about 1.6% of RAM. Size it by the highest usable address, not by the total; a machine with 4 GiB can have a hole that puts RAM above 4 GiB.
5. **Implement the buddy core.** The buddy of a block is `pfn ^ (1 << order)`. Merge only when the buddy is free, has the *same order*, and lies in the same zone and inside the section you initialised.
6. **Split by constraint**: a zone below 4 GiB for 32-bit DMA devices, and one above. Fall back downwards from general to DMA memory, never the reverse, and keep a reserve in the low zone.
7. **Add per-CPU caches of order-0 frames** only after profiling shows lock contention. Refill and drain in batches.

## Decisions

| Design | Choose when | Cost |
|---|---|---|
| Free list of single frames | You never need contiguity | O(1), cannot serve huge pages or DMA buffers |
| Bitmap | Early boot, small RAM, simple debugging | Linear search; keep a next-fit hint |
| Buddy | Huge pages, DMA, long uptime | Internal waste from power-of-two rounding |

## Pitfalls

- **Reclaiming "bootloader reclaimable" memory too early.** It commonly still holds the active page tables, the stack you are on, the GDT and the response structures you are parsing. Switch away from all four first.
- **Links stored inside free frames** need every frame mapped, and a stray write into free memory then corrupts the allocator rather than the culprit. Links in metadata avoid both.
- **Allocation from an interrupt handler** deadlocks on a lock the interrupted code holds. Disable interrupts while holding it, not just preemption.
- **Checking only "is the buddy free"** merges an order-0 block with the head of a free order-3 block. The same frames then sit on two lists and get two owners.
- **ACPI reclaimable and ACPI NVS differ.** The first may be reused after parsing the tables; NVS must stay untouched or suspend breaks.

## Verify

- Compile the allocator for the host behind a fake memory map and run it under AddressSanitizer with a randomised allocate/free trace against a simple set-based model.
- After freeing everything, the free lists equal their initial state, meaning full coalescing rather than an equal byte count.
- Fill freed frames with a pattern and check it at allocation. A mismatch prints the frame number and last owner.
- Boot under QEMU with `-m 64M`, `-m 3G` and `-m 5G`, on both SeaBIOS and OVMF, and print the parsed ranges each time. The 5 GiB case splits RAM around the PCI hole.
- Exhaust memory on purpose: the caller sees a null result, not a hang.

## References

- [UEFI memory types and GetMemoryMap](https://uefi.org/specs/UEFI/2.10/07_Services_Boot_Services.html)
- [Linux physical memory model](https://docs.kernel.org/mm/physical_memory.html)
- [Linux boot-time memory management (memblock)](https://docs.kernel.org/core-api/boot-time-mm.html)
