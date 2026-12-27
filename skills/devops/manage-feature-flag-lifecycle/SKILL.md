---
name: manage-feature-flag-lifecycle
description: Introduce, roll out, observe and remove feature flags so they stay consistent within a request, fail to a safe value and do not pile up. Use when flags are stale, users see a feature flicker on and off, the flag service is a startup dependency, or a percentage rollout includes the wrong people. Not for infrastructure-level traffic splitting; see implement-canary-analysis.
license: MIT
metadata:
  subcategory: delivery
  technologies: openfeature
  stage: maintain
  level: mid
  environment: any
  tools: none
  outputs: flag registry, evaluation wrapper, removal plan
  related: implement-canary-analysis, plan-deployment-rollbacks, remove-dead-code-safely, design-graceful-degradation, design-layered-configuration-management
  version: '1.0'
  provenance: original
---

# Manage the feature flag lifecycle

End state: every flag has an owner, a type and an end date; evaluation is consistent and survives an outage of the flag service; and finished flags leave the code.

## Decisions

| Type | Lifetime | Safe default | Who changes it |
|---|---|---|---|
| Release | Days to weeks | Old behaviour | Delivery team |
| Experiment | Until the planned sample size | Control | Experiment owner |
| Operational or kill switch | Permanent, tested regularly | The degraded but working path | On-call |
| Entitlement | Permanent | No access | Product or billing. Really authorisation data, so keep it out of the flag tool if you can |

If a flag fits two rows, split it. A release flag that quietly becomes a kill switch is never removed and never tested.

## Workflow

1. **Register before use**: key, owner, type, creation date, removal date, both behaviours in one sentence each. CI rejects unregistered keys.
2. **Branch once, as high as possible.** Evaluate at the entry point and pass the decision or the chosen implementation down. Ten scattered checks of one flag give ten chances to disagree.
3. **Evaluate once per request** and store the results in the request context. Pass them to downstream services in a header if they must agree, or a mid-request change leaves half an order in each format.
4. **Bucket by a stable identifier**: `hash(flag_key + ":" + unit_id) mod 10000`. Including the key stops the same unlucky users from getting every new feature first. Choose the unit (user, account, device) by who would notice an inconsistency.
5. **Keep evaluation local.** Use a provider with an in-memory ruleset, updated in the background, and a file bundled with the build for a cold start without network.
6. **Roll out by risk**: staff, 1%, 10%, 50%, 100%, with a named metric at each step. Emit the flag value as an attribute on traces and errors, or you will not be able to connect a regression to it.
7. **Remove on schedule.** Delete the losing branch, the check, the tests of the old path and lastly the entry in the flag service, in that order.

## Pitfalls

- **Deleting the flag in the service first** makes old clients fall back to the coded default, often the *old* behaviour, for everyone at once.
- **Reusing a key.** A new feature with an old name inherits forgotten targeting rules and old application versions that still read it. Never reuse one.
- **Raising 10% to 20% must keep the first 10%.** Range-based bucketing does this; random assignment per session does not, and appears to users as flicker.
- **Boolean defaults differ by call site.** `get("x", true)` in one file and `false` in another split behaviour exactly during an outage. Generate typed accessors from the registry.
- **Client-side flags are public.** Names, rules and unreleased features are visible in the browser bundle or network tab.
- **A flag cannot undo data.** Once the new path has written the new format, turning it off needs an old path that can read it.
- **Flag changes are deployments** without review. Require an approval and an audit entry for production, and show changes on the same timeline as releases.

## Verify

- Block the flag service and restart the application. It starts, and each flag resolves to its registered default.
- Run the test suite with all release flags off, all on, and in the current production combination. All combinations are not feasible, but these three are.
- Exercise each kill switch in production-like conditions every quarter and record the time to effect.
- Search the code for keys absent from the registry, and the registry for keys absent from the code. Both lists are empty.
- Track the count of release flags past their removal date; it falls month over month.

## References

- [OpenFeature specification](https://openfeature.dev/specification/)
- [Feature toggles, Pete Hodgson](https://martinfowler.com/articles/feature-toggles.html)
- [OpenTelemetry feature flag conventions](https://opentelemetry.io/docs/specs/semconv/feature-flags/)
