---
name: implement-page-tables-and-paging
description: Implement map, unmap, protect and page-fault handling for x86-64 or AArch64 kernels, including TLB invalidation and SMP shootdown. Use when a kernel page faults right after loading CR3, a stale mapping survives an unmap, read-only pages are writable from ring 0, or a fault reports a reserved-bit violation. Not for user-space RSS questions; see understand-virtual-memory-and-rss.
license: MIT
metadata:
  subcategory: kernel
  technologies: x86-64, aarch64, c, rust
  stage: implement
  level: senior
  environment: kernel
  tools: qemu monitor, gdb
  outputs: page table module, fault handler, shootdown protocol, mapping tests
  related: build-hobby-kernel-boot-path, implement-kernel-physical-allocator, understand-virtual-memory-and-rss, implement-system-call-interface
  version: '1.0'
  provenance: original
---

# Implement page tables and paging

End state: a typed `map/unmap/protect` interface where no CPU can use a translation after the call that removed it returns, and every fault is classified before it is handled.

## Workflow

1. **Decide how the kernel reaches physical frames.** A higher-half direct map (all RAM at a fixed offset) is the simplest to reason about. Recursive mapping saves nothing on 64-bit and only edits the active address space.
2. **Enable the enforcement bits first.** Set `EFER.NXE` before writing any entry with bit 63, otherwise the bit is reserved and each access faults with error-code bit 3 set. Set `CR0.WP`, or ring 0 silently writes through read-only entries and copy-on-write breaks for kernel writes.
3. **Build the new hierarchy completely before loading it.** It must already map the executing code, the current stack, the IDT, the GDT and the page tables' own access path. Missing the stack gives a double fault on the very next push.
4. **Make intermediate entries permissive.** Write and user permission is the AND of all levels; no-execute is the OR. A leaf marked user under a supervisor-only directory still faults.
5. **Unmap in a fixed order**: clear the entry, invalidate locally, send shootdown IPIs, wait for acknowledgement, and only then free the frame. Freeing earlier is a use-after-free that only shows under SMP load.
6. **Invalidate before freeing table pages too.** CPUs cache upper-level entries separately; `invlpg` drops those for the current PCID, but skipping it lets the walker read a recycled page as a table.
7. **Classify faults** from the error code: bit 0 present, 1 write, 2 user, 3 reserved, 4 instruction fetch. Look up the region first and treat the fault as fatal if none covers `CR2`.

## Decisions

- **Not-present to present** needs no flush on x86, since absent entries are not cached. Every other change does.
- **Full flush or per page**: start with `invlpg` up to a few dozen pages and reload `CR3` beyond that, then measure. Linux exposes its own cut-over as `tlb_single_page_flush_ceiling` (default 33).
- **Global pages** survive a `CR3` write. Toggle `CR4.PGE` or use `invlpg` when changing kernel mappings.
- **AArch64** forbids replacing a live translation with a different one directly. Use break-before-make: write invalid, `DSB ISHST`, `TLBI`, `DSB ISH`, write the new entry, `DSB`, `ISB`.

## Pitfalls

- **PAT moves.** Bit 7 is PAT in a 4 KiB entry but Page Size in a 2 MiB one, where PAT sits at bit 12. Copying flags while splitting a huge page changes the cache type or creates a bogus huge mapping.
- **Shootdown deadlock.** Waiting for an acknowledgement with interrupts off while another CPU does the same hangs both. Keep servicing incoming requests while spinning.
- **Losing dirty state.** The CPU sets the dirty bit concurrently, so read-modify-write of a live entry must be an atomic exchange.
- **A non-canonical address raises #GP, not #PF**, so `CR2` is stale and misleading.

## Verify

- In the QEMU monitor, `info mem` prints merged ranges with permissions and `info tlb` prints each mapping. No range should be both `u` and unexpected, and none writable and executable.
- Write through a pointer on CPU 1 in a loop while CPU 0 unmaps it. CPU 1 must fault, and a poisoned frame must never change afterwards.
- Map, unmap and count frames: the allocator total returns to its starting value, including table pages.
- Repeat with `-smp 4` under both TCG and KVM; KVM on real hardware exposes stale entries that emulation hides.

## References

- [Intel SDM, volume 3, paging chapter](https://www.intel.com/content/www/us/en/developer/articles/technical/intel-sdm.html)
- [Linux x86 TLB flushing notes](https://docs.kernel.org/arch/x86/tlb.html)
- [Arm learn the architecture: AArch64 memory management](https://developer.arm.com/documentation/101811/latest/)
