---
name: run-services-on-ecs-fargate
description: Configure Amazon ECS services on Fargate so deployments are fast, drain cleanly and roll back alone. Use when tasks stop with ResourceInitializationError or CannotPullContainerError, when deploys hang for many minutes or drop requests, when health checks kill slow starters, or when moving containers to AWS without Kubernetes.
license: MIT
metadata:
  subcategory: aws
  technologies: aws, ecs, fargate, docker
  stage: operate
  level: mid
  environment: aws
  tools: aws cli, docker
  outputs: task definition, service configuration, deployment rollback setup
  related: configure-cloud-load-balancers, coordinate-graceful-shutdown, autoscale-compute-with-correct-signals, implement-blue-green-deployments
  version: '1.0'
  provenance: original
---

# Run services on ECS Fargate

End state: a bad image rolls itself back, a good one finishes in a few minutes, and scale-in never cuts a live request.

## Discover

- `aws ecs describe-services --cluster "$C" --services "$S" --query 'services[0].events[:10]'` explains most stuck deployments in plain words.
- `aws ecs describe-tasks` on a stopped task gives `stoppedReason` and the container exit code. ECS discards stopped tasks after about an hour, so also send task state events to a log group.

## Workflow

1. **Separate the two roles.** The *execution* role pulls the image, reads injected secrets and writes logs. The *task* role is what your code uses. An S3 error in application code is never fixed on the execution role.
2. **Set `runtimePlatform.cpuArchitecture`** to match the image. An ARM image on the x86 default exits at once with `exec format error`.
3. **Make shutdown work.** Use the exec form of `ENTRYPOINT`, because a shell as PID 1 swallows SIGTERM. Then line the timers up: the application's drain time, below `stopTimeout` (default 30 s, maximum 120 s on Fargate).
4. **Shorten target deregistration.** The load balancer default is 300 seconds, which accounts for most "slow" rolling deployments. For short requests, use a little more than your longest request.
5. **Set `healthCheckGracePeriodSeconds`** above the slowest cold start. Without it, target health failures kill tasks while they boot, and the service loops forever.
6. **Turn on the deployment circuit breaker with rollback.** Its default threshold is half the desired count, clamped between 3 and 200 failed tasks. Lower it with `thresholdConfiguration` when three slow failures take too long.
7. **Leave room to roll.** With `desiredCount` 1, keep `minimumHealthyPercent` at 100 and `maximumPercent` at 200, so the new task starts before the old one stops.
8. **Consider native blue/green** for services that need a test listener or a bake period. Behind a Network Load Balancer, each traffic-shift stage takes about 10 extra minutes.

## Pitfalls

- **`ResourceInitializationError` is usually networking.** A private subnet needs a path to ECR, S3, CloudWatch Logs and, if used, Secrets Manager, through NAT or endpoints. A public subnet needs `assignPublicIp`.
- **Injected secrets are read once, at task start.** Rotation does nothing until you force a new deployment.
- **Fargate Spot does not fall back to on-demand.** Set a base on `FARGATE` for the capacity you cannot lose, and handle the two-minute SIGTERM warning.
- **Log delivery defaults to non-blocking**, so a log outage drops lines rather than stalling the application. Set `mode: blocking` explicitly for audit logs, and accept the coupling.
- **Fargate retires tasks for patching.** You cannot opt out. A single-task service with no headroom has an outage on AWS's schedule.
- **Ephemeral storage is 20 GiB including the image.** Raise `ephemeralStorage` (up to 200 GiB) before blaming the application for "no space left on device".

## Verify

- Deploy an image that exits immediately. The service returns to the previous revision without a human.
- Hold a steady load during a normal deployment and count 5xx responses. The target is zero.
- Stop one task by hand and check its log for your own shutdown message before exit. Exit code 137 means it was killed.

## References

- [Deployment circuit breaker](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-circuit-breaker.html)
- [Fargate task definition parameters](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-tasks-services.html)
- [CannotPullContainer errors](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_cannot_pull_image.html)
- [Fargate capacity providers](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-capacity-providers.html)
