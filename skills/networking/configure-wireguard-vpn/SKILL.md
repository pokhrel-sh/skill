---
name: configure-wireguard-vpn
description: Set up WireGuard for remote access or site-to-site links with correct AllowedIPs, routing, MTU and key handling. Use when a tunnel shows no handshake, handshakes but passes no traffic, works until large transfers hang, drops behind NAT after idling, or when adding and revoking peers. Not for cloud provider private connectivity; see connect-private-networks-across-clouds.
license: MIT
metadata:
  subcategory: infrastructure
  technologies: wireguard, linux, macos
  stage: implement
  level: mid
  environment: linux
  tools: wg, wg-quick, ip, tcpdump
  outputs: peer configurations, routing and firewall rules, revocation procedure
  related: design-ip-addressing-and-subnets, write-nftables-firewall-rules, connect-private-networks-across-clouds, traverse-nats-with-stun-and-turn
  version: '1.0'
  provenance: original
---

# Configure a WireGuard VPN

End state: each peer reaches exactly the networks intended, traffic of any size passes, and removing a peer takes effect without disturbing the others.

## Workflow

1. **Generate keys on the device that uses them**: `umask 077; wg genkey | tee private.key | wg pubkey > public.key`. Only public keys travel. Give every device its own pair, since two devices sharing a key steal the session from each other.
2. **Understand `AllowedIPs` before writing it.** It has two roles: outbound, it selects the peer for a destination; inbound, it lists the source addresses accepted from that peer. On a server, each client gets its own /32 (and /128). On the client, list the networks to reach through the tunnel.

   ```text
   # server: /etc/wireguard/wg0.conf
   [Interface]
   Address = 10.90.0.1/24
   ListenPort = 51820
   PrivateKey = SERVER_PRIVATE_KEY

   [Peer]
   PublicKey = LAPTOP_PUBLIC_KEY
   AllowedIPs = 10.90.0.10/32

   # client
   [Interface]
   Address = 10.90.0.10/32
   PrivateKey = LAPTOP_PRIVATE_KEY
   DNS = 10.20.0.53

   [Peer]
   PublicKey = SERVER_PUBLIC_KEY
   Endpoint = vpn.example.com:51820
   AllowedIPs = 10.90.0.0/24, 10.20.0.0/16
   PersistentKeepalive = 25
   ```

3. **Enable forwarding on the server** (`net.ipv4.ip_forward=1`, and the IPv6 equivalent), permit forwarding from `wg0` in the firewall, and give the far networks a return route to 10.90.0.0/24. Masquerade only if you cannot add that route, as it hides which user connected.
4. **Start** with `wg-quick up wg0`, and enable `wg-quick@wg0` under systemd. On macOS, use the App Store client or `brew install wireguard-tools`; the interface appears as `utunN`, not `wg0`.
5. **Change peers without dropping sessions**: `wg syncconf wg0 <(wg-quick strip wg0)`. A down and up cycle disconnects everyone. `syncconf` does not alter routes or addresses.

## Decisions

Read `wg show` first:

| Observation | Cause |
|---|---|
| No "latest handshake", sent bytes rising | UDP blocked, wrong endpoint, or wrong public key; the server never answers strangers, so all three look alike |
| Handshake fresh, zero useful traffic | `AllowedIPs`, forwarding, firewall, or missing return route |
| `Required key not available` on ping | The destination is in no peer's `AllowedIPs` |
| Small packets pass, large ones hang | MTU (see below) |
| Works, then fails after idling | NAT mapping expired: set keepalive on the side *behind* NAT |

## Pitfalls

- **MTU.** `wg-quick` takes the route's MTU minus 80, giving 1420 on Ethernet. PPPoE, LTE or a nested tunnel offers less, and drops oversized UDP silently. Try `MTU = 1280`, then work upwards, and clamp TCP MSS on the forwarding host.
- **Overlapping `AllowedIPs`.** A prefix belongs to one peer at a time; the last one configured takes it, silently removing it from the other.
- **Endpoint names resolve once**, when the interface starts. A server on dynamic DNS becomes unreachable after its address changes until the tunnel restarts or a script re-resolves it.
- **`AllowedIPs = 0.0.0.0/0` alone leaks IPv6** traffic outside the tunnel. Add `::/0`, or accept a split tunnel knowingly.
- **An unmanaged private key is a permanent credential.** WireGuard has no expiry, user login or MFA. Keep an inventory of key, owner and date, and remove a peer the day a laptop is lost.
- **`SaveConfig = true`** overwrites your file from the running state on shutdown, discarding edits and comments.

## Verify

- `ping -M do -s 1372 10.90.0.1` on Linux (`ping -D -s 1372` on macOS) passes with an MTU of 1400 or more, and `iperf3` runs in both directions.
- Fetching an address outside the listed networks uses the normal route: `ip route get ADDR`, or `route -n get ADDR` on macOS.
- Leave a client idle for ten minutes behind NAT, then connect *to* it.
- Remove a peer, sync, and confirm that its handshake time stops advancing and its traffic fails.

## References

- [WireGuard quick start](https://www.wireguard.com/quickstart/)
- [WireGuard protocol](https://www.wireguard.com/protocol/)
- [wg-quick manual](https://man7.org/linux/man-pages/man8/wg-quick.8.html)
