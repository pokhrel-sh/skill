---
name: run-integration-tests-with-testcontainers
description: Run integration tests against real databases, brokers and caches in disposable containers with correct readiness checks, sharing and CI setup. Use when tests get connection refused although the container is up, containers restart for every class, tests work on a laptop but not in Docker-based CI, or an in-memory H2 or SQLite hides engine differences. Not for test isolation and migration checks on the database; see test-database-code-and-migrations.
license: MIT
metadata:
  subcategory: integration
  technologies: testcontainers, docker, java, python, go
  stage: test
  level: mid
  environment: docker
  tools: docker, testcontainers
  outputs: shared container setup, readiness strategy, ci configuration
  related: test-database-code-and-migrations, test-message-driven-systems, speed-up-slow-test-suites, stub-external-http-services
  version: '1.0'
  provenance: original
---

# Run integration tests with Testcontainers

End state: one container per dependency per test process, pinned to the production version, ready before the first query, and removed even when the run is killed.

## Workflow

1. **Pin the image to the production minor version**, including extensions. `postgres:latest` changes under you and tests an engine you do not run.
2. **Use the module for the dependency** when there is one; its readiness check is already right. With a generic container, choose the wait yourself. The official Postgres image starts a temporary server for init scripts, stops it and starts again, so "database system is ready to accept connections" appears **twice** on first start. Wait for the second occurrence, or for a successful query.
3. **Read the address at run time**: `getHost()` plus `getMappedPort(5432)`. A hard-coded `localhost` fails when the Docker daemon is remote or the tests themselves run in a container.
4. **Share one instance per process** with the singleton pattern: start it in a static initialiser and never call `stop()`. The Ryuk sidecar removes it when the process ends.
5. **Isolate by data, not by container**: a database, schema, topic or key prefix per worker.
6. **Trade durability for speed** in throwaway databases: Postgres with `-c fsync=off -c synchronous_commit=off -c full_page_writes=off`, and a tmpfs data directory if memory allows.
7. **Prepare CI**: pull images in a separate step, so that a registry limit is reported as such. Pull timeout (120 s by default in Java) and startup timeout (60 s) are different settings.

## Decisions

| Need | Choice |
|---|---|
| Suite runs on every commit | Singleton containers |
| Tight local loop | `withReuse(true)` plus `TESTCONTAINERS_REUSE_ENABLE=true`. Experimental, never cleaned up, not for CI |
| Test breaks or restarts the dependency | A private container for that class |
| Two containers talk to each other | Shared network, using the alias and the **internal** port, not the mapped one |
| CI forbids privileged containers | `TESTCONTAINERS_RYUK_DISABLED=true`, only on runners destroyed after the job |

## Pitfalls

- **`@Container` on a static field stops the container after each class.** Spring caches its application context across classes, so the second class reuses a pool that points to a dead port. The symptom is connection refused only when several classes run. Use the singleton pattern.
- **Non-static `@Container`** starts a new instance for every test method.
- **A listening port is not readiness.** Docker's proxy can accept the connection before the service does.
- **Upgrading to Testcontainers for Java 2.x**: module artifacts gained a `testcontainers-` prefix and JUnit 4 support went away. A missing class after the bump is usually this.
- **ARM laptops** running amd64-only images are emulated, and timeouts follow. Check with `docker image inspect --format '{{.Architecture}}' IMAGE`.
- **Skipping when Docker is absent** (`disabledWithoutDocker = true`) makes a broken CI runner green.

## Verify

- `docker ps` during the run shows one container per dependency per worker.
- Kill the test process with SIGKILL. Within about a minute no labelled container remains: `docker ps -q --filter label=org.testcontainers`.
- Run the suite 20 times from a cold image cache with no readiness failure.
- CI prints the number of integration tests executed, and it is not zero.

## References

- [Startup and wait strategies](https://java.testcontainers.org/features/startup_and_waits/)
- [Singleton containers](https://java.testcontainers.org/test_framework_integration/manual_lifecycle_control/)
- [Reusable containers](https://java.testcontainers.org/features/reuse/)
