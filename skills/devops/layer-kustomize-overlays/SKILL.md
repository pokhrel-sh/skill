---
name: layer-kustomize-overlays
description: Structure Kustomize bases, components and overlays so environments differ only where intended and patches fail loudly. Use when overlays have become copies, a patch wipes a list on a custom resource, commonLabels broke a selector, ConfigMap changes do not restart pods, or kubectl and kustomize give different output. Not for packaged, parameterised releases; see author-helm-charts.
license: MIT
metadata:
  subcategory: gitops
  technologies: kustomize, kubernetes
  stage: implement
  level: mid
  environment: kubernetes
  tools: kustomize, kubectl
  outputs: base and overlay layout, rendered diffs in CI
  related: author-helm-charts, operate-argo-cd-applications, manage-environment-configuration-parity, provide-ephemeral-preview-environments
  version: '1.0'
  provenance: original
---

# Layer Kustomize overlays

End state: the base is deployable alone, each overlay reads as a short list of differences, and every change is reviewed as rendered YAML.

## Workflow

1. **Render what exists first** and keep it as the reference: `kustomize build overlays/prod > /tmp/prod-before.yaml`. A refactor must give no semantic diff.
2. **Use one level of inheritance.** Base to overlay. When two of four overlays share a feature, put it in a `Component` (`kind: Component`, `apiVersion: kustomize.config.k8s.io/v1alpha1`) that overlays opt into, instead of adding a middle layer.
3. **Write overlays with the current fields**:

   ```yaml
   apiVersion: kustomize.config.k8s.io/v1beta1
   kind: Kustomization
   namespace: shop-prod
   resources: [../../base]
   components: [../../components/hpa]
   images:
     - name: registry.example.com/api
       digest: sha256:DIGEST
   labels:
     - pairs: { env: prod }
       includeSelectors: false
       includeTemplates: true
   configMapGenerator:
     - name: api-config
       behavior: merge
       literals: [LOG_LEVEL=warn]
   patches:
     - path: resources-patch.yaml
       target: { kind: Deployment, name: api }
   ```

4. **Prefer built-in transformers** (`images`, `replicas`, `namespace`, `labels`) to patches. They state intent, and tools can edit them: `kustomize edit set image`.
5. **Pick the patch type for the target** using the rules below.
6. **Pin remote bases** with `?ref=` and a full commit SHA. A branch makes builds change without a commit in your repository.
7. **Post the rendered diff on every pull request**, for all overlays, because a base edit reaches all of them.

## Decisions

- *Built-in kinds*: strategic merge patches. Lists such as `containers` and `env` merge by key (`name`).
- *Custom resources*: Kustomize has no merge keys for them, so a strategic merge patch **replaces the entire list**. Use a JSON 6902 patch, or supply an OpenAPI schema through the `openapi` field.
- *JSON 6902*: it is index-based. Put `op: test` before a change to `/spec/template/spec/containers/0`, so a reordered base fails instead of patching a sidecar. Write `/` inside a key as `~1`.
- *Copying a value between resources*: `replacements`. The older `vars` is deprecated.
- *Many tenants with computed values*: that is templating. Use Helm rather than generating overlays by script.

## Pitfalls

- **`commonLabels` also changes selectors.** Adding it to a live workload fails with an immutable-field error, or leaves a Service selecting nothing. Use `labels` with `includeSelectors: false`.
- **`kubectl -k` embeds its own, older Kustomize.** Run `kubectl version --client` to see it; kubectl 1.33 carries 5.6, for example. Use the same standalone version in CI and in the cluster's GitOps controller.
- **Disabling the name suffix hash** (`disableNameSuffixHash: true`) removes the automatic rollout when config changes. References in custom resources are not rewritten unless configured by `nameReference`, which is the usual reason people disable it.
- **Old generated ConfigMaps accumulate**, since each hash is a new object. `kubectl apply -k` never deletes them; a pruning GitOps controller does, and then a rollback can miss the previous one.
- **`namespace:` does not create the namespace**, and it cannot reach names buried inside annotations, arguments or custom resources.
- **A patch with an explicit `target` that matches nothing is skipped silently** (seen with 5.6), so renaming a Deployment in the base quietly drops the production override. A strategic merge patch without `target` fails with `no resource matches strategic merge patch`; prefer that form for single resources.

## Verify

- `diff` the build output before and after the refactor for each overlay.
- `kustomize build overlays/prod | kubectl diff --server-side -f -` shows only the expected fields against the live cluster.
- Search the production output for non-production hostnames and namespaces.
- Change one literal in the generator and confirm that the Deployment's pod template now references a new name.

## References

- [Declarative management with Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/)
- [Kustomize components example](https://github.com/kubernetes-sigs/kustomize/blob/master/examples/components.md)
- [Kustomize releases](https://github.com/kubernetes-sigs/kustomize/releases)
