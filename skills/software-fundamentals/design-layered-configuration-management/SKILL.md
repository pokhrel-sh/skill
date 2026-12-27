---
name: design-layered-configuration-management
description: Build typed application configuration with explicit precedence, startup validation, provenance and separate handling for secrets and runtime flags. Use when a setting has no effect, "false" is treated as true, production runs with a development default, or nobody can tell where a value came from. Not for keeping environments aligned across deployments; see manage-environment-configuration-parity.
license: MIT
metadata:
  subcategory: design
  technologies: any
  stage: design
  level: mid
  environment: any
  tools: none
  outputs: config schema, precedence order, redacted effective-config output, startup checks
  related: manage-environment-configuration-parity, manage-feature-flag-lifecycle, bootstrap-greenfield-project, redact-sensitive-data-from-logs
  version: '1.0'
  provenance: original
---

# Design layered configuration management

End state: one typed object is built once at startup, any invalid value stops the process with a full list of problems, and an operator can print each effective value with its source.

## Workflow

1. **Inventory reads.** Search for `process.env`, `os.environ`, `os.Getenv`, `System.getenv`, `@Value`. Every hit outside the config module is a setting that skips validation.
2. **Fix one precedence order and document it**, commonly: command-line flag, environment variable, environment-specific file, base file, code default. Check whether the framework already defines one, and use that instead of adding a second.
3. **Classify each setting**, because the mechanisms differ:

   | Kind | Lives in | Changes by |
   |---|---|---|
   | Constant across environments | Code | Commit |
   | Varies per deployment | Environment or file | Redeploy |
   | Secret | Secret manager or mounted file | Rotation without rebuild |
   | Varies per user or during an incident | Flag service | Runtime, audited |

4. **Parse into a schema with units in names**: `timeout_ms`, `max_upload_bytes`. Validate ranges and relations, such as pool size below the database limit.
5. **Fail at startup and report all errors together.** One-at-a-time failures cost a deploy each.
6. **Have no default for anything dangerous.** Database URL, signing key and payment mode must be required. A default that works in development will one day be used in production.
7. **Expose provenance**: a `config print` command or a startup log with key, redacted value and source layer.
8. **Pass the object by injection.** Reading globals at import time makes tests order-dependent.

## Pitfalls

- **Booleans from strings.** `bool("false")` is `True` in Python and `"false"` is truthy in JavaScript. Accept an explicit set and reject the rest.
- **Set but empty.** `PORT=` is a present, empty string, so `os.environ.get("PORT", 8080)` returns `""`. Decide whether empty means unset, once, in the parser.
- **YAML 1.1 surprises.** Unquoted `NO` becomes false, `3.10` becomes `3.1`, and `22:22` becomes 1342 in PyYAML. Quote them, or validate types after loading.
- **Merging lists.** Deep merge replaces lists in some libraries and concatenates in others. Test your override of a list.
- **Build-time inlining.** Bundlers replace `NEXT_PUBLIC_*` and `VITE_*` values while building, so changing the runtime environment does nothing, and anything so prefixed is readable by every visitor.
- **Kubernetes updates.** Environment variables from a ConfigMap never change in a running pod, and `subPath` mounts are not refreshed either. A full volume mount updates after a delay.
- **Environment is not a vault.** Values are inherited by child processes and visible in `docker inspect` and `/proc/PID/environ`; crash reporters may upload them. Prefer mounted files for high-value secrets.
- **`if env == "production"` in code** creates paths that staging never exercises. Name the behaviour as its own setting.

## Verify

- Start with every required value missing. The output names all of them, and the exit code is non-zero.
- Set one key in all layers and confirm the reported source; remove layers one by one.
- Grep the startup log and error reports for a planted secret value.
- A unit test parses each environment's committed file against the schema in CI.

## References

- [The Twelve-Factor App: config](https://12factor.net/config)
- [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
- [Vite env variables](https://vite.dev/guide/env-and-mode)
