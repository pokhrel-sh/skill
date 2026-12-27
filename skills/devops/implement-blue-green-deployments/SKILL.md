---
name: implement-blue-green-deployments
description: Run two complete versions side by side and switch traffic at once, handling shared databases, open connections and background workers. Use when a release needs an instant cutover and switch-back, mixed versions cannot serve together, or old pods still receive requests after a Service switch. Not for gradual percentage rollouts; see implement-canary-analysis.
license: MIT
metadata:
  subcategory: delivery
  technologies: kubernetes, argo-rollouts
  stage: release
  level: senior
  environment: kubernetes
  tools: kubectl, argo rollouts plugin
  outputs: blue-green configuration, switch and switch-back procedure
  related: implement-canary-analysis, plan-deployment-rollbacks, backfill-large-tables-safely, coordinate-graceful-shutdown, configure-cloud-load-balancers
  version: '1.0'
  provenance: original
---

# Implement blue-green deployments

End state: the idle colour is tested at production size with production dependencies, the switch takes seconds, and switching back is equally fast for an agreed period.

## Decisions

| Condition | Choose |
|---|---|
| The two versions must not serve users at the same time (session format, protocol) | Blue-green |
| Failure shows only as a small rise in error rate | Canary, as blue-green exposes everybody at once |
| Capacity for a second full copy is not available | Canary or rolling update |
| The database change is not compatible with the old version | Neither. Split it into expand and contract releases first |

## Workflow

1. **Prove schema compatibility.** Both colours use one database, so the new migration must work with the old code. This decides whether switching back is possible at all.
2. **Divide the workload.** Only request-serving parts can be switched by routing. Queue consumers, schedulers and cron jobs in green start working the moment they are deployed. Keep them in a separate Deployment, or gate them with a flag that follows the active colour.
3. **Configure the switch**, here with Argo Rollouts:

   ```yaml
   strategy:
     blueGreen:
       activeService: api
       previewService: api-preview
       autoPromotionEnabled: false
       scaleDownDelaySeconds: 1800
       prePromotionAnalysis:
         templates: [{ templateName: smoke }]
       postPromotionAnalysis:
         templates: [{ templateName: error-rate }]
   ```

   Two defaults are dangerous: `autoPromotionEnabled` is `true`, and `scaleDownDelaySeconds` is 30, which gives you half a minute to switch back.
4. **Warm green at full size.** Run smoke tests through `previewService`, fill caches and connection pools, and check that database `max_connections` allows both colours together.
5. **Switch, then watch** for as long as it takes your slowest indicator to react.
6. **Retire blue** only after the agreed period. Record this moment, because rollback then becomes a normal deployment.

## Pitfalls

- **Old connections stay on blue.** Changing a Service selector affects new connections only. Keep-alive, HTTP/2, gRPC and WebSocket clients keep talking to blue until they reconnect. Blue must drain: send `Connection: close` or GOAWAY, or cap connection age.
- **A DNS switch is not a switch.** Resolvers and JVMs hold addresses past the TTL, so some traffic continues for hours. Change routing behind a stable address.
- **Writes made by green are seen by blue after a switch-back.** New enum values or JSON fields can crash the old code. Test this direction, not only the forward one.
- **Autoscaling resets.** If green begins at the minimum replica count, full traffic hits an undersized colour. Match the live count first; `previewReplicaCount` saves money during tests, and the controller scales up before promotion.
- **Both colours write to the same metrics.** Without a version label, dashboards average the two and hide a failing green.
- **Client-side assets.** Users holding the old HTML request old hashed files, so publish assets for both versions to shared storage.

## Verify

- Under synthetic load, switch and switch back. Count failed requests and note how long until blue receives none.
- With green active, create records of each new type, return to blue and exercise those records.
- Confirm that exactly one colour's workers consume the queue at each point of the procedure.
- `kubectl argo rollouts get rollout api` shows the previous ReplicaSet still scaled during the retention period.

## Rollback

`kubectl argo rollouts undo api` within the scale-down delay switches back immediately, without repeating the steps. After blue has been scaled down, the same command performs a complete new deployment, so quote the longer time in the runbook.

## References

- [Argo Rollouts blue-green strategy](https://argo-rollouts.readthedocs.io/en/stable/features/bluegreen/)
- [Rollback windows](https://argo-rollouts.readthedocs.io/en/stable/features/rollback/)
- [BlueGreenDeployment pattern](https://martinfowler.com/bliki/BlueGreenDeployment.html)
