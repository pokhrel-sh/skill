---
name: design-security-boundaries-and-sandboxing
description: Choose and build an isolation boundary for untrusted code, plugins, document converters or media parsers, from process sandboxes to gVisor, microVMs and separate accounts. Use when customers can run scripts, an LLM executes generated code, ImageMagick or a PDF renderer handles uploads, or someone proposes Node vm or a Python exec allowlist as the sandbox. Not for tuning ordinary containers; see harden-container-runtime.
license: MIT
metadata:
  subcategory: design
  technologies: linux, gvisor, firecracker, webassembly
  stage: design
  level: senior
  environment: linux, cloud
  tools: bubblewrap, runsc
  outputs: isolation decision record, sandbox profile, broker interface, escape-impact statement
  related: harden-container-runtime, threat-model-with-stride, prevent-ssrf, secure-file-uploads, prevent-privilege-escalation-paths
  version: '1.0'
  provenance: original
---

# Design security boundaries and sandboxing

End state: you can state in one sentence what an attacker holds after fully controlling the sandboxed code, and that answer is boring.

## Workflow

1. **Assume the code inside wins.** List what is reachable from its position: filesystem, environment variables, metadata endpoint, internal DNS, shared kernel, neighbours' data. The design removes items from that list.
2. **Split broker from worker.** The broker holds credentials, fetches input, starts the worker and validates its output. The worker receives bytes and returns bytes, with no tokens and no database connection.
3. **Pick the weakest boundary that is honest for the threat** (table below).
4. **Deny egress entirely by default.** If packages or APIs are needed, route through an allowlisting proxy owned by the broker.
5. **Cap CPU time, wall time, memory, process count, output size and disk.** Fork bombs and 40 GB stdout streams are more common than kernel exploits.
6. **Use each sandbox once** when tenants differ. Reuse only within one tenant and session.
7. **Treat returned data as hostile**: size-check, parse with a strict schema, never deserialize native objects.

A process sandbox for a trusted binary fed untrusted files:

```bash
bwrap --unshare-all --die-with-parent --new-session \
  --ro-bind /usr /usr --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
  --proc /proc --dev /dev --tmpfs /tmp \
  --ro-bind "$INPUT" /in --bind "$OUTDIR" /out \
  /usr/bin/pdftoppm -png /in /out/page
```

`--unshare-all` removes the network too; `--new-session` blocks injecting keystrokes into the controlling terminal.

## Decisions

| Situation | Boundary |
|---|---|
| Your parser, hostile files | Separate process, seccomp, no network, unprivileged user |
| Plugins with a narrow interface | WebAssembly runtime with explicitly granted host functions |
| Arbitrary code, moderate density needed | gVisor or an equivalent user-space kernel |
| Arbitrary code from competing tenants | MicroVM or dedicated VM per tenant |
| Compromise would expose regulated data | Separate cloud account in addition to the above |

A plain container shares the host kernel, so for hostile native code it is packaging, not a boundary.

## Pitfalls

- **Language-level sandboxes fail by design.** Node's documentation says `node:vm` is not a security mechanism, and its permission model is described as not protecting against malicious code. Python has no supported in-process sandbox; stripping `__builtins__` is bypassable through object attributes.
- **Secrets in the same address space** may leak through speculative-execution side channels even when the interpreter is correct. Keep them in another process.
- **`iframe sandbox="allow-scripts allow-same-origin"` on same-origin content** lets the frame remove its own sandbox. Serve untrusted HTML from a different site.
- **gVisor syscall cost** falls on I/O-heavy work; measure your workload before promising density.
- **The output directory becomes the escape**: a symlink written by the worker and followed by the broker reads host files.

## Verify

- Run a probe program inside that tries the metadata address, internal DNS, `/proc/1/environ`, a write outside the output directory and 10,000 forks. Record that each fails and for which reason.
- Kill the broker mid-job; no worker outlives it.
- Repeat the probe after kernel, runtime or profile upgrades, in CI.

## References

- [gVisor security model](https://gvisor.dev/docs/architecture_guide/security/)
- [Node.js vm module warning](https://nodejs.org/api/vm.html)
- [Node.js permission model](https://nodejs.org/api/permissions.html)
- [bubblewrap](https://github.com/containers/bubblewrap)
