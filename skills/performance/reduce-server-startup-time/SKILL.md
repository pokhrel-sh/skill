---
name: reduce-server-startup-time
description: Shorten the time from process start to serving at full speed for backend services, covering boot, readiness and warm-up. Use when deploys or rollbacks take too long, when autoscaled pods arrive after the spike, when Kubernetes kills slow-starting containers with liveness failures, or when the first requests after a restart are slow. Not for functions; see tune-aws-lambda-cold-starts-and-concurrency.
license: MIT
metadata:
  subcategory: startup
  technologies: java, nodejs, python, kubernetes
  stage: optimize
  level: senior
  environment: kubernetes, backend service
  tools: kubectl, java, strace
  outputs: startup timeline, faster boot, probe settings, before and after timings
  related: tune-aws-lambda-cold-starts-and-concurrency, reduce-cli-startup-time, shrink-container-images, autoscale-kubernetes-workloads-and-nodes, prevent-cache-stampedes
  version: '1.0'
  provenance: original
---

# Reduce server startup time

Split "slow to start" into four intervals and work on the longest: scheduling and image pull, process boot to listening, listening to ready, ready to full speed.

## Baseline

Take ten starts under production CPU limits, and record median and worst for each interval:

- Pull and scheduling: `kubectl get events --field-selector involvedObject.name=$POD`
- Boot: container start to the first successful readiness probe
- Warm-up: time until p95 falls to its steady value

A laptop start is no substitute. A JVM that boots in 6 s on eight cores can take a minute with a limit of 500 millicores, because class loading and JIT compilation compete for the same quota.

## Workflow

1. **Give start-up more CPU.** Remove the CPU limit, raise it, or use in-place resize where the cluster supports it. Check `nr_throttled` in the container's `cpu.stat`. This often beats all code changes.
2. **Trace the boot.** Log elapsed time at each phase. Spring: `BufferingApplicationStartup` with the `startup` actuator endpoint. Python: `-X importtime`. Node: `--cpu-prof`. For anything: `strace -f -r -e trace=%network,openat`.
3. **Remove waits.** Typical finds are DNS or metadata lookups that time out, secrets fetched one by one, schema migrations at boot, and retries with fixed sleeps. Migrations belong in a separate job.
4. **Run independent initialisation in parallel**, and make optional things lazy.
5. **Reuse previous work**:
   - JVM: class-data sharing archives (`-XX:ArchiveClassesAtExit`, JDK 13 and later), or the ahead-of-time cache. In JDK 25: run once with `-XX:AOTCacheOutput=app.aot`, then start with `-XX:AOTCache=app.aot`.
   - Python: ship compiled `.pyc` files in the image when the file system is read-only.
   - Node 22.8 and later: `NODE_COMPILE_CACHE`.
6. **Warm before ready.** Send synthetic requests through the hottest paths, fill connection pools, and only then report readiness.
7. **Fix the probes.** A `startupProbe` holds off liveness until boot completes:

   ```yaml
   startupProbe:
     httpGet: { path: /healthz, port: 8080 }
     periodSeconds: 2
     failureThreshold: 60
   readinessProbe:
     httpGet: { path: /ready, port: 8080 }
     periodSeconds: 2
   ```

   `periodSeconds` defaults to 10, which alone adds 5 s on average before traffic arrives.

## Decisions

- **Native image** (GraalVM): starts in fractions of a second and uses less memory, but builds slowly, needs reflection configuration, and may peak lower. It fits scale-to-zero more than steady services.
- **Cannot get under the time a spike allows?** Keep spare replicas or scale on a leading signal such as queue depth.

## Pitfalls

- **Lazy initialisation everywhere** moves the cost to the first user and hides configuration errors until traffic hits them.
- **Ready before warm** causes a latency spike on each deploy that looks like a network fault.
- **Many instances starting at once** hammer the database with pool creation and cold cache misses. Limit surge and add jitter.
- **An AOT or CDS archive built with another JDK build or class path** is silently ignored. Log its use.

## Verify

- Same ten-start measurement before and after, per interval, at production limits.
- p95 of the first 100 requests to a new pod is within a small multiple of steady state.
- A rollout under load produces no errors and no visible latency bump; time a rollback too.
- Cut a dependency off at boot. The service fails quickly with a clear message instead of hanging.

## References

- [JEP 514: ahead-of-time command-line ergonomics](https://openjdk.org/jeps/514)
- [Kubernetes: configure liveness, readiness and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Spring Boot: application startup tracking](https://docs.spring.io/spring-boot/reference/features/spring-application.html#features.spring-application.startup-tracking)
