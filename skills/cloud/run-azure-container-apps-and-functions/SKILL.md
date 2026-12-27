---
name: run-azure-container-apps-and-functions
description: Choose between Azure Container Apps and Azure Functions and configure scaling, timeouts, networking and deployments for them. Use when an app scales to zero and never wakes, when HTTP calls die at 230 or 240 seconds, when jobs are killed on scale-in, or when leaving the retiring Linux Consumption plan.
license: MIT
metadata:
  subcategory: azure
  technologies: azure, azure container apps, azure functions, keda
  stage: operate
  level: mid
  environment: azure
  tools: azure cli, functions core tools
  outputs: hosting choice, scale rules, revision or update strategy
  related: run-services-on-cloud-run, tune-aws-lambda-cold-starts-and-concurrency, coordinate-graceful-shutdown, design-serverless-application-architecture
  version: '1.0'
  provenance: original
---

# Run Azure Container Apps and Functions

End state: each workload has a host chosen for its trigger and run time, a scale rule that can wake it, and a deployment method that does not kill work in progress.

## Decisions

| Condition | Host |
|---|---|
| Event triggers with bindings, short code, per-function scaling | Functions on Flex Consumption |
| Your own image, sidecars, several ports or Dapr | Container Apps |
| Finite tasks, scheduled or per event | Container Apps jobs |
| Windows runtime, or features Flex lacks | Functions Premium |

Flex Consumption is Linux only. The older Linux Consumption plan gets no new language versions and retires on 30 September 2028.

## Workflow

1. **Give every scale-to-zero container app a rule that can wake it.** With ingress disabled and neither a minimum replica nor a custom rule, it goes to zero and has no way back. CPU and memory rules cannot start the first replica either.
2. **Set `minReplicas` to at least 1**, or 2 or more across zones, for anything user-facing. The default range is 0 to 10.
3. **Tune the HTTP rule.** The default target is 10 concurrent requests per replica, computed from requests in the last 15 seconds divided by 15. That is low for an asynchronous API and high for a CPU-heavy one.
4. **Move long HTTP work to a queue.** Container Apps ingress ends requests at 240 seconds and HTTP-triggered functions at 230 seconds, whatever `functionTimeout` says. Return 202 and a status URL.
5. **Handle SIGTERM.** Containers get 30 seconds by default before SIGKILL. A queue worker should stop taking messages at once and settle or abandon what it holds.
6. **Check the subnet.** A workload-profiles environment needs a dedicated subnet of at least `/27`; the legacy consumption-only type needs `/23`. Flex uses about 40 addresses per app through shared gateways, rather than one per instance.
7. **Pick a deployment method.** In Container Apps, use multiple-revision mode with a label URL for smoke tests, then move traffic weights. In Flex, the default "recreate" strategy terminates running executions; rolling updates drain them, but check whether they are still in preview.

## Pitfalls

- **Scale-in waits 300 seconds, but only from the last replica to zero.** Above that, the 300-second stabilisation window governs. Tuning `cooldownPeriod` to calm oscillation between 5 and 10 replicas does nothing.
- **Multiple-revision mode leaves old revisions running.** Each active one honours `minReplicas` and is billed, and queue-driven revisions keep competing for messages with old code.
- **Changing a Container Apps secret creates no revision.** Restart or redeploy, unless it is an unversioned Key Vault reference, which refreshes within about 30 minutes.
- **HTTP functions scale together; most others scale alone.** On Flex, a CPU-heavy HTTP function affects its HTTP neighbours but not a queue function in the same app.
- **The configured maximum may be unreachable.** Regional memory quota is shared by all Flex apps in the subscription and caps scale-out without an error in your configuration.

## Verify

- Leave the app idle for 10 minutes, send one message or request, and record the time to first response.
- `az containerapp revision list -n "$APP" -g "$RG" -o table` shows only revisions you mean to run.
- Deploy during a long queue job. The message is processed exactly once in effect, or returns to the queue.
- Call an endpoint that sleeps for 250 seconds and confirm the client sees a clean 202, not a gateway timeout.

## References

- [Scaling in Container Apps](https://learn.microsoft.com/en-us/azure/container-apps/scale-app)
- [Flex Consumption plan](https://learn.microsoft.com/en-us/azure/azure-functions/flex-consumption-plan)
- [Functions hosting and timeouts](https://learn.microsoft.com/en-us/azure/azure-functions/functions-scale)
- [Flex Consumption site updates](https://learn.microsoft.com/en-us/azure/azure-functions/flex-consumption-site-updates)
