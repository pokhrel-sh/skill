---
name: debug-crashing-containers
description: Diagnose a Docker container that exits immediately, restarts in a loop or dies under load, using exit codes, OOM state and an overridden entrypoint. Use when docker ps shows Exited or Restarting, codes 125, 126, 127, 137, 139 or 143 appear, or logs are empty. Not for pods in a cluster; see debug-kubernetes-pod-failures.
license: MIT
metadata:
  subcategory: containers
  technologies: docker
  stage: debug
  level: junior
  environment: linux
  tools: docker
  outputs: root cause, corrected image or run configuration
  related: debug-kubernetes-pod-failures, write-efficient-dockerfiles, understand-linux-oom-killer, coordinate-graceful-shutdown, debug-native-crashes-from-core-dumps
  version: '1.0'
  provenance: original
---

# Debug crashing containers

End state: you can state which process ended, by what signal or exit code and why, and the corrected container survives a restart.

## Workflow

1. **Read the state before restarting anything.** Removing the container destroys the evidence.

   ```bash
   docker inspect --format '{{json .State}}' "$C" | jq '{ExitCode, OOMKilled, Error, StartedAt, FinishedAt}'
   docker logs --timestamps --tail 100 "$C"
   docker inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}} {{.Config.User}} {{.Config.WorkingDir}}' "$C"
   ```

2. **Classify by exit code** with the table.
3. **Stop the restart loop**: `docker update --restart=no "$C"`. Otherwise each inspection shows a different attempt.
4. **Enter with a neutral entrypoint**: `docker run --rm -it --entrypoint sh IMAGE`, with the same mounts, env and user as the failing one. Then run the original command by hand.
5. **If there is no shell**, copy out of the stopped container with `docker cp "$C":/path ./out`, and list what it changed with `docker diff "$C"`. For a running one, join its namespaces: `docker run -it --pid=container:"$C" --network=container:"$C" nicolaka/netshoot`.
6. **Reproduce with one variable removed at a time**: mounts, then user, then memory limit, then network.

## Decisions

| Code | Meaning | Next step |
|---|---|---|
| 0 | The main process finished or daemonised | Run it in the foreground (`nginx -g 'daemon off;'`) |
| 125 | Docker itself refused to start it | Read `.State.Error`: port in use, bad mount, unknown runtime |
| 126 | Found but not executable | Mode bits, or a `noexec` mount |
| 127 | Command not found | `PATH`, a typo, or a binary missing from the final stage |
| 137 | SIGKILL | `OOMKilled: true` means the memory limit; false means `docker stop` timed out, or the host's OOM killer (check `dmesg -T`) |
| 139 | SIGSEGV | Native crash, often a musl and glibc or CPU architecture mismatch |
| 143 | SIGTERM | Asked to stop; find who sent it with `docker events` |

## Pitfalls

- **`no such file or directory` for a file that is there.** The kernel is reporting the *interpreter*: a script with CRLF line endings (`#!/bin/sh\r`), or a glibc-linked binary on Alpine. Check with `head -1 entrypoint.sh | od -c`.
- **Empty logs from a crashing app.** Output is block-buffered without a TTY and lost on SIGKILL. Set `PYTHONUNBUFFERED=1`, or run through `stdbuf -oL`.
- **`OOMKilled` can be false after an OOM.** If the kernel killed a child process and the parent survived or exited by itself, the flag and the code describe the parent. Look at `docker events --filter event=oom` and the kernel log.
- **A bind mount hides image content.** Mounting a host directory over `/app` removes everything the build put there, so the entrypoint "disappears" only in development.
- **PID 1 ignores signals it has no handler for** and does not reap zombies. If shutdown hangs or `<defunct>` processes pile up, add `--init`.
- **Named volumes keep old ownership.** After changing `USER`, a volume created as root gives `Permission denied` even though a fresh one works.

## Verify

- Start the corrected container with `--restart=no` and confirm it is still running after the interval in which it used to die.
- `docker inspect --format '{{.RestartCount}}'` remains 0 under the real restart policy.
- Load it to the expected peak while watching `docker stats`; memory levels off below the limit.
- `docker stop` returns quickly and gives the exit code the application intends.

## References

- [docker container run exit status](https://docs.docker.com/reference/cli/docker/container/run/#exit-status)
- [Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [docker system events](https://docs.docker.com/reference/cli/docker/system/events/)
