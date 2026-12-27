---
name: provide-ephemeral-preview-environments
description: Give each pull request its own running environment with isolated data, automatic expiry and safe handling of untrusted code. Use when reviewers cannot see a change running, staging is a queue, preview namespaces are never deleted, or an Argo CD pull request generator should deploy branches. Not for keeping staging and production alike; see manage-environment-configuration-parity.
license: MIT
metadata:
  subcategory: platform
  technologies: kubernetes, argo-cd, github-actions
  stage: implement
  level: senior
  environment: kubernetes
  tools: kubectl, argocd, gh
  outputs: preview pipeline, data seeding, clean-up controller, cost report
  related: operate-argo-cd-applications, layer-kustomize-overlays, manage-environment-configuration-parity, generate-realistic-test-data, orchestrate-local-stacks-with-docker-compose
  version: '1.0'
  provenance: original
---

# Provide ephemeral preview environments

End state: a labelled pull request has a working URL within minutes, holds no production data, costs a known amount and leaves nothing behind.

## Decisions

| Shape | Choose when | Limitation |
|---|---|---|
| Whole stack per PR | Few services, start-up below about 5 minutes | Cost grows with services × open PRs |
| Changed service only, others from a shared baseline, routed by header | Many services, tracing headers already propagated | Every hop must forward the header; queues need the same treatment |
| Front end only, against staging | UI changes | API changes cannot be reviewed |

## Workflow

1. **Require an opt-in label.** Not every PR needs one, and the label is also a security gate (see Pitfalls).
2. **Generate from the pull request.** In Argo CD:

   ```yaml
   apiVersion: argoproj.io/v1alpha1
   kind: ApplicationSet
   metadata: { name: previews, namespace: argocd }
   spec:
     goTemplate: true
     generators:
       - pullRequest:
           github:
             owner: ORG
             repo: shop
             labels: [preview]
             tokenRef: { secretName: github-token, key: token }
           requeueAfterSeconds: 300
     template:
       metadata: { name: "shop-pr-{{.number}}" }
       spec:
         project: previews
         source:
           repoURL: https://github.com/ORG/shop.git
           targetRevision: "{{.head_sha}}"
           path: deploy/overlays/preview
           kustomize:
             images: ["registry.example.com/shop:{{.head_sha}}"]
         destination: { server: https://kubernetes.default.svc, namespace: "shop-pr-{{.number}}" }
         syncPolicy:
           automated: { prune: true }
   ```

   The default polling interval is 30 minutes. Shorten it, or configure a webhook. Put a `Namespace` manifest in the overlay rather than using `CreateNamespace=true`: Argo CD does not track a namespace made by that option, so it survives the pull request.
3. **Bound each environment**: `ResourceQuota`, `LimitRange`, a default-deny NetworkPolicy with named exceptions, and one replica per service.
4. **Provide data by seeding or cloning.** Small synthetic seed for most changes; copy-on-write database branches, where the engine supports them, for migrations. Never production dumps.
5. **Use one wildcard DNS record and one wildcard certificate.** A certificate per preview soon reaches Let's Encrypt's limit of 50 per registered domain per week.
6. **Report back** with a single PR comment that is updated, showing URL, commit and expiry.
7. **Clean up twice**: when the PR closes, and with a scheduled sweeper that deletes everything beyond its maximum age. Closing events get lost.

## Pitfalls

- **A preview runs code that has not been reviewed.** Fork PRs can change the manifests as well as the image. Restrict who may label, use a dedicated AppProject limited to `shop-pr-*` destinations with `Namespace` as the only cluster-scoped kind, and preferably a separate cluster.
- **The label survives new commits.** A malicious push after approval deploys automatically. Remove the label on `synchronize` for external contributors.
- **The Application appears before the image exists.** Pods stay in `ImagePullBackOff` until CI has pushed, then wait for the back-off. Add the label from CI after the push.
- **Resources outside the namespace leak**: buckets, DNS entries, queues, OAuth redirect URLs. Put the PR number in each name, so the sweeper can find them.
- **Third-party callbacks fail**, as OAuth providers and payment webhooks do not accept wildcard hosts. Route them through one fixed callback service that forwards by state.
- **Shared cookies.** Previews on sibling subdomains of the production domain can read or overwrite its cookies. Use a separate registered domain.
- **Search engines index them.** Put authentication in front; a `robots.txt` is not enough.

## Verify

- Measure from label to a successful request, median and 90th percentile, for one week.
- Close a PR. Fifteen minutes later no namespace, volume, DNS entry or cloud resource with its number exists.
- Disable the close handler. The sweeper alone removes everything within its period.
- From inside a preview, try to reach production databases and the cloud metadata endpoint. Both fail.
- The monthly cost per PR is visible to the teams that create them.

## References

- [Pull request generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Pull-Request/)
- [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)
- [Let's Encrypt rate limits](https://letsencrypt.org/docs/rate-limits/)
