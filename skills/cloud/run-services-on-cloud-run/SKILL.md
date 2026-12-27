---
name: run-services-on-cloud-run
description: Configure Cloud Run services for concurrency, scaling, startup, VPC access and safe rollouts. Use on "failed to start and listen on the port defined by PORT=8080", HTTP 429 "no available instance", 504 timeouts, slow first requests, background work that stalls after the response, or too many database connections.
license: MIT
metadata:
  subcategory: gcp
  technologies: gcp, cloud run, docker
  stage: operate
  level: mid
  environment: gcp
  tools: gcloud, docker
  outputs: service configuration, traffic rollout plan
  related: write-efficient-dockerfiles, coordinate-graceful-shutdown, autoscale-compute-with-correct-signals, operate-gke-autopilot-and-standard
  version: '1.0'
  provenance: original
---

# Run services on Cloud Run

End state: concurrency matches what one instance can really handle, scaling limits protect the database, and a new revision takes traffic in steps.

## Workflow

1. **Listen on `0.0.0.0:$PORT`** and build for `linux/amd64`. An image built on an Apple silicon laptop fails with `exec format error`, often reported only as a failure to listen.
2. **Set concurrency from a load test.** The console default is 80. gcloud and Terraform default to 80 *per vCPU* when they first create a service, so two "identical" services can differ. Lower it for CPU-bound or single-threaded handlers; raise it (maximum 1,000) for I/O-bound ones.
3. **Do the connection arithmetic**: maximum instances × pool size per instance must fit under the database limit, with room for two revisions during a rollout.
4. **Choose billing by where work happens.** With request-based billing, CPU is throttled outside requests, so threads, timers and telemetry exporters stall after the response. Use `--no-cpu-throttling` (needs at least 512 MiB), or move the work to Cloud Tasks or a job.
5. **Remove cold starts where they matter** with `--min-instances`. Startup CPU boost is on by default for new services; older ones need `--cpu-boost`.
6. **Add a startup probe.** The default is a TCP check that passes as soon as the port opens, before migrations or model loading finish. Point an HTTP probe at an endpoint that is truthful about readiness.
7. **Use Direct VPC egress for private resources**, on a subnet of `/26` or larger. Plan for twice as many addresses as instances, kept for up to 20 minutes after scale-in, so a full revision swap at 100 instances needs about 400.
8. **Roll out by revision**:

   ```bash
   gcloud run deploy "$SERVICE" --image "$IMAGE" --no-traffic --tag candidate
   curl -fsS "https://candidate---${SERVICE_HOST}/healthz"
   gcloud run services update-traffic "$SERVICE" --to-tags candidate=10
   ```

## Pitfalls

- **A deploy after a traffic split changes nothing visible.** Once traffic is pinned to revisions, later deployments receive none until you run `update-traffic --to-latest`. "My fix isn't live" is usually this.
- **Files are memory.** The root filesystem is in-memory, so temporary files count toward the limit and end in an out-of-memory kill.
- **A request timeout does not stop your code.** The client gets a 504 at 300 seconds by default, while the handler continues and competes with new requests. Pass a deadline down.
- **429 has two meanings.** At the instance maximum it is a limit you set. Below it, requests waited longer than 10 seconds, or 3.5 times the average startup time, whichever is greater, for a new instance.
- **Shutdown allows 10 seconds after SIGTERM.** In the first-generation environment, a process that does not trap the signal ends immediately.
- **`latest` in an environment-variable secret is resolved per instance at startup.** After a rotation, instances of one revision hold different values. Pin a version, or mount the secret as a volume.
- **Cloud NAT with Direct VPC egress can delay the first outbound connection** by 30 seconds or more on a new instance. Test startup calls to external APIs.

## Verify

- Load the service to twice its expected peak and compare instance count, `container/max_request_concurrencies` and p95 latency before and after a concurrency change.
- Deploy a revision that never opens its port. The previous revision keeps serving.
- Send SIGTERM to the container locally and confirm that in-flight work completes within 10 seconds.
- `gcloud run services describe "$SERVICE" --format='yaml(status.traffic)'` matches the intended split.

## Rollback

`gcloud run services update-traffic "$SERVICE" --to-revisions "$PREVIOUS=100"` takes effect in seconds and needs no rebuild. Record the previous revision name before each rollout.

## References

- [Container runtime contract](https://docs.cloud.google.com/run/docs/container-contract)
- [Maximum concurrent requests](https://docs.cloud.google.com/run/docs/about-concurrency)
- [Billing settings](https://docs.cloud.google.com/run/docs/configuring/billing-settings)
- [Direct VPC egress](https://docs.cloud.google.com/run/docs/configuring/vpc-direct-vpc)
