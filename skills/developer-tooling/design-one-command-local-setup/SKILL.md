---
name: design-one-command-local-setup
description: Reduce "clone to running app" to one repeatable command that checks prerequisites, seeds data and explains its own failures. Use when onboarding takes days, the README has 25 manual steps, setup breaks on a second run, ports clash, or nobody dares to reset their database. Not for the container definition itself; see configure-dev-containers.
license: MIT
metadata:
  subcategory: environments
  technologies: bash, docker compose, make, just
  stage: implement
  level: mid
  environment: linux, macos, windows wsl
  tools: shell, docker compose
  outputs: setup script, doctor command, seed data, scheduled clean-machine check
  related: configure-dev-containers, orchestrate-local-stacks-with-docker-compose, manage-toolchain-versions, onboard-new-engineers, write-effective-readme
  version: '1.0'
  provenance: original
---

# Design one-command local setup

End state: on a machine with only the listed prerequisites, `./dev up` ends with a URL that works and a login that works, and running it again is harmless.

## Discover

Watch someone set the project up from the current instructions and write down each pause, question and undocumented fix. That log is the specification. Also list what the app truly needs to start: many stacks run twelve services when four plus stubs would do.

## Workflow

1. **Give it few verbs**: `up`, `down`, `reset`, `doctor`, `test`. Use the task runner the repository already has. The interface matters more than the tool.
2. **Check before changing.** Report every missing prerequisite at once, each with the exact command that fixes it, before installing or starting anything. Failing on the first of five wastes four rounds.
3. **Make each step state-based.** Test for the result ("does the database exist"), not for a marker file that says the step once ran. Interrupted runs then recover by themselves.
4. **Wait for readiness, not for time.** Give services health checks and use `docker compose up --detach --wait`, which exits non-zero if one becomes unhealthy.
5. **Provide working configuration.** Commit an example environment file whose values function locally. Generate secrets that must be unique. Never require production credentials; if a third party has no sandbox, ship a stub and enable it by default.
6. **Seed meaningful data**: a user per role with a printed password, enough rows to paginate, one record in each awkward state. Build it through application code or migrations so that schema changes break it visibly.
7. **Finish by proving it.** Request a real page or endpoint, then print the URL, the login and the next command.
8. **Support two copies.** Derive the Compose project name and ports from the directory, so two worktrees can run at once.

## Decisions

| Part | Run natively | Run in a container |
|---|---|---|
| Code being edited | Usually: fast reloads and a simple debugger | When system libraries are hard to install |
| Databases, queues, caches | Rarely | Yes, at the production major version |
| Services owned by other teams | No | Published image if light, otherwise a contract-tested stub or a shared environment |

## Pitfalls

- **Init scripts seem to be ignored.** Official database images run `/docker-entrypoint-initdb.d` only when the data directory is empty. Changing the script needs `down --volumes`, so put schema work in migrations.
- **Port 5000 or 7000 is taken on macOS** by the AirPlay Receiver, and requests get an odd 403. Pick other defaults, and have `doctor` name the process holding a port.
- **`ports: "5432:5432"` listens on every interface**, and Docker's rules can bypass a host firewall. Publish as `127.0.0.1:5432:5432`.
- **GNU against BSD tools.** `sed -i`, `date -d` and `readlink -f` differ on macOS, whose `/bin/bash` is version 3.2 with no associative arrays. Move anything complex into the project's own language.
- **`reset` that is one typo from production.** Refuse unless the database host is local, and check the resolved value, not the environment name.
- **Setup hidden behind VPN or access requests.** Print the request link and carry on with stubs, so that waiting for approval is not blocking.

## Verify

- Run the command weekly in CI on a clean virtual machine with no caches, following only the README. This is what catches a deleted base image or an expired token.
- Kill it at a random step, rerun, and expect success. Run it twice in a row; the second run should take seconds and keep local data.
- Record the time from clone to first successful request and show it to the team. Investigate if it grows by a third.
- Give it to the next person who joins, without help, and fix each thing they ask about.

## References

- [docker compose up `--wait`](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Scripts to rule them all](https://github.com/github/scripts-to-rule-them-all)
