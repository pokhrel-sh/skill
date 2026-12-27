---
name: build-peer-to-peer-networks
description: Design a decentralised overlay with bootstrap, peer identity, discovery, message propagation, content verification and defences against hostile peers. Use when building with libp2p, a DHT or gossip, when nodes cannot find each other after restart, when most peers are behind NAT, or when considering whether peer to peer is justified at all. Not for a single two-party call; see establish-webrtc-connections.
license: MIT
metadata:
  subcategory: realtime
  technologies: libp2p, kademlia, udp, quic
  stage: design
  level: senior
  environment: any
  tools: libp2p, tcpdump, container network
  outputs: overlay design, threat table, churn and partition tests
  related: traverse-nats-with-stun-and-turn, design-conflict-free-replicated-data, establish-webrtc-connections, choose-cryptographic-primitives, build-services-on-quic
  version: '1.0'
  provenance: original
---

# Build peer-to-peer networks

End state: a new node joins using only its configuration, data is verified regardless of who supplied it, and the network keeps working while nodes leave constantly and some of them lie.

## Decisions

- **Is it justified?** Good reasons: transfer cost shifts to users, operation without internet, or no trusted operator. If the aim is only to save on servers, count the relays, bootstrap nodes, support for unreachable users and slow upgrades first. A hybrid (central directory, direct transfer) meets most product needs with far less risk.
- **Discovery:**

  | Situation | Use |
  |---|---|
  | Same local network | mDNS |
  | Known group, up to hundreds | Tracker or rendezvous server |
  | Large, open, key lookup | Kademlia DHT |
  | Broadcast to all members of a topic | Gossip with a bounded mesh |

- **Reachability:** most consumer nodes cannot accept inbound connections. Only publicly reachable nodes should serve the DHT; the rest take part as clients. Otherwise lookups spend their time timing out.

## Workflow

1. **Identity:** derive the peer ID from a public key and authenticate it in the transport handshake (TLS or Noise). An address is never an identity.
2. **Bootstrap:** ship several entry nodes run by different parties on different networks, *and* save recently good peers to disk. Try the saved peers first, so that the network survives the loss of all bootstrap nodes.
3. **Connectivity ladder:** direct, then coordinated hole punching, then relay. Budget for the relay. The go-libp2p relay, for example, limits each relayed connection by default to 2 minutes and 128 KiB, enough to coordinate a direct connection and not to transfer files.
4. **Content addressing:** name data by its hash, split it into chunks, and check each chunk against a hash tree before storing or forwarding. Mutable data needs a signed record with a sequence number.
5. **Propagation:** gossip message *IDs* widely and bodies only on request. Keep a cache of seen IDs with expiry, and validate before forwarding, never after.
6. **Limits per peer:** connections, streams, memory, requests per second and outstanding work. Apply them before parsing.
7. **Versioning:** negotiate protocol IDs that contain a version. You cannot force upgrades, so two adjacent versions must interoperate for as long as old nodes exist.

## Pitfalls

- **Sybil and eclipse attacks.** Keys cost nothing, so one party can create thousands of nodes and surround a victim or a DHT key. Limit peers per subnet and per AS, prefer long-lived peers when evicting, and keep some outbound connections chosen at random.
- **DHT records are hints.** Any node may return false or stale providers. Correctness must come from hashes and signatures, never from who answered.
- **Records expire as nodes leave.** Providers must republish on a schedule shorter than the record's lifetime, or content disappears although its owner is online.
- **Privacy is worse than with a server.** Peers see one another's IP addresses and interests. Tell users, or route through relays.
- **Free riders and one-way transfer.** Without some reciprocity, a few nodes carry the load and leave.
- **Clocks disagree.** Do not order events by peers' timestamps; use sequence numbers or logical clocks.
- **Legal exposure:** nodes that store or relay others' data may have obligations. Seek specialist advice before launch.

## Verify

- Run at least 100 nodes in containers on separate networks behind emulated NAT, not 100 processes on localhost.
- **Churn:** replace a third of the nodes every few minutes. Lookup success stays above your target.
- **Partition:** split the network in half for an hour, then rejoin it. Both halves converge, and no accepted data is lost silently.
- **Hostile node:** serves wrong chunks, false routing entries and floods. Honest nodes reject the data, disconnect it and keep memory level.
- **Cold start:** with every bootstrap node stopped, a node with saved peers rejoins.

## References

- [libp2p specifications](https://github.com/libp2p/specs)
- [Kademlia paper](https://pdos.csail.mit.edu/~petar/papers/maymounkov-kademlia-lncs.pdf)
- [GossipSub v1.1 specification](https://github.com/libp2p/specs/blob/master/pubsub/gossipsub/gossipsub-v1.1.md)
- [Direct connection upgrade through relay](https://github.com/libp2p/specs/blob/master/relay/DCUtR.md)
