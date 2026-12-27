---
name: design-elixir-otp-supervision-trees
description: Design Elixir supervision trees whose restarts contain a failure instead of spreading it, with the right strategy, restart type, shutdown and start order. Use when one crashing worker takes down the application, a supervisor exits with reached_max_restart_intensity, terminate/2 is not called on deploy, boot hangs in init, or thousands of dynamic processes share a supervisor.
license: MIT
metadata:
  subcategory: functional
  technologies: elixir, otp, beam
  stage: design
  level: senior
  environment: any
  tools: observer, mix
  outputs: supervision tree, restart settings, crash tests
  related: build-erlang-hot-upgradable-releases, coordinate-graceful-shutdown, isolate-failures-with-bulkheads
  version: '1.0'
  provenance: original
---

# Design Elixir OTP supervision trees

End state: every process has a named blast radius, an outage of an external service never restarts the node, and shutdown finishes in-flight work.

## Discover

- Run `:observer.start()` or `Supervisor.which_children/1` and draw the actual tree. Look for processes created with a bare `spawn` or `GenServer.start`, which nobody restarts.
- For each process ask what state is lost on a crash, and who rebuilds it.

## Workflow

1. **Order children by dependency.** They start top to bottom, each one waiting for `init/1` to return, and stop in reverse. Repo and PubSub first, consumers next, the web endpoint last, so that no request arrives before its dependencies.
2. **Choose the strategy by who holds stale references.**

   | Relationship | Strategy |
   |---|---|
   | Independent siblings | `:one_for_one` |
   | Later children hold pids or subscriptions of earlier ones | `:rest_for_one` |
   | All must agree on shared state, such as a registry and its workers | `:one_for_all` |

3. **Do the arithmetic on restart intensity.** The default is 3 restarts in 5 seconds, counted **for the supervisor as a whole**, not per child. Under a `DynamicSupervisor` with 10,000 sessions, four unrelated crashes in five seconds terminate all of them. Give such children `restart: :temporary`, or put each session under its own small supervisor, or shard with `PartitionSupervisor`.
4. **Never let an external outage be a crash.** Return from `init/1` at once, connect in `handle_continue/2`, and on failure stay alive in a disconnected state with `Process.send_after/3` and growing delays. Restarts have no backoff, so a refused connection uses up the intensity within milliseconds, and the exit climbs the tree until the application stops. In a release, applications start as `:permanent`, so the node stops too.
5. **Pick the restart type.** `:permanent` for services, `:transient` for jobs that should rerun only after an abnormal exit, `:temporary` when the caller decides.
6. **Plan shutdown.** Workers get 5 seconds and are then killed. `terminate/2` runs on supervisor shutdown **only if the process traps exits**: call `Process.flag(:trap_exit, true)` in `init/1`, handle the resulting `{:EXIT, pid, reason}` messages, and raise `:shutdown` for the processes that drain.
7. **Run one-off work under `Task.Supervisor`.** `async` links the task to the caller, so its crash kills the caller. Use `async_nolink` when failure is acceptable.

## Pitfalls

- **Restarting into the same bad state.** If `init/1` reloads the poisoned record from the database or an ETS table owned elsewhere, the process crashes for ever. Quarantine the input after a number of attempts.
- **ETS tables die with their owner.** Create the table in a process that does nothing else, above the workers in a `:rest_for_one`.
- **Raising `max_restarts` to stop the cascade** converts an outage into a hot crash loop that fills the logs.
- **One GenServer as gateway to everything.** Supervision does not help with a mailbox that grows. Watch `message_queue_len`, and serve reads from ETS.
- **Calling a sibling from `init/1`** when it is lower in the list deadlocks boot until the call times out.
- **`Supervisor.terminate_child/2`** keeps the child specification, so a later start under the same id returns `{:error, :already_present}`.

## Verify

- In a test, `Process.exit(pid, :kill)` each important process and assert which siblings got new pids.
- Block the external service and leave the node running for an hour. Uptime is unbroken and the retry interval grows.
- Send `SIGTERM` to a release under load, and confirm that the drain code logged and that exit took less than the orchestrator's grace period.

## References

- [Supervisor](https://hexdocs.pm/elixir/Supervisor.html)
- [DynamicSupervisor](https://hexdocs.pm/elixir/DynamicSupervisor.html)
- [GenServer: when terminate/2 is called](https://hexdocs.pm/elixir/GenServer.html#c:terminate/2)
- [OTP supervision principles](https://www.erlang.org/doc/system/sup_princ.html)
