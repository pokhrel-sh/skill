---
name: write-nftables-firewall-rules
description: Write, test and deploy an nftables ruleset with default drop, sets, IPv6 support and an automatic rollback that prevents lockout. Use when replacing iptables, hardening a Linux host or router, when rules look right but traffic is still dropped, or when Docker-published ports ignore the firewall. Not for deciding which zones may talk; see segment-networks.
license: MIT
metadata:
  subcategory: infrastructure
  technologies: nftables, linux
  stage: implement
  level: mid
  environment: linux
  tools: nft, tcpdump, nc
  outputs: ruleset file, lockout-safe deployment, allow and deny tests
  related: segment-networks, harden-linux-servers, configure-wireguard-vpn, diagnose-tcp-connection-problems
  version: '1.0'
  provenance: original
---

# Write nftables firewall rules

End state: one file defines the entire policy for both address families, it loads atomically, and tests show that what should be blocked is blocked.

This applies to Linux. macOS uses `pf`, with different syntax and tools (`pfctl`).

## Discover

- `sudo nft list ruleset` shows everything in force, including tables added by Docker, firewalld, fail2ban and `iptables-nft`. Decide who owns the firewall; two managers will undo each other.
- `iptables -V` prints `nf_tables` or `legacy`. Legacy rules are evaluated too but never appear in `nft` output.
- `ss -tulpn` gives the listening services that the policy must account for.

## Workflow

1. **Write a complete file** using the `inet` family, so one rule covers IPv4 and IPv6. The first two lines make reloading idempotent without touching other programs' tables; avoid `flush ruleset` on hosts with containers.

   ```text
   #!/usr/sbin/nft -f
   add table inet edge
   delete table inet edge
   table inet edge {
     set admin4 { type ipv4_addr; flags interval; elements = { 198.51.100.0/24 } }

     chain input {
       type filter hook input priority filter; policy drop;
       ct state vmap { established : accept, related : accept, invalid : drop }
       iifname "lo" accept
       icmp type { echo-request, destination-unreachable, time-exceeded } accept
       icmpv6 type { echo-request, destination-unreachable, packet-too-big, time-exceeded, parameter-problem, nd-router-advert, nd-neighbor-solicit, nd-neighbor-advert } accept
       ip saddr @admin4 tcp dport 22 accept
       tcp dport { 80, 443 } accept
       limit rate 5/second log prefix "input-drop " counter
       counter
     }

     chain forward {
       type filter hook forward priority filter; policy drop;
       tcp flags syn tcp option maxseg size set rt mtu
       ct state established,related accept
     }
   }
   ```

2. **Check syntax without applying**: `sudo nft -c -f /etc/nftables.conf`.
3. **Arm a rollback, then apply:**

   ```bash
   # nftables.prev is the last version of this same file; skip it on a first install
   sudo systemd-run --on-active=120 --unit=nft-rollback \
     sh -c 'nft delete table inet edge; test -f /etc/nftables.prev && nft -f /etc/nftables.prev'
   sudo nft -f /etc/nftables.conf
   ```

   Roll back only your own table. A dump of the whole ruleset often cannot be reloaded, because rules created through `iptables-nft` may not translate back.

4. **Open a *new* SSH session.** The current one survives through `established` and proves nothing. If it works: `sudo systemctl stop nft-rollback.timer`.
5. **Persist** with `systemctl enable nftables`, and check which path your distribution's unit loads. Reboot once in a maintenance window.

## Pitfalls

- **`accept` is not final.** It ends evaluation in that base chain only. Another base chain on the same hook, from any table, can still drop the packet. `drop` is final everywhere. So you cannot open a port from your table if firewalld's table rejects it.
- **Docker-published ports bypass `input`.** They are redirected before routing and go through `forward`. Filter them there, or in the `DOCKER-USER` chain when Docker uses its iptables backend, or publish on `127.0.0.1` only.
- **A default-drop `forward` chain cuts off containers.** On a container host, leave that chain out of the file or accept the bridge interfaces explicitly.
- **Blocking ICMPv6 breaks IPv6 entirely**, because neighbour discovery is ICMPv6. The failure appears seconds later, when the neighbour cache expires.
- **MSS clamping must precede the `established` accept.** The SYN-ACK already counts as established, so with the opposite order only one direction is clamped.
- **`iif` against `iifname`.** `iif` binds to an interface index at load time and fails if the interface is absent; use `iifname` for tunnels and hot-plugged devices.
- **Overlapping elements in an interval set** are rejected unless you add `auto-merge`.
- **Default-drop on output** needs DNS, NTP, package mirrors and metadata endpoints listed first. Log before enforcing.

## Verify

- From outside, over both families: allowed ports connect, and one blocked port times out (`nc -vz -w 3`, with `-4` and `-6`).
- Counters move on the rule you expect: `sudo nft list chain inet edge input`.
- For an unexplained drop, insert `meta nftrace set 1` for one source address at the top of the chain and read `sudo nft monitor trace`. It names the deciding rule. Remove it afterwards.
- After a reboot, `nft list ruleset` matches the file.

## Rollback

The timer in step 3 covers deployment. Later, load the previous version of the file, which replaces only its own table. Never stop the nftables service on a remote host as a test before you know whether its unit flushes the rules.

## References

- [nft manual](https://www.netfilter.org/projects/nftables/manpage.html)
- [Docker packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/)
- [RFC 4890: Filtering ICMPv6](https://www.rfc-editor.org/rfc/rfc4890.html)
