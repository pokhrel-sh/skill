---
name: design-zero-trust-service-access
description: Design service-to-service access where every call is authenticated by workload identity and authorised by explicit policy, rather than trusted for its network location. Use when internal APIs accept anything from the VPC, a flat cluster network worries auditors, services share one API key, or a mesh is installed but policies are unenforced. Not for certificate mechanics alone; see configure-mutual-tls.
license: MIT
metadata:
  subcategory: design
  technologies: istio, spiffe, kubernetes, oauth
  stage: design
  level: staff
  environment: kubernetes, cloud
  tools: istioctl, kubectl
  outputs: service call inventory, identity scheme, authorization policies, rollout plan
  related: configure-mutual-tls, federate-workload-identity-without-static-keys, manage-kubernetes-rbac-and-pod-security, model-rbac-and-abac-authorization, design-security-boundaries-and-sandboxing
  version: '1.0'
  provenance: original
---

# Design zero-trust service access

End state: a compromised low-value service can reach only the callees and operations it needs, and each call carries both the workload's identity and, where relevant, the end user's.

## Discover

- Build the real call graph from mesh telemetry, flow logs or traces over at least one month-end cycle. Batch jobs that run monthly are what a one-week sample misses.
- List callers that cannot hold an identity: legacy VMs, vendor appliances, cron on a bastion. They need a gateway, not an exemption.

## Workflow

1. **Give each workload its own identity.** One Kubernetes service account per deployment; the `default` account shared by ten services makes every later policy meaningless. SPIFFE IDs take the form `spiffe://TRUST_DOMAIN/ns/NAMESPACE/sa/ACCOUNT` in Istio.
2. **Separate the two questions.** Mutual TLS says which workload is calling. It says nothing about which user, so forward a user token whose `aud` is the callee. For chains, exchange tokens (RFC 8693) instead of passing the original bearer token to every hop.
3. **Turn on mTLS in permissive mode, measure, then go strict.** Istio's default is `PERMISSIVE`, which still accepts plaintext, so an installed mesh proves nothing until a `PeerAuthentication` sets `STRICT`.
4. **Write allow policies at the callee**, by caller identity, method and path. Start with the service whose compromise costs most.

   ```yaml
   apiVersion: security.istio.io/v1
   kind: AuthorizationPolicy
   metadata:
     name: billing-callers
     namespace: billing
   spec:
     selector:
       matchLabels: {app: billing}
     action: ALLOW
     rules:
       - from:
           - source:
               principals: ["cluster.local/ns/checkout/sa/checkout"]
         to:
           - operation: {methods: ["POST"], paths: ["/v1/charges"]}
   ```

5. **Add network policy underneath** so a workload without a proxy still cannot connect.
6. **Define break-glass**: a time-limited role, alerting on use, reviewed afterwards.

## Decisions

- Fewer than about ten services on one platform: cloud IAM-authenticated calls or signed service tokens may be enough; a mesh adds an operational dependency to every request.
- Object-level decisions ("may this user see invoice 9") stay in the application. The mesh cannot see ownership.

## Pitfalls

- **Istio evaluation order surprises people.** With no policy on a workload, all traffic is allowed. The first `ALLOW` policy flips that workload to deny everything unmatched. `DENY` policies win over any allow.
- **Ambient mode without a waypoint** has only layer 4 enforcement; methods and paths need a waypoint proxy.
- **`NetworkPolicy` objects are accepted by the API server even when the CNI does not enforce them.** Prove a block, do not read a manifest.
- **Identity headers trusted from anywhere.** Strip `X-User-Id` style headers at the edge or callers forge them.

## Verify

- From a debug pod in an unrelated namespace, `curl` the callee in plaintext and through the mesh; expect a connection reset and a 403 respectively.
- `istioctl x describe pod POD -n NAMESPACE` lists the policies that apply to it.
- Chart denied requests per caller for a week before each enforcement step; unexplained denials block the step.

## Rollback

Keep each callee's strict and allow policies in separate commits. Deleting the allow policy restores open access at once, so alert on that deletion.

## References

- [NIST SP 800-207 Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final)
- [Istio security concepts](https://istio.io/latest/docs/concepts/security/)
- [SPIFFE concepts](https://spiffe.io/docs/latest/spiffe-about/spiffe-concepts/)
- [RFC 8693 token exchange](https://www.rfc-editor.org/rfc/rfc8693)
