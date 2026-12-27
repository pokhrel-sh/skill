---
name: traverse-nats-with-stun-and-turn
description: Deploy and secure STUN and TURN, classify NAT behaviour, and estimate relay cost so peers connect from restrictive networks. Use when some users never connect in WebRTC or games, when running coturn, when a TURN server returns 401 or 403, when relay bandwidth bills surprise, or when punching UDP holes in a custom protocol. Not for browser negotiation code; see establish-webrtc-connections.
license: MIT
metadata:
  subcategory: realtime
  technologies: stun, turn, ice, coturn
  stage: operate
  level: senior
  environment: linux server
  tools: coturn, turnutils_uclient, turnutils_natdiscovery, tcpdump
  outputs: hardened TURN deployment, credential endpoint, relay usage metrics
  related: establish-webrtc-connections, build-peer-to-peer-networks, design-reliable-protocols-over-udp, scale-video-conferencing-with-sfu
  version: '1.0'
  provenance: original
---

# Traverse NATs with STUN and TURN

End state: clients on UDP-blocked networks connect through your relay, credentials expire, and the relay cannot be used to reach your internal network.

## Decisions

NAT *mapping* decides whether hole punching can work:

| Mapping on each side | Direct UDP |
|---|---|
| Endpoint-independent on both | Works when both send at the same time |
| Address- or port-dependent on one | Works unless the other side's *filtering* checks the port as well as the address |
| Address- or port-dependent on both | Assume relay |
| UDP blocked | Relay over TCP or TLS on 443 |

Test from a client network with coturn's tool: `turnutils_natdiscovery -m -f STUN_HOST`. The server needs two public IP addresses for full results. The informal check is to query two STUN servers *from the same local socket*. Different mapped ports mean dependent mapping.

## Workflow

1. **Place TURN near users**, with one region per continent as a start. Relayed media travels client to relay to peer, so a distant relay adds its full round trip.
2. **Configure coturn**, denying internal ranges explicitly:

   ```text
   listening-port=3478
   tls-listening-port=443
   external-ip=PUBLIC_IP/PRIVATE_IP
   realm=turn.example.com
   use-auth-secret
   static-auth-secret=LONG_RANDOM_SECRET
   cert=/etc/coturn/fullchain.pem
   pkey=/etc/coturn/key.pem
   min-port=49152
   max-port=65535
   user-quota=12
   total-quota=4000
   no-multicast-peers
   denied-peer-ip=10.0.0.0-10.255.255.255
   denied-peer-ip=172.16.0.0-172.31.255.255
   denied-peer-ip=192.168.0.0-192.168.255.255
   denied-peer-ip=100.64.0.0-100.127.255.255
   denied-peer-ip=169.254.0.0-169.254.255.255
   denied-peer-ip=127.0.0.0-127.255.255.255
   denied-peer-ip=::1
   denied-peer-ip=fc00::-fdff:ffff:ffff:ffff:ffff:ffff:ffff:ffff
   denied-peer-ip=fe80::-febf:ffff:ffff:ffff:ffff:ffff:ffff:ffff
   ```

3. **Open the firewall:** 3478 UDP and TCP, 443 TCP, *and* the relay range in UDP. Forgetting the range produces allocations that succeed and carry no media. If coturn runs unprivileged, it also needs `CAP_NET_BIND_SERVICE` for port 443.
4. **Issue temporary credentials** from your authenticated API. The username is an expiry timestamp, and the password is an HMAC of it:

   ```bash
   user="$(( $(date +%s) + 3600 )):$USER_ID"
   pass="$(printf '%s' "$user" | openssl dgst -sha1 -hmac "$TURN_SECRET" -binary | base64)"
   ```

5. **Give clients URLs in all three forms:** `turn:HOST:3478?transport=udp`, `turn:HOST:3478?transport=tcp`, `turns:HOST:443?transport=tcp`. The last one passes most corporate firewalls.
6. **Estimate bandwidth.** The relay receives and sends every stream. A two-way 1.5 Mbit/s call costs 3 Mbit/s in and 3 Mbit/s out. Measure your relayed share from client statistics; do not take a figure from an article.

For a custom protocol: both peers learn their mapped address from STUN on the *same socket* they will use for data, exchange it through a server, and send to each other simultaneously, repeating every 200 ms or so. Start the relay path in parallel and upgrade when a direct packet arrives.

## Pitfalls

- **An unrestricted TURN server is an open proxy into your network.** Without the deny list, an authenticated user can reach cloud metadata at 169.254.169.254 or internal services.
- **Static credentials in JavaScript** are copied within days, and your bandwidth is used by others.
- **401 in a trace is normal once.** The first Allocate is always challenged. Repeated 401 means a wrong secret or skewed clock; 403 means the peer address is denied; 486 means a quota.
- **`external-ip` missing behind cloud NAT** makes the relay advertise its private address.
- **Port exhaustion:** each allocation takes a port, so one address supports about 16,000 with the range above.
- **Hairpinning.** Two clients behind the same NAT may fail through their public addresses, so always offer local candidates also.
- **HTTP proxies that inspect TLS** still break TURN on 443. Those users need an exception from their administrator.

## Verify

- `turnutils_uclient -y -W "$TURN_SECRET" TURN_HOST` completes with no lost messages; add `-t -S -p 443` for TLS.
- A client with all outbound UDP blocked completes a call, and its statistics show the relay protocol as TCP or TLS.
- A request to relay towards 169.254.169.254 and 10.0.0.1 is refused.
- An expired credential is rejected.
- Dashboards show allocations, relayed bytes and failures by region.

## References

- [RFC 8656: TURN](https://www.rfc-editor.org/rfc/rfc8656.html)
- [RFC 4787: NAT behavioural requirements for UDP](https://www.rfc-editor.org/rfc/rfc4787.html)
- [RFC 5780: NAT behaviour discovery with STUN](https://www.rfc-editor.org/rfc/rfc5780.html)
- [coturn server options](https://github.com/coturn/coturn/blob/master/README.turnserver)
