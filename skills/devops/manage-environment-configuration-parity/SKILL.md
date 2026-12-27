---
name: manage-environment-configuration-parity
description: Keep development, staging and production alike by promoting one artifact, declaring allowed differences and detecting the rest. Use when something works in staging but breaks in production, config keys are missing after a release, environments were edited by hand, or code branches on the environment name. Not for application-side config loading; see design-layered-configuration-management.
license: MIT
metadata:
  subcategory: platform
  technologies: any
  stage: maintain
  level: mid
  environment: any
  tools: jq, diff
  outputs: difference register, config schema check, drift report
  related: design-layered-configuration-management, layer-kustomize-overlays, detect-and-reconcile-infrastructure-drift, provide-ephemeral-preview-environments, manage-cloud-secrets-and-rotation
  version: '1.0'
  provenance: original
---

# Manage environment configuration parity

End state: every difference between environments is listed with a reason, an unlisted difference raises an alert, and a missing setting stops the release rather than the service.

## Discover

Compare what is running, not what is in Git. This prints literal values and marks references without revealing secrets:

```bash
dump() { kubectl --context "$1" -n "$NS" get deploy "$APP" -o json \
  | jq -S '.spec.template.spec.containers[] | {name, image, resources, env: [.env[]? | {name, v: (.value // "ref")}]}'; }
diff <(dump staging) <(dump production)
```

Repeat for database engine version *and parameters*, feature flags, IAM policies, load balancer timeouts, TLS settings and instance types. Incidents come from this second list more often than from environment variables.

## Workflow

1. **Build once and promote by digest.** If staging and production use different builds, staging tested something else. Configuration comes from outside the artifact.
2. **Create the difference register**: setting, value class in each environment, reason, owner. Sort each difference found:
   - *Necessary*: hostnames, credentials, account IDs.
   - *Economic*: size, replica count, retention.
   - *Accidental*: everything else. Remove these.
3. **State the risk of economic differences.** One replica in staging hides session affinity bugs, leader election and rolling update errors. Run at least two of whatever runs as several in production.
4. **Define a schema for configuration** and validate at start-up and in CI for *all* environments. A new required key then fails the pull request, as production does not have it yet.
5. **Deliver the key before the code that needs it.** Add to every environment, deploy the reader, remove old keys last.
6. **Replace environment names in code with capabilities.** `if env == "production"` becomes `payments.mode = live`. The production branch is otherwise a path that is never executed before release.
7. **Detect drift on a schedule** with the comparison above, minus the register, and send the result to the owning team.

## Decisions

| Dimension | Match exactly | May differ |
|---|---|---|
| Engine and major and minor version of data stores | Yes | |
| Isolation level, collation, `sql_mode`, extensions | Yes | |
| Timeouts, body limits, proxy chain | Yes | |
| Data volume | | Yes, but test migrations and query plans on a production-sized, anonymised copy |
| Third-party services | | Sandboxes, with a list of known behaviour differences |
| Local development | | In-process substitutes only if CI runs against the real engine |

## Pitfalls

- **Defaults conceal missing settings.** `getenv("TIMEOUT", "30")` works everywhere, and production silently runs with 30. Use no default for anything that differs by environment.
- **An empty string is not unset.** A missing CI variable is often rendered as `""`, passes a presence check and turns a boolean or URL into nonsense.
- **Copying production settings downward** can point staging at real customers: mail, SMS, payment and webhooks. Block those destinations on the network as well.
- **Feature flags are configuration.** The staging flag service with everything switched on tests a combination that no customer has.
- **Manual console fixes in an incident** become permanent drift. Put "write back to code" in the incident checklist.
- **Certificates and quotas differ quietly.** Cloud accounts have separate service limits, so scale-out works in one and is refused in the other.

## Verify

- The scheduled comparison reports no unregistered difference for two weeks in a row.
- Remove one required key from a copy of the production configuration. CI fails and names the key.
- Change a setting by hand in staging. The drift report shows it within one interval.
- For the last five production-only incidents, record which difference was responsible and check that it is now matched or registered.

## References

- [Dev/prod parity, The Twelve-Factor App](https://12factor.net/dev-prod-parity)
- [Config, The Twelve-Factor App](https://12factor.net/config)
- [kubectl diff](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_diff/)
