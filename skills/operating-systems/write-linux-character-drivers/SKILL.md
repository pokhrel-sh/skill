---
name: write-linux-character-drivers
description: Expose a device or kernel service through a /dev node with correct read, write, poll, ioctl and mmap semantics and safe hot-unplug. Use when a driver hangs on O_NONBLOCK, returns wrong ioctl results for 32-bit programs, oopses when the device is unplugged with the file open, or needs mmap of a buffer. Not for module build or signing; see write-linux-kernel-modules.
license: MIT
metadata:
  subcategory: linux
  technologies: linux, c, udev
  stage: implement
  level: senior
  environment: linux kernel 6.x-7.x
  tools: make, sparse, udevadm, strace
  outputs: character driver, uapi header, udev rule, user-space test
  related: write-linux-kernel-modules, implement-system-call-interface, build-event-loops-with-epoll-and-kqueue, build-shared-memory-ring-buffers, emulate-hardware-with-qemu
  version: '1.0'
  provenance: original
---

# Write Linux character drivers

End state: a `/dev` node that behaves like any other file under `select`, signals, partial reads, 32-bit callers and surprise removal.

## Decisions

- **Use an existing subsystem if one fits**: IIO for sampled sensors, input, hwmon, LED, GPIO, V4L2, UIO for simple register access. They provide the user API, tooling and buffering that a private node must reinvent.
- **`miscdevice` for one node, `cdev` for many.** Misc needs a single `misc_register()`, creates the node and picks a minor. Go to `alloc_chrdev_region` plus `cdev_device_add` only for numbered instances.
- **ioctl or sysfs**: sysfs for one value per file that an administrator sets; ioctl for structured, per-open operations.

## Workflow

1. **Put the interface in a uapi header** with fixed-width types and `_IO`, `_IOR`, `_IOW`, `_IOWR`. Direction is seen from user space: `_IOR` means the program reads. Order fields so there is no implicit padding, which lets one layout serve 32-bit and 64-bit callers.
2. **Set `.owner = THIS_MODULE`** so an open file pins the module.
3. **Read**: return the bytes copied, `0` only at end of file, `-EAGAIN` for `O_NONBLOCK` with no data. After `wait_event_interruptible` returns non-zero, return `-ERESTARTSYS` so signals behave.
4. **Poll**: call `poll_wait()` *first*, then test the condition. Return `EPOLLHUP | EPOLLERR` once the device is gone. Every place that makes data available must wake the same queue.
5. **ioctl**: return `-ENOTTY` for unknown commands, and set `.compat_ioctl = compat_ptr_ioctl` when the structs are layout-identical. Without it, 32-bit programs get `ENOTTY` for everything.
6. **mmap**: check that `vma_pages(vma)` fits after `vm_pgoff`. Use `remap_pfn_range` for device memory, `dma_mmap_coherent` for coherent DMA buffers, and `vm_insert_page` or a fault handler for ordinary pages. Since 6.3 change flags with `vm_flags_set()`, because `vma->vm_flags` is read-only.
7. **Handle removal.** Allocate state per device with a `kref`; open takes a reference. On disconnect, mark the device dead under the lock, wake all waiters, unregister, and drop your reference. The last `release` frees the memory.

## Pitfalls

- **Misc open sets `file->private_data`** to the `miscdevice`, not to your struct. Use `container_of`; treating it as null or as your pointer corrupts memory.
- **`devm_kzalloc` for state reachable from open files** frees it at unbind while a process still holds the descriptor.
- **Copying a struct with holes** leaks kernel memory. `memset` it first; designated initialisers do not guarantee cleared padding.
- **Holding a spinlock across `copy_to_user`** can sleep. Copy to a bounce buffer, or use a mutex.
- **Default node mode is 0600 root.** Set `.mode` or ship a udev rule with a group; do not document `chmod 666`.
- **Unbounded length from user space** passed to `kmalloc` lets anyone trigger allocation warnings. Cap it, or use `memdup_user` with a limit.

## Verify

- `dd bs=1`, `dd bs=1M` and `cat` give the same data.
- Test the program under `timeout` and with `Ctrl-C` in a blocking read: it exits immediately.
- Build the test with `-m32` and run it against the 64-bit kernel.
- Hold the node open and `mmap`ed, then unbind through `/sys/bus/PLATFORM/drivers/NAME/unbind` and continue reading. Expect `ENODEV` and a clean KASAN log.
- Run syzkaller, or a small random ioctl fuzzer, with descriptions for your commands.
- `sparse` reports no address-space warnings.

## References

- [Linux ioctl based interfaces](https://docs.kernel.org/driver-api/ioctl.html)
- [Misc device API and driver model](https://docs.kernel.org/driver-api/misc_devices.html)
- [Botching up ioctls](https://docs.kernel.org/process/botching-up-ioctls.html)
