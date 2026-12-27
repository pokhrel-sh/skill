---
name: write-linux-kernel-modules
description: Write, build, sign and maintain out-of-tree Linux kernel modules with Kbuild, correct init/exit unwinding and safe unload across kernel versions. Use when insmod says "Invalid module format", "Unknown symbol" or "Key was rejected by service", a module stops compiling after a kernel upgrade, or rmmod causes an oops. Not for the device-node interface; see write-linux-character-drivers.
license: MIT
metadata:
  subcategory: linux
  technologies: linux, c, kbuild, dkms
  stage: implement
  level: senior
  environment: linux kernel 6.x-7.x
  tools: make, modinfo, kmod, virtme-ng, sparse
  outputs: module source, Kbuild file, signing setup, load/unload stress test
  related: write-linux-character-drivers, debug-linux-kernel-panics, trace-kernel-with-ftrace-and-perf, emulate-hardware-with-qemu
  version: '1.0'
  provenance: original
---

# Write Linux kernel modules

End state: the module builds warning-free against each supported kernel, loads where Secure Boot is on, and can be unloaded under load without a use-after-free.

## Discover

- `uname -r`, and whether `/lib/modules/$(uname -r)/build` exists and matches. Kernels upgraded without a reboot are the usual mismatch.
- `mokutil --sb-state` and `cat /sys/kernel/security/lockdown`. With either active, unsigned modules are refused.
- Whether the job needs a module at all. eBPF, UIO, VFIO, FUSE and configfs/USB gadget interfaces cover many cases without kernel code.

## Workflow

1. **Write a Kbuild file**, not a normal Makefile. Use `ccflags-y`; the old `EXTRA_CFLAGS` is no longer honoured on current kernels.

   ```make
   obj-m := demo.o
   demo-y := main.o ring.o
   ccflags-y := -DDEBUG
   ```

2. **Build in the kernel's tree**: `make -C /lib/modules/$(uname -r)/build M=$PWD W=1 modules`. Add `C=1` for sparse, which catches missing `__user` annotations.
3. **Unwind init in exact reverse order** with goto labels, or use `devm_` helpers when there is a `struct device`. If init fails, the exit function is *not* called.
4. **Make the device visible last.** User space and other CPUs can call in the moment registration returns, before the rest of init has run.
5. **Tear down in this order at exit**: unregister entry points, stop timers with `timer_shutdown_sync()`, cancel work with `cancel_work_sync()`, call `rcu_barrier()` if you used `call_rcu()`, then free memory.
6. **Sign** with the kernel's `scripts/sign-file sha256 KEY.priv KEY.der demo.ko` and enrol the key with `mokutil --import`. DKMS rebuilds and signs automatically once a key is configured.

## Decisions

Version drift to handle with `LINUX_VERSION_CODE`, or a compatibility header:

| Change | Since |
|---|---|
| `class_create()` takes only the name | 6.4 |
| `.llseek = no_llseek` no longer exists; drop the line | 6.12 |
| `MODULE_IMPORT_NS("NAME")` needs a string literal | 6.13 |
| `del_timer*()` removed in favour of `timer_delete*()` | 6.15 |
| `from_timer()` renamed `timer_container_of()` | 6.16 |

Test for the feature when a distribution backports: RHEL kernels report an old version with new APIs.

## Pitfalls

- **`Invalid module format` hides the reason.** `dmesg` shows the `vermagic` or symbol-version mismatch. `insmod --force` turns a clean refusal into memory corruption.
- **`Unknown symbol` for an existing function** usually means `EXPORT_SYMBOL_GPL` with a non-GPL `MODULE_LICENSE`, or a dependency not loaded because `insmod` does not resolve them. Use `modprobe`.
- **Sleeping in atomic context**: `GFP_KERNEL`, `mutex_lock` or `copy_from_user` under a spinlock works in testing and deadlocks later. Enable `CONFIG_DEBUG_ATOMIC_SLEEP`.
- **`printk` of pointers** with `%p` prints a hash. Comparing it with an address from an oops wastes hours.

## Verify

- Develop inside a throwaway VM: `vng --build` then `vng` in a kernel tree boots the result on top of your current root filesystem.
- Run with `CONFIG_KASAN`, `CONFIG_PROVE_LOCKING` and `CONFIG_DEBUG_ATOMIC_SLEEP` enabled. `dmesg` must stay clean apart from the out-of-tree taint line.
- Loop `modprobe demo; modprobe -r demo` a thousand times while a client hammers the interface.
- Fail each allocation in init in turn with fault injection (`failslab`); every path unloads cleanly and `kmemleak` reports nothing.

## References

- [Building external modules](https://docs.kernel.org/kbuild/modules.html)
- [Kernel module signing](https://docs.kernel.org/admin-guide/module-signing.html)
- [Symbol namespaces](https://docs.kernel.org/core-api/symbol-namespaces.html)
- [Deprecated interfaces](https://docs.kernel.org/process/deprecated.html)
