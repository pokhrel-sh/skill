---
name: upgrade-major-dependency-versions
description: Move a framework or library across major versions by clearing deprecations first, stepping one major at a time, separating compatible preparation from the switch, and watching for silent behaviour changes. Use when a dependency reaches end of life, a security fix exists only in the next major, or an upgrade branch has hundreds of failures. Not for routine minor updates; see automate-dependency-updates.
license: MIT
metadata:
  subcategory: dependencies
  technologies: any
  stage: migrate
  level: mid
  environment: any
  tools: package manager, codemods, test runner
  outputs: preparatory commits, version switch, behaviour-change checklist, rollback decision
  related: automate-dependency-updates, resolve-dependency-version-conflicts, run-automated-code-migrations, plan-deployment-rollbacks, triage-dependency-vulnerabilities
  version: '1.0'
  provenance: original
---

# Upgrade major dependency versions

End state: production runs the new major, the switch itself was a small commit, and every behaviour change in the guide has a recorded answer.

## Workflow

1. **Establish the target and the ladder.** Read the support table, then list each major in between. Go one at a time: deprecation warnings that explain a removal usually exist only in the last minor before it.
2. **Go to the newest minor of the current major first**, and turn warnings into failures:

   ```bash
   python -W error::DeprecationWarning -m pytest
   node --throw-deprecation server.js
   ./gradlew build --warning-mode=fail
   ```

   Python ignores `DeprecationWarning` outside `__main__` by default, so an application can look clean while it is not.
3. **Find what blocks you.** List packages whose ranges exclude the target (`npm explain PACKAGE`, `cargo tree -i PACKAGE`). An unmaintained plugin blocking the upgrade is a project of its own; start with it.
4. **Copy every item of the migration guide into a checklist** and label each: compile error, runtime error, or *silent*. Spend your effort on the silent ones: changed defaults, ordering, rounding, time-outs, cookie attributes, serialisation, null handling.
5. **Merge everything that works on both versions first.** Codemods, renamed calls, shims. Release it. The switch commit should then be mostly manifest and lockfile.
6. **Switch**, regenerate the lockfile for that package alone, and read its diff for unrelated moves.
7. **Roll out gradually** and compare error rate, latency, memory and startup time with the prior version.
8. **Remove shims and compatibility flags** within the same quarter, or the next major will start from them.

## Decisions

- Codebase large and framework supports it: run both versions side by side per route or package and move traffic over.
- Test coverage thin: record responses of the top endpoints on the old version and diff them on the new one.
- Two majors must move together, such as framework and runtime: upgrade the runtime first if the old framework supports it. Otherwise you cannot tell which one broke something.
- Security fix is urgent and the upgrade will take weeks: look for a backport, a configuration mitigation or a maintained fork, then upgrade calmly.
- Data or wire format changes: confirm that the old version can read what the new one writes, or rollback is not available after the first write.

## Pitfalls

- **Peer dependency overrides** (`--legacy-peer-deps`, `--force`) make the install pass and leave two incompatible versions at runtime.
- **Types upgraded, runtime not**, or the reverse. Check that `@types` and the library have the same major.
- **Test doubles of the library** still imitate the old behaviour, hence green tests and a broken application.
- **Sessions, caches and queued jobs** serialised by the old version may not deserialise. Drain, version the keys, or accept both formats.
- **Mixed fleet.** During the rollout both versions share the database, cookies and cache.
- **Long upgrade branch.** Main continues to add old-style calls. Add a lint rule against them on day one.

## Verify

- Every checklist item marked silent has a test or a written "does not apply because".
- `npm ls PACKAGE` or its equivalent shows one version.
- Rehearse rollback after real writes: deploy the new version, use it, redeploy the old one.
- Cold start, a background job, and the admin path each ran in staging, since they are normally the uncovered ones.

## References

- [Semantic Versioning](https://semver.org/)
- [Python: default warning filter](https://docs.python.org/3/library/warnings.html#default-warning-filter)
- [Node.js CLI: --throw-deprecation](https://nodejs.org/api/cli.html#--throw-deprecation)
