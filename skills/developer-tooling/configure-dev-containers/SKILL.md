---
name: configure-dev-containers
description: Configure devcontainer.json so contributors, Codespaces and CI share one working environment with fast starts, correct file ownership and no baked-in secrets. Use when files created in the container belong to root, node_modules is slow on macOS, postCreateCommand silently skips later steps, or a container works in VS Code but not in CI.
license: MIT
metadata:
  subcategory: environments
  technologies: docker, devcontainers, vscode, github codespaces
  stage: implement
  level: mid
  environment: docker
  tools: devcontainer cli, docker
  outputs: devcontainer.json, feature lockfile, prebuilt image workflow
  related: design-one-command-local-setup, write-efficient-dockerfiles, orchestrate-local-stacks-with-docker-compose, build-nix-development-environments, manage-toolchain-versions
  version: '1.0'
  provenance: original
---

# Configure dev containers

End state: opening the repository gives a ready toolchain in about a minute, the same definition runs in CI, and nothing personal or secret is stored in the image.

## Discover

- Who will use it: VS Code locally, Codespaces, JetBrains, or only the `devcontainer` CLI. Settings under `customizations.vscode` do nothing for the others.
- The host mix. Bind mounts are native on Linux and go through a virtual machine on macOS and Windows.
- Whether the production Dockerfile has a build stage you can target, so that system libraries match.

## Workflow

1. **Choose the base.** `image` plus Features for standard stacks; `build.dockerfile` when you need system packages; `dockerComposeFile` with `service` when databases must run alongside.
2. **Put each step in the right lifecycle hook**:

   | Hook | Runs | Use for |
   |---|---|---|
   | `initializeCommand` | On the **host**, on every start | Checking a prerequisite; keep it portable |
   | `onCreateCommand` | Once, also during prebuilds, no user secrets | Global tools |
   | `updateContentCommand` | At creation and when a prebuild refreshes | Dependency install |
   | `postCreateCommand` | After assignment to a user | Steps that need user secrets |
   | `postStartCommand` | Every start | Starting daemons |

   If one hook fails, all later ones are skipped, so a broken `postCreateCommand` looks like "the services never start".
3. **Run as a non-root user.** Set `remoteUser`. On Linux hosts `updateRemoteUserUID` (default true) aligns the UID with yours.
4. **Move heavy dependency directories to volumes** on macOS and Windows, and fix the ownership, because new named volumes belong to root:

   ```json
   {
     "image": "mcr.microsoft.com/devcontainers/typescript-node:22",
     "remoteUser": "node",
     "mounts": [
       "source=${localWorkspaceFolderBasename}-node_modules,target=${containerWorkspaceFolder}/node_modules,type=volume"
     ],
     "onCreateCommand": "sudo chown node:node node_modules",
     "updateContentCommand": "npm ci",
     "forwardPorts": [3000]
   }
   ```

5. **Commit the Feature lockfile.** The CLI writes `devcontainer-lock.json` by default since 0.87, and `--frozen-lockfile` makes CI fail if it is stale. Without it, `node:1` can change under you.
6. **Prebuild.** Publish the image from CI with `devcontainer build --workspace-folder . --image-name REGISTRY/IMAGE --push`, and reference it as `image` or as a cache source.
7. **Run CI through it**: `devcontainer up --workspace-folder .` followed by `devcontainer exec --workspace-folder . npm test`. An environment nobody tests drifts within weeks.

## Pitfalls

- **Secrets in `containerEnv` or build arguments** persist in the container or image metadata. Pass them with `remoteEnv` and `${localEnv:NAME}`, or with the platform's secret store.
- **Mounting `/var/run/docker.sock`** gives the container root over the host. Paths in nested `docker run -v` then refer to the host, so mounts come up empty. The docker-in-docker Feature avoids the path problem but needs privileged mode.
- **Array commands skip the shell**: `["npm", "ci", "&&", "npm", "test"]` passes `&&` as an argument. An object runs its entries in parallel, so do not put dependent steps in one.
- **`waitFor` defaults to `updateContentCommand`.** The editor attaches before `postCreateCommand` finishes, and early terminals see a half-ready workspace.
- **A server bound to 127.0.0.1 in a Compose sibling** is unreachable by port forwarding. Bind to `0.0.0.0` inside the container.

## Verify

- From a fresh clone with volumes removed, time `devcontainer up` with and without the prebuild.
- `touch` a file inside, then check its owner on a Linux host.
- Rebuild without cache on both amd64 and arm64. Missing arm64 packages are the usual surprise.
- `docker inspect` the container and `docker history` the image, and search both for secret names and values.

## References

- [Dev container metadata reference](https://containers.dev/implementors/json_reference/)
- [Dev Container CLI](https://github.com/devcontainers/cli)
- [Dev Container Features](https://containers.dev/implementors/features/)
