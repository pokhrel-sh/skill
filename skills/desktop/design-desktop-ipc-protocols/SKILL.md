---
name: design-desktop-ipc-protocols
description: Design the local protocol between a desktop app and its helper, daemon, CLI or plugin host, with peer authentication, framing and version negotiation. Use when a privileged helper accepts commands from any process, a localhost port is reachable from web pages, messages get truncated or merged, or an updated app talks to an old service. Not for choosing the kernel mechanism in general; see choose-ipc-mechanism.
license: MIT
metadata:
  subcategory: integration
  technologies: named pipes, unix domain sockets, xpc, d-bus
  stage: design
  level: senior
  environment: windows, macos, linux
  tools: none
  outputs: protocol specification, peer authentication, compatibility tests
  related: choose-ipc-mechanism, run-desktop-background-agents, design-security-boundaries-and-sandboxing, fuzz-test-parsers-and-apis, evolve-protobuf-schemas-safely
  version: '1.0'
  provenance: original
---

# Design desktop IPC protocols

End state: only the intended program can connect, both sides agree on a version before any command runs, and a malformed or oversized message closes one connection rather than the service.

## Workflow

1. **Write the trust statement**: which side is more privileged, and what the least privileged local process could ask for. Any program running as the user can reach a per-user endpoint, so the server must treat clients as hostile whenever it holds more rights than they do.
2. **Choose an endpoint that carries identity.**

   | Platform | Endpoint | Peer check |
   |---|---|---|
   | macOS | XPC service or Mach service | `setCodeSigningRequirement(_:)` on `NSXPCConnection`, macOS 13 and later |
   | Windows | Named pipe | Explicit DACL for the user's SID, then `GetNamedPipeClientProcessId` and a signature check for privileged helpers |
   | Linux | Unix socket in `$XDG_RUNTIME_DIR` | `SO_PEERCRED` for the UID; polkit for privileged actions over D-Bus |

3. **Avoid TCP on localhost.** It has no peer identity, every user on the machine can connect, and web pages can send requests to it. If a browser must talk to the app, require a per-launch secret, check `Origin` and `Host` (DNS rebinding defeats an address check), and never accept state changes from a simple GET or form POST.
4. **Frame explicitly.** Streams have no message boundaries: use a 4-byte length plus body, reject lengths above a stated maximum *before* allocating, and apply a read timeout to partial frames.
5. **Open with a handshake**: protocol version range, app version and a feature list. The server picks the highest common version or returns a typed "upgrade required". After an auto-update, an old agent and a new UI coexist until the agent restarts, so this case is normal rather than exceptional.
6. **Give each request an ID**, a deadline and a cancel message. Without IDs, one slow call blocks everything behind it.
7. **Make privileged operations narrow.** `installUpdate(version)` that verifies a signature is defensible; `runCommand(path, args)` is a root shell.

## Pitfalls

- **Default pipe security is too open.** A null security descriptor grants read access to Everyone and anonymous. Also pass `PIPE_REJECT_REMOTE_CLIENTS`, or the pipe is reachable over SMB.
- **Pipe name squatting.** Another process can create your pipe name first and impersonate the server. Use `FILE_FLAG_FIRST_PIPE_INSTANCE` and have clients check the server process too.
- **Authenticating by PID.** PIDs are reused, so an attacker can exec or exit between your lookup and the check. On macOS use the code-signing requirement or audit token instead.
- **Socket paths are short**: 104 bytes on macOS and 108 on Linux including the terminator. Sandbox container paths can exceed that and fail with a confusing "name too long" or truncated bind.
- **Stale socket files** after a crash cause "address already in use". Hold a lock file, and unlink the socket only while holding it.
- **Stdio protocols corrupted by logging.** One library printing to stdout breaks the stream. Duplicate the original descriptor for the protocol and point stdout at stderr early in startup.

## Verify

- Connect from a second OS user and from an unsigned test binary. Both are refused, and the refusal is logged.
- Send a header claiming a 4 GB body, half a header followed by silence, and random bytes. Memory stays flat and other clients continue.
- Run old client with new server and the reverse for each supported release pair in CI.
- Kill the helper mid-request: the UI shows an error within the deadline and reconnects.

## References

- [Named pipe security and access rights](https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipe-security-and-access-rights)
- [CreateNamedPipe](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-createnamedpipea)
- [NSXPCConnection](https://developer.apple.com/documentation/foundation/nsxpcconnection)
- [unix(7)](https://man7.org/linux/man-pages/man7/unix.7.html)
