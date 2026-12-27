---
name: orchestrate-local-stacks-with-docker-compose
description: Build a Docker Compose development stack that starts in the right order, reloads code quickly and behaves the same for every developer. Use when the app starts before the database is ready, init scripts do not run, node_modules is stale after a rebuild, env values are not picked up, or override files merge unexpectedly.
license: MIT
metadata:
  subcategory: containers
  technologies: docker-compose, docker
  stage: implement
  level: junior
  environment: local development
  tools: docker compose
  outputs: compose.yaml, override and profile layout, one-command startup
  related: design-one-command-local-setup, configure-dev-containers, run-integration-tests-with-testcontainers, manage-environment-configuration-parity, provide-ephemeral-preview-environments
  version: '1.0'
  provenance: original
---

# Orchestrate local stacks with Docker Compose

End state: a fresh clone reaches a working, seeded stack with one command, and code edits show up without rebuilding images by hand.

## Workflow

1. **Render what Compose really sees** before editing: `docker compose config`. It resolves interpolation, overrides and profiles, and most "ignored setting" reports end here. It prints secrets, so do not paste it.
2. **Gate on health, not on start.** The short form of `depends_on` waits only for the container to exist.

   ```yaml
   services:
     db:
       image: postgres:18
       environment:
         POSTGRES_PASSWORD: dev
       healthcheck:
         test: ["CMD-SHELL", "pg_isready -U postgres -h 127.0.0.1"]
         interval: 10s
         start_period: 30s
         start_interval: 1s
     migrate:
       build: .
       command: ["./migrate", "up"]
       depends_on:
         db: { condition: service_healthy }
     api:
       build: .
       depends_on:
         db: { condition: service_healthy, restart: true }
         migrate: { condition: service_completed_successfully }
   ```

   `start_interval` needs Docker Engine 25 or later. It polls every second during start-up and then falls back to `interval`.
3. **Check over TCP.** During first initialisation the Postgres image runs a temporary server on the Unix socket only, so `pg_isready` without `-h` reports ready, and the server then restarts.
4. **Choose the reload mechanism.** `develop.watch` with `sync`, plus `rebuild` on the lockfile, avoids slow bind mounts on macOS and Windows. Start it with `docker compose up --watch`.
5. **Put optional services behind `profiles`** so the default `up` stays light.
6. **Publish one entry point**: `docker compose up --wait` returns only when services are healthy, which also suits CI.

## Decisions

- *`.env` or `env_file`*: `.env` fills `${VAR}` inside the YAML. It is not passed to containers. `env_file` and `environment` are.
- *Override files*: `compose.override.yaml` loads automatically only when no `-f` is given. As soon as CI names a file, the override is gone, which is usually what you want there.
- *Bind address*: publish `127.0.0.1:5432:5432`. The bare `5432:5432` listens on all interfaces and bypasses `ufw` rules on Linux.

## Pitfalls

- **Init scripts run once.** Files in `/docker-entrypoint-initdb.d` execute only on an empty data directory. After editing them, remove the volume with `docker compose down -v`, which deletes local data.
- **`ports` and `volumes` lists append across files.** An override that "changes" a port publishes both. Use the `!override` tag to replace, or `!reset` to clear.
- **Stale `node_modules` after a rebuild** comes from an anonymous volume that Compose carries over to the new container. Use `docker compose up --build --renew-anon-volumes`.
- **`localhost` inside a container is that container.** Use the service name and the *container* port, not the published one. To reach the host on Linux, add `extra_hosts: ["host.docker.internal:host-gateway"]`.
- **Shell variables beat `.env`.** One developer with `API_URL` exported gets different results from the same files.
- **Changing `POSTGRES_PASSWORD` later has no effect** on an existing volume, so authentication fails although the file looks right.

## Verify

- On a clean checkout with volumes removed, `docker compose up --build --wait` exits 0.
- Repeat it immediately. The second start succeeds without touching data.
- Restart `db` alone using `docker compose restart db` and check that `api` recovers.
- Compare `docker compose config --hash='*'` between two machines that behave differently.

## References

- [Control startup order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Merge Compose files](https://docs.docker.com/reference/compose-file/merge/)
- [Compose Watch](https://docs.docker.com/compose/how-tos/file-watch/)
- [Environment variable precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
