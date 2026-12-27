---
name: write-efficient-dockerfiles
description: Write Dockerfiles that rebuild fast, keep secrets out and run correctly as PID 1, using BuildKit cache mounts, multi-stage builds and build checks. Use when every code change reinstalls dependencies, a build needs a private registry token, or containers ignore SIGTERM. Not for reducing final size; see shrink-container-images.
license: MIT
metadata:
  subcategory: containers
  technologies: docker, buildkit
  stage: implement
  level: mid
  environment: any
  tools: docker buildx
  outputs: Dockerfile, dockerignore file, cache configuration
  related: shrink-container-images, build-multi-architecture-images, speed-up-ci-pipelines, harden-container-runtime, make-builds-reproducible
  version: '1.0'
  provenance: original
---

# Write efficient Dockerfiles

End state: an edit to application source re-runs only the compile and copy steps, no credential survives in any layer, and `docker stop` ends the process promptly.

## Workflow

1. **Declare the frontend** on the first line with `# syntax=docker/dockerfile:1`, so `--link`, heredocs and newer mounts work whatever the daemon's age.
2. **Write `.dockerignore` before anything else.** Exclude `.git`, `node_modules`, build output and `.env*`. An unignored `.git` changes with every commit and invalidates `COPY . .`.
3. **Order by rate of change**: base, system packages, dependency manifests, dependency install, source, build.
4. **Use mounts instead of layers** for caches and secrets:

   ```dockerfile
   # syntax=docker/dockerfile:1
   FROM node:24-slim AS deps
   WORKDIR /app
   COPY package.json package-lock.json ./
   RUN --mount=type=cache,target=/root/.npm \
       --mount=type=secret,id=npmrc,target=/root/.npmrc \
       npm ci

   FROM deps AS build
   COPY . .
   RUN npm run build && npm prune --omit=dev

   FROM node:24-slim
   WORKDIR /app
   COPY --from=build --chown=node:node /app/dist ./dist
   COPY --from=build --chown=node:node /app/node_modules ./node_modules
   USER node
   CMD ["node", "dist/server.js"]
   ```

   Build with `docker build --secret id=npmrc,src="$HOME/.npmrc" .`.
5. **Use exec form** for `ENTRYPOINT` and `CMD`. Shell form makes `/bin/sh` PID 1, which does not forward SIGTERM, so the stop ends with SIGKILL after 10 seconds.
6. **Pin the base** by tag plus digest, and let a dependency bot raise the digest.
7. **Lint** with `docker build --check .`, which evaluates the file without building it.

## Decisions

- *Cache mount or layer cache*: layer cache skips the step entirely; a cache mount makes the step cheaper when it must run. Use both for package installs.
- *`COPY --link`*: helps when the base changes often, since layers are reused without the parent. It cannot see the parent's files, so symlinked destinations are replaced by real directories and user names in `--chown` do not resolve. Pass numeric IDs.
- *`ADD` or `COPY`*: `ADD --checksum=sha256:... URL` for verified downloads, `COPY` for everything else.

## Pitfalls

- **Cache mounts are not exported.** `type=gha` and `type=registry` caches store layers only, so on ephemeral CI runners `/root/.npm` starts empty each time. Depend on layer order there.
- **`ARG` values leak and invalidate.** They appear in `docker history` and in `mode=max` provenance, and changing one invalidates every `RUN` after its declaration. Put a `GIT_SHA` argument last.
- **An `ARG` before `FROM` is out of scope inside stages.** Redeclare it without a value, or it expands to nothing.
- **Heredoc `RUN <<EOF` returns only the last command's status.** Start it with `set -e`.
- **`apt-get update` in its own layer** is cached for months, then `install` asks for package versions the mirror has deleted, giving 404s. Keep both in one `RUN`.
- **`HEALTHCHECK` does nothing in Kubernetes**, which uses only its own probes.

## Verify

- Build, touch one source file, rebuild with `--progress=plain`. The dependency step says `CACHED`.
- `docker history --no-trunc IMAGE | grep -iE 'token|secret|password'` returns nothing.
- `time docker stop CONTAINER` finishes well below 10 seconds, and exit code is not 137.
- Run `docker run --rm IMAGE id -u` and confirm a non-zero user ID.

## References

- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/)
- [Optimize cache usage in builds](https://docs.docker.com/build/cache/optimize/)
- [Build secrets](https://docs.docker.com/build/building/secrets/)
- [Build checks](https://docs.docker.com/reference/build-checks/)
