---
name: build-erlang-hot-upgradable-releases
description: Decide whether Erlang hot code upgrades are worth it, then build, test and install relups with appup files, state conversion and a way back. Use when connections or in-memory state must survive a deploy, a relup fails to generate or install, processes are killed after the second code load, or code_change was never exercised. Not for ordinary rolling restarts.
license: MIT
metadata:
  subcategory: functional
  technologies: erlang, otp, rebar3
  stage: release
  level: staff
  environment: linux
  tools: rebar3, release_handler
  outputs: appup files, relup package, upgrade and downgrade test
  related: design-elixir-otp-supervision-trees, test-upgrade-and-rollback-paths, implement-blue-green-deployments, plan-deployment-rollbacks
  version: '1.0'
  provenance: original
---

# Build Erlang hot-upgradable releases

End state: a relup moves a running node from version A to B and back, tested under load against the exact release that is in production.

## Decisions

| Situation | Approach |
|---|---|
| Stateless nodes behind a load balancer | Rolling restart. Stop here |
| Long sessions that can be handed over or reconnect | Drain, then restart |
| Calls or in-memory state that cannot move | Hot upgrade |
| New ERTS, `kernel`, `stdlib` or `sasl` | **Restart regardless**: the relup contains `restart_new_emulator` |
| Changed NIF library | Prefer a restart, unless its `upgrade` callback is implemented |

The cost is permanent: each release needs appups and an upgrade test. Elixir's `mix release` does not support hot upgrades out of the box.

## Workflow

1. **Keep the production release build.** The relup is computed from the old `.rel`, `.app` and `.beam` files. Archive the entire release directory for each deployed version, since a rebuild from the tag is not guaranteed to be identical.
2. **Raise the `vsn` of every changed application**, and the release version. An application whose code changed without a new version is skipped silently.
3. **Write the appup**, both directions:

   ```erlang
   {"1.3.0",
    [{"1.2.0", [{load_module, call_codec},
                {update, call_session, {advanced, []}, [call_codec]}]}],
    [{"1.2.0", [{update, call_session, {advanced, []}, [call_codec]},
                {load_module, call_codec}]}]}.
   ```

   `load_module` suits stateless code. `{update, Mod, {advanced, Extra}}` suspends the processes, calls `code_change/3` and resumes them. Supervisors need `{update, Mod, supervisor}`, and even then new children are not started until you add an `apply` instruction.
4. **Implement `code_change/3` for both directions.** A downgrade passes `{down, Vsn}` as the first argument. Tag the state with a version, because a record that gained a field is just a tuple of another size.
5. **Generate the package** with both versions present under `_build/prod/rel`:

   ```bash
   rebar3 as prod release
   rebar3 as prod relup --relname myrel --relvsn 1.3.0 --upfrom 1.2.0
   rebar3 as prod tar
   ```

6. **Install in two steps.** `release_handler:unpack_release/1` and `install_release/1` run the new code, but a reboot still returns to the old version. Call `make_permanent/1` only after the health checks pass. That gap is your safety net.

## Pitfalls

- **Only two versions of a module can exist.** Loading a third kills any process still running the oldest. Processes stay on old code while they loop through local calls, so receive loops must call `?MODULE:loop(State)`.
- **Funs held in state** refer to the module version that created them. After a purge, calling one fails or the process has been killed. Store `{M, F, A}` instead.
- **The default purge is `brutal_purge`**, which kills lingering processes. With `soft_purge` the installation is refused instead. Choose for each module.
- **Suspension times out after 5 seconds** by default. A process busy in a long callback breaks its part of the upgrade; give a timeout in the `update` instruction.
- **Processes outside the supervision tree**, or with a wrong `modules` value in their child specification, are not found and never run `code_change`.
- **New processes spawned mid-upgrade** may execute old code. Keep message formats compatible across one version in both directions.
- **An installation error reboots the node** into the old release, dropping exactly the state you wanted to protect.

## Verify

- `release_handler:check_install_release("1.3.0")` succeeds on a copy of production.
- In CI: boot the archived old release, open sessions, upgrade under load, assert that they survive, downgrade, assert again.
- After an upgrade, `erlang:check_old_code(Mod)` is `false` for the changed modules once they have been purged.
- Reboot after `make_permanent` and confirm that the new version starts cold as well.

## Rollback

`release_handler:install_release("1.2.0")` uses the downgrade half of the relup. Without it, restart on the old release. Do not delete the old version until the next upgrade has succeeded.

## References

- [OTP design principles: release handling](https://www.erlang.org/doc/system/release_handling.html)
- [Appup cookbook](https://www.erlang.org/doc/system/appup_cookbook.html)
- [appup file reference](https://www.erlang.org/doc/apps/sasl/appup.html)
- [rebar3 releases](https://www.rebar3.org/docs/deployment/releases/)
