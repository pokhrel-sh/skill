---
name: configure-spring-boot-for-production
description: Set the Spring Boot defaults that hurt in production, covering open-in-view, connection pools, probes, actuator exposure, timeouts, forwarded headers and container memory. Use when requests stall with "HikariPool-1 - Connection is not available", when a database outage restarts every pod, when redirects use http behind a proxy, or before a first production release or a move to Boot 4. Not for query tuning; see tune-hibernate-jpa-fetching.
license: MIT
metadata:
  subcategory: frameworks
  technologies: spring-boot, java
  stage: release
  level: mid
  environment: backend service, containers
  tools: maven, gradle, curl
  outputs: production configuration, probe setup, startup and load checks
  related: tune-hibernate-jpa-fetching, configure-kubernetes-probes-and-shutdown, adopt-java-virtual-threads, tune-jvm-garbage-collectors, coordinate-graceful-shutdown
  version: '1.0'
  provenance: original
---

# Configure Spring Boot for production

End state: every pool, queue and timeout has a chosen value, management endpoints reveal nothing useful to an attacker, and a failing dependency degrades the service without restarting it.

## Discover

- Version: `./mvnw dependency:list | grep spring-boot-starter`. Names moved in 4.x. On upgrades add `spring-boot-properties-migrator` temporarily; it reports renamed keys at startup.
- Effective values: run once with `--debug`, or read `/actuator/configprops` locally.

## Workflow

1. **Apply the baseline**:

   ```yaml
   spring:
     jpa:
       open-in-view: false
       hibernate:
         ddl-auto: validate
     datasource:
       hikari:
         maximum-pool-size: 15
         connection-timeout: 3000
         leak-detection-threshold: 20000
     http:
       clients:
         connect-timeout: 2s
         read-timeout: 5s
     lifecycle:
       timeout-per-shutdown-phase: 20s
   management:
     server:
       port: 8081
     endpoints:
       web:
         exposure:
           include: health,prometheus
     endpoint:
       health:
         probes:
           add-additional-paths: true
   ```

2. **Turn off `open-in-view`** early. It is on by default and holds a database connection for the entire request, including calls to other services. Fix the `LazyInitializationException` errors this exposes with fetch plans.
3. **Relate threads to connections.** Tomcat runs 200 threads against Hikari's 10 connections, and each waits up to 30 seconds. A shorter `connection-timeout` turns a silent stall into a visible error.
4. **Probe the port that serves traffic.** With a separate management port, `/actuator/health/liveness` can be healthy while the main connector is stuck. `add-additional-paths` publishes `/livez` and `/readyz` on the main port.
5. **Keep liveness free of dependencies.** Adding the database there makes Kubernetes restart every instance during a database outage. Consider readiness carefully too: a shared dependency takes all pods out together.
6. **Size the heap for the container.** The JVM uses 25% of the memory limit by default. Start at `-XX:MaxRAMPercentage=70`, and leave the rest for metaspace, threads and buffers.
7. **Trust forwarded headers only behind a proxy that overwrites them.** From 4.2 the key is `server.request.header.forwarded.strategy`; setting it together with the old `server.forward-headers-strategy` fails startup.

## Decisions

- **Virtual threads** (`spring.threads.virtual.enabled=true`) help blocking I/O workloads. They also remove the 200-thread ceiling that was protecting the connection pool and downstream services, so add explicit concurrency limits.
- **Graceful shutdown** is already the default in current versions. Check that the phase timeout is shorter than the platform's grace period.

## Pitfalls

- **`exposure.include: "*"`** publishes `env`, `heapdump` and `loggers`. A heap dump contains live credentials.
- **Self-invocation skips proxies.** Calling a `@Transactional`, `@Async` or `@Cacheable` method from the same class does nothing.
- **`RestTemplate` built with `new`** ignores the client timeouts above and has none of its own. Use the injected `RestClient.Builder`.
- **On 4.2, buildpack images can fail at startup** with a missing `EnvironmentPostProcessor` class. Set `BP_SPRING_CLOUD_BINDINGS_DISABLED=true` at build time until the buildpack catches up.
- **`spring-boot-starter-amqp` changed meaning in 4.2** to generic AMQP 1.0. RabbitMQ users on 0.9 need `spring-boot-starter-rabbitmq`.
- **WebFlux multipart limits appeared in 4.2**: 1 MB per part on disk and 50 parts.

## Verify

- Block the database in staging: `/livez` stays 200, requests fail within the connection timeout, and no pod restarts.
- From outside the cluster, `curl` each actuator path and expect 404 or a refused connection.
- Compare `hikaricp_connections_pending` and Tomcat busy threads in a load test; pending should return to zero.
- Check that generated redirect URLs use `https`.

## References

- [Common application properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [Actuator Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes)
- [Spring Boot 4.2 release notes](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.2-Release-Notes)
- [HikariCP pool sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing)
