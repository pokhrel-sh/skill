---
name: structure-jest-and-vitest-suites
description: Configure and organise Jest or Vitest suites so mocks reset predictably, environments match the code, module mocks apply, and async failures are not swallowed. Use when mock call counts leak between tests, vi.mock says a variable is not initialised, Jest did not exit, tests pass alone but fail together, or a Jest to Vitest move changed behaviour. Not for snapshot policy; see use-snapshot-tests-judiciously.
license: MIT
metadata:
  subcategory: unit
  technologies: javascript, typescript, jest, vitest
  stage: test
  level: mid
  environment: node, jsdom
  tools: jest, vitest
  outputs: test config with projects, reset policy, corrected module mocks
  related: choose-mocks-fakes-and-stubs, use-snapshot-tests-judiciously, test-time-and-randomness-deterministically, speed-up-slow-test-suites, stub-external-http-services
  version: '1.0'
  provenance: original
---

# Structure Jest and Vitest suites

End state: each file declares the environment it needs, mock state is reset by configuration rather than by memory, and a test that asserts nothing fails.

## Know the version first

Run `npx vitest --version` or `npx jest --version`. Defaults differ enough to change results:

| Behaviour | Jest 30 | Vitest 4 | Vitest 5 |
|---|---|---|---|
| Clear call history before each test | Off | Off | **On** (`clearMocks: true`) |
| `restoreAllMocks()` touches | Spies and replaced properties | Only `spyOn` spies; it does not clear history | Same as 4 |
| New snapshot in CI | Fails when CI is detected or `--ci` is given | Fails when `CI` is set | Fails when `CI` is set |

## Workflow

1. **Pick one reset policy in config**, not in scattered `afterEach` calls. For Vitest:

   ```ts
   import { defineConfig } from 'vitest/config'

   export default defineConfig({
     test: {
       clearMocks: true,
       restoreMocks: true,
       unstubEnvs: true,
       unstubGlobals: true,
       expect: { requireAssertions: true },
       projects: [
         { extends: true, test: { name: 'node', environment: 'node', include: ['src/**/*.test.ts'] } },
         { extends: true, test: { name: 'dom', environment: 'jsdom', include: ['src/**/*.test.tsx'] } },
       ],
     },
   })
   ```

   Avoid `mockReset` as the default. In Jest it strips the implementations supplied in `jest.mock` factories, so later tests receive `undefined`.
2. **Separate environments with projects.** Creating jsdom for a pure function is often the largest share of the run. Vitest prints it as `environment` in the `Duration` line.
3. **Mock modules with hoisting in mind.** `vi.mock` and `jest.mock` move above the imports, so a factory cannot use an ordinary top-level variable:

   ```ts
   import { expect, test, vi } from 'vitest'
   import { checkout } from './checkout'

   const { charge } = vi.hoisted(() => ({ charge: vi.fn() }))
   vi.mock('./payments', () => ({ charge }))

   test('charges once', async () => {
     charge.mockResolvedValue({ id: 'c1' })
     await checkout({ total: 5 })
     expect(charge).toHaveBeenCalledExactlyOnceWith(5)
   })
   ```

   Jest permits outer variables whose names begin with `mock`, but they are still unassigned if read while the module loads.
4. **Colocate unit tests; separate slow ones** into their own project with their own timeout, so that `--project node` gives a fast loop.
5. **Investigate "Jest did not exit"** with `--detectOpenHandles` (it forces serial execution, so use it only for diagnosis). Close the server or pool. `--forceExit` hides the leak and can cut off reporters.

## Pitfalls

- **A mocked export does not affect calls inside the same module.** `a()` calling `b()` in one file uses the original `b`. Move `b` to another file, or pass it in.
- **`test.concurrent` with global `expect`.** Assertion counts and snapshots attach to the wrong test. Take `expect` from the test context, and do not combine with automatic mock clearing, which wipes mocks of tests still running.
- **Default export mocks.** For an ES module the factory must return `{ default: ... }`; Jest also needs `__esModule: true`.
- **`jest --randomize` shuffles only within a file.** Vitest needs `--sequence.shuffle`. Neither exposes leaks across isolated files.
- **`isolate: false` for speed** shares module state between files. Adopt it per project after `vitest doctor` (v5) or a shuffled run shows that tests still pass.
- **Types unchecked.** Both runners strip TypeScript. Run `tsc --noEmit` over the tests too.

## Verify

- Shuffled runs pass with five seeds.
- An empty test body fails because of `requireAssertions`.
- Run one file alone and then the whole suite: the same tests pass.
- Unset the reset options for one run. Any test that then fails relied on them and shows the policy is in force.

## References

- [Vitest migration guide](https://vitest.dev/guide/migration)
- [Vitest vi API](https://vitest.dev/api/vi)
- [Jest configuration](https://jestjs.io/docs/configuration)
