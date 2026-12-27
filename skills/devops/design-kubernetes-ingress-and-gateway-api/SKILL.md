---
name: design-kubernetes-ingress-and-gateway-api
description: Choose and configure north-south traffic for Kubernetes with Gateway API, including moving off the retired Ingress NGINX controller. Use when picking an ingress controller, converting Ingress annotations to HTTPRoute, a route shows Accepted False or RefNotPermitted, or several teams must share one load balancer and its certificates.
license: MIT
metadata:
  subcategory: kubernetes
  technologies: kubernetes, gateway-api
  stage: design
  level: senior
  environment: kubernetes
  tools: kubectl, ingress2gateway
  outputs: Gateway and route manifests, ownership model, migration plan
  related: debug-kubernetes-networking, configure-cloud-load-balancers, manage-certificate-lifecycle, configure-nginx-reverse-proxy, plan-zero-downtime-platform-migration
  version: '1.0'
  provenance: original
---

# Design Kubernetes ingress and Gateway API

End state: platform owners control listeners, certificates and exposure; application teams own only their routes; and every route reports that it is accepted and resolved.

## Discover

- Ingress NGINX received only best-effort maintenance until March 2026 and gets no further fixes, security ones included. Find it with `kubectl get pods -A -l app.kubernetes.io/name=ingress-nginx`. This is the community `kubernetes/ingress-nginx`, not F5's NGINX Ingress Controller.
- The Ingress API still works but is frozen, so new capabilities arrive only in Gateway API.
- List annotations in use. They, not the hosts and paths, are the migration effort:

  ```bash
  kubectl get ingress -A -o json \
    | jq -r '.items[].metadata.annotations // {} | keys[] | select(startswith("nginx."))' | sort | uniq -c | sort -rn
  ```

- Check the installed bundle version: `kubectl get crd gateways.gateway.networking.k8s.io -o yaml | grep bundle-version`.

## Workflow

1. **Select an implementation by conformance and features you use**, for example CORS (Standard channel since 1.5) or retries (Standard since 1.7). Read its report rather than its marketing page; support for *Extended* features varies.
2. **Install Standard-channel CRDs.** Since 1.5 a `safe-upgrades` admission policy blocks installing Experimental CRDs over Standard ones, and downgrades below 1.5. Find out whether your cloud provider already manages these CRDs before applying your own.
3. **Split ownership.** One Gateway per exposure class (public, internal) in a platform namespace, routes in application namespaces.
4. **Open the Gateway deliberately**, because listeners accept routes only from their own namespace by default:

   ```yaml
   apiVersion: gateway.networking.k8s.io/v1
   kind: Gateway
   metadata: { name: public, namespace: edge }
   spec:
     gatewayClassName: PLATFORM_CLASS
     listeners:
       - name: https
         protocol: HTTPS
         port: 443
         hostname: "*.example.com"
         tls:
           certificateRefs: [{ name: wildcard-example-com }]
         allowedRoutes:
           namespaces:
             from: Selector
             selector: { matchLabels: { exposure: public } }
   ```

5. **Translate.** `ingress2gateway print --providers=ingress-nginx -A` gives a draft and warns about what it could not convert. Review each warning.
6. **Run old and new in parallel** on separate addresses, test with `curl --resolve`, then shift DNS by weight. Lower the TTL a day earlier, and keep the old controller until its request count reaches zero.

## Pitfalls

- **Applied is not working.** A route with a typo is stored without error. Read `status.parents[].conditions`: both `Accepted` and `ResolvedRefs` must be `True`.
- **`RefNotPermitted`** means a route or listener points to a Service or Secret in another namespace without a `ReferenceGrant` in the *target* namespace.
- **Regex and slash behaviour changes.** Ingress NGINX matches regex paths as case-insensitive prefixes, `use-regex` on one Ingress applies to every path of that host across all Ingresses, and a missing trailing slash is redirected. A literal translation to HTTPRoute therefore starts returning 404 for URLs that used to work.
- **Two routes claiming the same match** are resolved by specificity, then by age: the older one wins, without any error on the newer.
- **Implicit defaults disappear**: body size limits, timeouts and the HTTP to HTTPS redirect. Declare the redirect as its own HTTPRoute attached to the port 80 listener.
- **The new load balancer has a new address.** Partner allowlists, firewall rules and CAA or certificate validation tied to the old IP break at cutover.

## Verify

- `kubectl get gateway,httproute -A` shows `Programmed` and accepted parents for each object.
- Replay a sample of real request paths against both addresses and diff status codes, `Location` and key headers.
- From a namespace without the `exposure: public` label, an attempt to attach a route is refused.
- Confirm that the client address the application logs is the real one, not the proxy's.

## Rollback

Point DNS back to the old address. This works only while the old controller and its certificates are still being maintained, so do not delete them in the same change.

## References

- [Ingress NGINX retirement notice](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/)
- [Five surprising Ingress NGINX behaviours before you migrate](https://kubernetes.io/blog/2026/02/27/ingress-nginx-before-you-migrate/)
- [Gateway API documentation](https://gateway-api.sigs.k8s.io/)
- [ingress2gateway](https://github.com/kubernetes-sigs/ingress2gateway)
