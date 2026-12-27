---
name: harden-linux-servers
description: Harden Ubuntu, Debian or RHEL-family servers covering SSH, patching, firewall, service sandboxing, logging and accounts, with a safe order that avoids lockout. Use when a new VPS is exposed, password login still works after disabling it in sshd_config, ufw does not block a Docker port, or a CIS scan needs action. Not for container settings; see harden-container-runtime.
license: MIT
metadata:
  subcategory: infrastructure
  technologies: linux, openssh, systemd, nftables
  stage: operate
  level: mid
  environment: linux
  tools: sshd, systemd-analyze, ufw
  outputs: baseline configuration, sandboxed units, patch policy, drift check
  related: harden-container-runtime, tune-linux-kernel-parameters, audit-cloud-security-posture, build-security-detection-rules, prevent-privilege-escalation-paths
  version: '1.0'
  provenance: original
---

# Harden Linux servers

End state: only intended ports answer, logins need a key, patches and their reboots happen without anyone remembering, and each service can touch only its own files.

## Workflow

Keep one root session open and test every access change from a second connection. Confirm that the provider's serial or web console works before you start.

1. **Patch, then keep patching.** Enable `unattended-upgrades` or `dnf-automatic`. Kernel and libc fixes need restarts, so schedule reboots; automatic reboot is off by default on Debian and Ubuntu. `/var/run/reboot-required` tells you.
2. **SSH, in a drop-in that sorts early**, for example `/etc/ssh/sshd_config.d/00-hardening.conf`:

   ```text
   PermitRootLogin no
   PasswordAuthentication no
   KbdInteractiveAuthentication no
   AllowGroups ssh-users
   MaxAuthTries 3
   ```

   ```bash
   sshd -t && sshd -T | grep -Ei 'permitroot|passwordauth|kbdinter|allowgroups'
   systemctl reload ssh
   ```

3. **Default-deny inbound** at the cloud firewall and on the host. Prefer SSH through a VPN, SSM or an identity-aware proxy to an open port 22.
4. **List listeners and remove what you did not choose**: `ss -tulpn`. Bind databases and admin UIs to loopback or a private address.
5. **Sandbox services you run**:

   ```text
   [Service]
   User=app
   NoNewPrivileges=yes
   ProtectSystem=strict
   ReadWritePaths=/var/lib/app
   ProtectHome=yes
   PrivateTmp=yes
   PrivateDevices=yes
   CapabilityBoundingSet=
   SystemCallFilter=@system-service
   ```

   `systemd-analyze security app.service` scores exposure from 0 to 10 and names the next useful option.
6. **Ship logs off the host** as they are written, including `auth.log` or the journal and `sudo` use.
7. **Capture the state as code** and rebuild from an image instead of nursing one machine.

## Decisions

- CIS Level 1 is a workable baseline for most servers. Level 2 trades away functionality, so adopt items individually.
- Fail2ban: useful for noise with passwords enabled. Once logins are key-only it reduces log volume, not risk.
- SELinux or AppArmor denial: write the missing rule. `setenforce 0` as a fix tends to become permanent.

## Pitfalls

- **OpenSSH uses the first value it reads, not the last.** Cloud images ship `50-cloud-init.conf` with `PasswordAuthentication yes`, so a `99-` file or an edit to the main file is ignored. `sshd -T` shows the truth.
- **Changing the port on recent Ubuntu** (22.10 onwards) involves socket activation: run `systemctl daemon-reload` and restart `ssh.socket`, or the old port stays.
- **Docker inserts its own firewall rules** ahead of ufw's, exposing any `-p 5432:5432`.
- **IPv6 left open** while only IPv4 rules were written.
- **A passwordless `sudo` rule for one editor, pager or `tar`** is full root through shell escapes.
- **`authorized_keys` outlives employment.** Use SSH certificates with short validity, or manage keys centrally.

## Verify

- `ssh -o PubkeyAuthentication=no USER@HOST` is refused without a password prompt.
- An external scan of both address families shows only the intended ports.
- Reboot the machine: access, firewall and services return unaided.
- `needrestart -r l` or an equivalent lists no service still using deleted libraries.

## References

- [sshd_config manual](https://man.openbsd.org/sshd_config)
- [systemd.exec sandboxing](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)
- [Docker packet filtering and ufw](https://docs.docker.com/engine/network/packet-filtering-firewalls/)
