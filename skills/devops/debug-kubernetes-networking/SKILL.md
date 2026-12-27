---
name: debug-kubernetes-networking
description: Locate where traffic breaks between pods, Services, DNS, NetworkPolicy and nodes by testing one hop at a time. Use when a Service times out or refuses connections, DNS lookups take 5 seconds, only cross-node traffic fails, or a new NetworkPolicy blocks everything. Not for external routing design; see design-kubernetes-ingress-and-gateway-api.
license: MIT
metadata:
  subcategory: kubernetes
  technologies: kubernetes, dns, linux
  stage: debug
  level: mid
  environment: kubernetes
  tools: kubectl, dig, curl, tcpdump
  outputs: failing hop, root cause, regression check
  related: debug-dns-resolution, diagnose-tcp-connection-problems, analyze-packets-with-wireshark-and-tcpdump, design-kubernetes-ingress-and-gateway-api, debug-kubernetes-pod-failures
  version: '1.0'
  provenance: original
---

# Debug Kubernetes networking

End state: you can name the first hop that fails and the object or node setting responsible, with a test that proves the fix.

## Workflow

1. **Check endpoints before packets.** Most "network" problems are a selector or readiness problem:

   ```bash
   kubectl get endpointslices -l kubernetes.io/service-name="$SVC" -o wide
   kubectl get svc "$SVC" -o jsonpath='{.spec.selector} {.spec.ports}'
   ```

   An empty list means no *ready* pod matches the selector.
2. **Test from the client's own network identity.** Attach to the client pod, since policies depend on its labels and namespace: `kubectl debug -it "$CLIENT_POD" --image=nicolaka/netshoot --profile=general`.
3. **Climb the hops in order**, and stop at the first failure:
   1. `curl -sv --max-time 3 http://POD_IP:TARGET_PORT` (pod on the same node, then one on another node)
   2. `curl http://CLUSTER_IP:PORT`
   3. `dig +search SVC.NAMESPACE` and then the fully qualified name with a trailing dot
   4. The Service name in the real client
4. **Interpret the kind of failure.** *Refused* means the packet arrived and nothing listens. *Timeout* means it was dropped: policy, security group or routing. *Reset mid-stream* suggests an idle timeout or conntrack.
5. **If only cross-node traffic fails**, check the overlay: the cloud firewall must allow its UDP port, and MTU must leave room for encapsulation. Test with `ping -M do -s 1400 POD_IP`.
6. **Capture on both ends** when the hops disagree: `kubectl debug node/"$NODE" -it --image=nicolaka/netshoot --profile=sysadmin -- tcpdump -ni any host POD_IP`.

## Decisions

| Finding | Cause to check |
|---|---|
| Pod IP works, ClusterIP does not | `targetPort` mismatch, or kube-proxy or its CNI replacement unhealthy on that node |
| ClusterIP works, name does not | CoreDNS pods, or an egress policy that blocks port 53 |
| Works from one namespace only | NetworkPolicy, or an unqualified name resolving in the caller's namespace |
| External clients appear with node IPs | `externalTrafficPolicy: Cluster` applies SNAT; `Local` keeps the address but drops traffic on nodes without a local pod |
| Small responses work, large ones hang | MTU |

## Pitfalls

- **`port-forward` proves very little.** It goes through the API server and kubelet straight to the pod's loopback, skipping Service, DNS and policy. It even succeeds for an application bound to `127.0.0.1`, which nobody else can reach.
- **An egress policy blocks DNS too.** Once a pod is selected for `Egress`, allow both UDP and TCP 53 to CoreDNS. The symptom is a timeout on every name.
- **One dash changes a policy's meaning.** `namespaceSelector` and `podSelector` in the same `from` item are ANDed; as two list items they are ORed, which often opens the whole namespace.
- **Policies can be silently ignored.** The API accepts them even when the CNI does not enforce them, so always test a denied path as well.
- **`ndots:5` multiplies lookups.** An external name with fewer than five dots tries each search domain first. Add a trailing dot or lower `ndots` through `dnsConfig` for chatty clients.
- **Delays of exactly 5 seconds** are the resolver's timeout after a lost UDP packet. Check conntrack `insert_failed` on the node and CoreDNS CPU throttling; NodeLocal DNSCache avoids the race.
- **You cannot ping a ClusterIP** in iptables mode, so no reply is not a fault.

## Verify

- Repeat the hop sequence from the original client. Every step passes, using the application's own client library for the last.
- Test one connection that must remain blocked.
- Run 200 lookups in a loop and confirm none takes longer than a second.

## References

- [Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/)
- [Network policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)
