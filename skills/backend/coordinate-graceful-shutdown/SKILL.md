---
name: coordinate-graceful-shutdown
description: Stop a service on SIGTERM without dropping requests, duplicating jobs or losing buffered data, by ordering readiness, listeners, workers and connection pools. Use when deploys cause 502s or ECONNRESET, when containers always exit 137, when SIGTERM is never received, or when jobs run twice after a rollout. Not for manifest and probe settings; see configure-kubernetes-probes-and-shutdown.
license: MIT
metadata:
  subcategory: capabilities
  technologies: kubernetes, docker, nodejs, go, python
  stage: implement
  level: mid
  environment: linux, containers
  tools: docker, kubectl, load generator
  outputs: shutdown sequence, time budget, deploy-under-load test
  related: configure-kubernetes-probes-and-shutdown, build-reliable-background-jobs, scale-websocket-servers, build-go-http-services
  version: '1.0'
  provenance: original
---

# Coordinate graceful shutdown

End state: a rolling deploy under load yields no failed requests, interrupted work returns to its queue, and the process exits by itself before the platform kills it.

## Workflow

1. **Prove that the signal arrives.** A shell-form `CMD npm start` makes the shell PID 1, and it does not forward SIGTERM. Use the exec form (`CMD ["node", "server.js"]`), or `exec` in the entrypoint script. A process running as PID 1 also gets no default signal action, so without a handler it ignores SIGTERM. Add an init (`docker run --init`, tini) if it spawns children.
2. **Keep serving for a few seconds after SIGTERM.** Kubernetes signals the container and removes it from endpoints at the same time, and proxies learn later. Closing the listener immediately is what produces the 502s. Start with 5 to 10 seconds, and measure when the last new connection arrives.
3. **Follow one order**:

   ```text
   SIGTERM
    1. mark not ready; keep accepting
    2. wait for the routing delay
    3. stop taking new work: close listener, pause queue consumers, stop schedulers
    4. finish in-flight work, up to a deadline
    5. cancel or requeue what remains
    6. flush telemetry, producers and buffers
    7. close database and cache pools
    8. exit 0
   ```

   Pools go last. Closing them early makes step 4 fail in ways that look like database faults.
4. **Fit a budget.** Kubernetes allows 30 seconds by default (`terminationGracePeriodSeconds`), and time in `preStop` counts. For example: 8 delay + 15 drain + 4 flush = 27. Set each internal timeout explicitly, and keep the sum below the limit.
5. **Handle long-lived connections separately.** Close WebSockets with code 1001 and tell clients to reconnect with jitter. End server-sent event streams, since they never become idle.
6. **Make a second signal exit at once**, so that operators can interrupt a hung drain.

## Decisions

- **Finish or hand back a job?** Finish it if its 99th percentile fits the drain window. Otherwise, checkpoint and release the message, which requires idempotent handlers.
- **Delay in the app or in `preStop`?** A `preStop` sleep needs no code and works for any image; the native `sleep` action also works where the image has no shell. An in-app delay also covers platforms other than Kubernetes.

## What runtimes do by default

| Runtime | Behaviour to know |
|---|---|
| Node 19+ | `server.close()` drops idle keep-alive sockets; upgraded sockets are yours to close |
| Go | `Shutdown` makes `ListenAndServe` return at once; `main` must wait for `Shutdown` and not exit |
| Uvicorn | Waits for connections without limit unless `--timeout-graceful-shutdown` is set; recent versions implement step 2 as `--timeout-lame-duck` |
| Gunicorn | `graceful_timeout` is 30 s, equal to the default Kubernetes limit, so nothing is left over |

## Pitfalls

- **Exit code 137 on every deploy** means the grace period ran out or the signal was never handled. Exit 143 means SIGTERM ended the process with no handler.
- **A liveness probe that fails while draining** gets the container restarted during its own shutdown. Only readiness should change.
- **`process.exit()` inside the handler** discards pending log writes and promises.
- **Load balancer drain timers** apply too: an AWS target group waits 300 seconds by default, which makes rollouts slow without making them safer.
- **Fire-and-forget tasks** are invisible to the drain. Track them in a wait group or a set.

## Verify

- Run steady load with keep-alive connections, and trigger `kubectl rollout restart` twice. Expect zero non-2xx responses and zero connection resets.
- Send a request that takes ten seconds, then signal the process; the response completes.
- Read the exit code: `kubectl get pod "$POD" -o jsonpath='{.status.containerStatuses[0].lastState.terminated.exitCode}'`.
- Interrupt a worker in the middle of a job. The job completes once, on another instance.

## References

- [Kubernetes pod termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination)
- [Kubernetes container lifecycle hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)
- [Node.js server.close](https://nodejs.org/api/http.html#serverclosecallback)
- [Go http.Server.Shutdown](https://pkg.go.dev/net/http#Server.Shutdown)
