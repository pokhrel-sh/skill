---
name: bootstrap-greenfield-project
description: Set up a new repository so the first deploy, CI gate, dependency lock and rollback exist before feature code. Use when starting a service, app or library from nothing, choosing an initial stack, or when a prototype needs a real foundation. Not for generating repeated templates across a company; see build-golden-path-templates.
license: MIT
metadata:
  subcategory: discovery
  technologies: any
  stage: implement
  level: mid
  environment: any
  tools: git, ci system
  outputs: walking skeleton in production, CI pipeline, initial decision records
  related: build-golden-path-templates, design-layered-configuration-management, choose-git-branching-strategy, design-one-command-local-setup, write-architecture-decision-records
  version: '1.0'
  provenance: original
---

# Bootstrap a greenfield project

End state: a trivial request travels from a clean clone through CI to the production environment and back out through a rollback, before any feature exists.

## Discover

- Inventory what the organisation already runs: CI, registry, secret store, base images, logging. Using them beats a better tool nobody else operates.
- Write down what is expensive to reverse here. Typically: primary datastore, tenancy model, identifier format, public API style, language. Everything else can be changed later and deserves minutes of thought.

## Workflow

1. **Generate, then delete.** Use the framework's official generator, commit its untouched output as the first commit, and remove what you do not need in the second. The diff then documents every deviation, which matters when you upgrade the generator's conventions.
2. **Pin the toolchain and dependencies**: a version file (`.nvmrc`, `.python-version`, `rust-toolchain.toml`, the `go` line) plus a committed lockfile. Make CI fail on drift:

   ```bash
   npm ci                 # errors if package.json and the lockfile disagree
   uv sync --locked       # errors if uv.lock is out of date
   cargo build --locked
   ```

3. **Add `.gitattributes` before the first Windows contributor**: `* text=auto eol=lf`, with binary types marked. Normalising later rewrites whole files and ruins blame.
4. **Turn on the strictest compiler, linter and formatter settings now.** At zero lines they are free; at 50,000 they are a project.
5. **Deploy the skeleton**: one endpoint, one database round trip, one structured log line, a health check, and the build's commit SHA exposed at runtime.
6. **Practise the rollback** while the only user is you.
7. **Protect the default branch** with a small set of required checks that finishes in under ten minutes.
8. **Record the irreversible choices** as short decision records, including the option you rejected.

## Decisions

| Question | Default | Change it when |
|---|---|---|
| Repositories | One | Parts have different owners and release cadence |
| Deployables | One | A part needs different scaling or isolation today, not someday |
| Database | The relational engine your team operates | A measured access pattern defeats it |
| Primary keys | Sortable opaque ids such as UUIDv7 | Ids never leave the database: use bigint |
| Internal packages | Folders with enforced import rules | A second consumer exists |

## Pitfalls

- **`.gitignore` does not untrack.** If `.env` was committed, ignoring it later changes nothing, and the secret remains in history. Add ignore rules and secret scanning in commit one.
- **Tests that never ran in CI.** A misconfigured runner can report success with zero tests collected. Break one deliberately to prove that the gate closes.
- **Abstracting the framework on day one.** Wrappers written before a second use encode guesses; wait for the third similar call site.
- **Local-only happy path.** SQLite locally with PostgreSQL in production hides type, locking and collation differences until release.
- **License and ownership omitted.** With no LICENSE file, others have no right to reuse a public repository.

## Verify

- On a machine that never saw the project, clone and run the documented setup. Time it, and fix every undocumented step.
- Push a failing test, a lint error and a stale lockfile separately. CI must reject all three.
- Query the running service for its commit SHA, roll back, and see the previous SHA.
- Restore the empty database from its backup job, so the mechanism is proven while it is cheap.

## References

- [The Twelve-Factor App](https://12factor.net/)
- [gitattributes documentation](https://git-scm.com/docs/gitattributes)
- [npm ci](https://docs.npmjs.com/cli/v11/commands/npm-ci)
