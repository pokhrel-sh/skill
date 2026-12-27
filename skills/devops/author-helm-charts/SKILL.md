---
name: author-helm-charts
description: Write and upgrade Helm charts with validated values, stable selectors, safe hooks and predictable upgrades under Helm 3 and 4. Use when an upgrade fails with "field is immutable" or "another operation is in progress", new chart defaults are ignored, CRDs are not updated, or templates render wrong indentation. Not for environment overlays without templating; see layer-kustomize-overlays.
license: MIT
metadata:
  subcategory: gitops
  technologies: helm, kubernetes
  stage: implement
  level: mid
  environment: kubernetes
  tools: helm, kubeconform
  outputs: chart with values schema, rendering tests, upgrade notes
  related: layer-kustomize-overlays, operate-argo-cd-applications, plan-deployment-rollbacks, configure-kubernetes-probes-and-shutdown, sign-artifacts-with-sigstore
  version: '1.0'
  provenance: original
---

# Author Helm charts

End state: bad values fail before anything is applied, any released version upgrades to the next without manual deletion, and the output is the same every time it is rendered.

## Discover

- `helm version` in every place that deploys: CI, laptops and the GitOps controller. Argo CD 3.5 moved from Helm 3 to Helm 4, which renders some `null` values differently.
- `helm history RELEASE` and `helm get values RELEASE` show what is actually installed, which is often not what the repository says.

## Workflow

1. **Freeze the selector labels** on day one: only `app.kubernetes.io/name` and `app.kubernetes.io/instance`. A Deployment's `spec.selector` is immutable, so a chart version or a renamed label in it breaks every upgrade.
2. **Keep `values.yaml` small and typed.** Ship `values.schema.json` with `additionalProperties: false`, at least at the top level, so a misspelt key is an error rather than a silent default. Since Helm 4.3.3, schemas may not `$ref` external files or URLs.
3. **Render structures with one idiom**: `{{- toYaml .Values.resources | nindent 12 }}`. Quote strings with `| quote`; large integers become `1e+06` unless passed through `int64`.
4. **Restart pods on config change** with a template annotation: `checksum/config: {{ include (print $.Template.BasePath "/configmap.yaml") . | sha256sum }}`.
5. **Package CRDs on purpose.** Files in `crds/` are installed once and never upgraded or deleted. For CRDs that evolve, use a separate chart or a documented `kubectl apply --server-side`.
6. **Render and validate in CI** for each supported values file:

   ```bash
   helm lint . --strict -f ci/production.yaml
   helm template rel . -f ci/production.yaml --kube-version 1.38.0 \
     | kubeconform -strict -summary -ignore-missing-schemas
   ```

7. **Publish as an OCI artifact** and deploy by version or digest.

## Decisions: which values survive an upgrade

| Command | Result |
|---|---|
| `helm upgrade` with no `-f` or `--set` | The previous release's values are reused |
| `helm upgrade -f new.yaml` | Chart defaults plus this file; earlier `--set` values are lost |
| `--reuse-values` | Old merged values win, so defaults added in the new chart are missing and templates hit nil pointers |
| `--reset-then-reuse-values` | New defaults, then the old overrides on top |

Passing the full values file on every upgrade avoids the whole question.

## Pitfalls

- **`another operation (install/upgrade/rollback) is in progress`** means a killed client left the release in `pending-upgrade`. Check that nothing is running, then `helm rollback RELEASE LAST_GOOD_REVISION`.
- **Success does not mean healthy.** Without `--wait`, Helm returns once objects are accepted. For CI use `--rollback-on-failure` in Helm 4 (called `--atomic` in Helm 3), which implies waiting.
- **Lists are replaced, never merged.** Overriding one entry of `env` drops the others. Model extensible settings as maps.
- **`randAlphaNum` and `lookup` break GitOps.** The first gives a new password on each render; the second returns an empty map under `helm template`, which is how Argo CD renders.
- **Hook resources are not part of the release.** `helm uninstall` leaves them, and a pre-upgrade migration Job is not undone by `helm rollback`.
- **Releases are stored in Secrets** with a limit of about 1 MiB. Charts that embed large files or dashboards fail with `Too long`.
- **Helm 4 uses server-side apply for new releases only.** Existing ones keep client-side apply until `--server-side=true`, so two clusters with the same chart can report different conflicts.

## Verify

- Install the *previous* published version on a scratch cluster, upgrade to the new one, roll back and upgrade again.
- Render twice and `diff` the results: no difference.
- Pass a values file with a misspelt key. Rendering fails and names it.
- Install two releases in one namespace. No name or selector overlaps.

## References

- [Helm 4 overview](https://helm.sh/docs/overview/)
- [helm upgrade](https://helm.sh/docs/helm/helm_upgrade/)
- [Chart hooks](https://helm.sh/docs/topics/charts_hooks/)
- [Custom resource definitions in charts](https://helm.sh/docs/chart_best_practices/custom_resource_definitions/)
