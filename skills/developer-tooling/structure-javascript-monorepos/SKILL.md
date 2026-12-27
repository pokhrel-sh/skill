---
name: structure-javascript-monorepos
description: Structure a JavaScript or TypeScript monorepo with workspaces, explicit package boundaries, shared versions and a correct task graph. Use when builds pass locally but fail from a clean clone, when React reports "Invalid hook call" from two copies, when Turborepo or Nx restores an empty dist, or when workspace:* leaks into a published package.
license: MIT
metadata:
  subcategory: monorepo
  technologies: javascript, typescript, pnpm, npm, turborepo, nx
  stage: design
  level: senior
  environment: node.js
  tools: pnpm, turborepo, changesets
  outputs: workspace layout, task configuration, boundary rules, release flow
  related: configure-remote-build-caching, adopt-bazel-incrementally, split-or-merge-repositories, publish-dual-esm-cjs-packages, reduce-incremental-build-times
  version: '1.0'
  provenance: original
---

# Structure JavaScript monorepos

End state: every package builds from a clean clone using only what its own `package.json` declares, and a change runs only the tasks it can affect.

## Decisions

| Question | Rule |
|---|---|
| New package or a folder? | A package when it has a second consumer, a different runtime, or its own release. Otherwise a folder |
| Compile shared code or export source? | Export TypeScript source for internal packages when every consumer bundles it. Compile when it is published, or when Node runs it directly |
| npm workspaces or pnpm? | pnpm once undeclared dependencies cause bugs: its layout makes undeclared imports fail. npm hoists, so they work by luck |
| Is a task runner needed? | Not for five packages. Add Turborepo or Nx when CI repeats work that did not change |

## Workflow

1. **Lay out by role**: `apps/` for things that deploy and nothing imports, `packages/` for things that are imported. Dependencies point from apps to packages, and never between apps.
2. **Declare the workspace.** pnpm reads `pnpm-workspace.yaml` only; a `workspaces` array in `package.json` links nothing.

   ```yaml
   packages:
     - "apps/*"
     - "packages/*"
   catalog:
     react: ^19.2.0
     typescript: ~6.0.0
   ```

   Packages then use `"react": "catalog:"`, so one edit moves everyone.
3. **Reference siblings with `workspace:`.** `linkWorkspacePackages` is off by default in pnpm, so a plain `^1.0.0` fetches your own package from the registry. On publish, `workspace:*` becomes the exact version and `workspace:^` becomes a caret range. Choose the caret for libraries, or consumers get duplicates.
4. **Close the package surface** with an `exports` map. Deep imports such as `@acme/ui/src/button` then fail to resolve, and you can move files freely.
5. **Describe tasks completely.** For each cached task state its `outputs`, the environment variables it reads and its upstream tasks:

   ```json
   {
     "tasks": {
       "build": {
         "dependsOn": ["^build"],
         "outputs": ["dist/**", ".next/**", "!.next/cache/**"],
         "env": ["PUBLIC_API_URL"]
       },
       "test": { "dependsOn": ["^build"] }
     }
   }
   ```

6. **Run affected work in CI** with `turbo run test --affected` or `pnpm --filter "...[origin/main]" test`. Both compare with Git history, so a shallow checkout selects the wrong set.
7. **Release with recorded intent**: Changesets for independently versioned packages. Private apps need no versions.

## Pitfalls

- **Cache hit, but `dist` is missing.** The task succeeded without `outputs` configured, so nothing was stored. Turborepo replays the logs and restores no files.
- **A variable is undefined only under `turbo`.** Strict mode filters undeclared variables. Add it to `env` if it changes the result and to `passThroughEnv` if it does not, such as a token.
- **"Invalid hook call"** means two React copies. Check `pnpm why react -r`. Shared UI packages should list React as a peer dependency plus a dev dependency.
- **`npm run build --workspaces` is not topological.** It follows declaration order, so a clean build can fail where yours passes on stale output.
- **Docker images contain the entire repository.** Use `pnpm --filter APP deploy --prod OUT_DIR` or `turbo prune APP --docker`.
- **One root `tsconfig` that includes everything** puts Node globals in browser code. Share a base file, and give each package its own `types` and `lib`.

## Verify

- `git clean -xfd && pnpm install --frozen-lockfile && pnpm -r build` succeeds. Run this in CI weekly without a cache.
- Edit a leaf package, and check with `turbo run build --dry=json` that only it and its dependants would run.
- `pnpm --filter PACKAGE pack`, install the tarball in an empty project, and check that no `workspace:` or `catalog:` strings remain.
- A lint rule or `turbo boundaries` fails on a deliberate app-to-app import.

## References

- [pnpm workspaces](https://pnpm.io/workspaces)
- [pnpm catalogs](https://pnpm.io/catalogs)
- [Turborepo: configuring tasks](https://turborepo.dev/docs/crafting-your-repository/configuring-tasks)
- [Changesets](https://github.com/changesets/changesets)
