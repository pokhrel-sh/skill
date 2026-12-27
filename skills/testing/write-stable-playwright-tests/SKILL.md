---
name: write-stable-playwright-tests
description: Write Playwright end-to-end tests that wait on user-visible state, isolate data and login, and produce a trace when they fail. Use when Playwright tests time out in CI, need waitForTimeout, hit a strict mode violation, pass locally but fail under parallel workers, or pass although the element never appeared. Not for porting an existing Selenium suite; see migrate-selenium-to-playwright.
license: MIT
metadata:
  subcategory: e2e
  technologies: playwright, typescript
  stage: test
  level: mid
  environment: browser
  tools: playwright
  outputs: stable specs, auth setup project, ci configuration with traces
  related: migrate-selenium-to-playwright, test-visual-regressions, automate-accessibility-checks, fix-flaky-tests, stub-external-http-services
  version: '1.0'
  provenance: original
---

# Write stable Playwright tests

End state: specs contain no fixed waits, each test owns its data, and a CI failure is diagnosed from the trace without a local reproduction.

## Workflow

1. **Locate by role and accessible name**: `page.getByRole('button', { name: 'Save', exact: true })`. By default the name is a case-insensitive substring, so "Save" also matches "Save as draft" and raises a strict mode violation. Fix that with a narrower container or `exact`, not `.first()`.
2. **Assert with awaited locator matchers.** They retry (5 s by default); value checks do not.

   | Checks once, flaky | Retries |
   |---|---|
   | `expect(await row.isVisible()).toBe(true)` | `await expect(row).toBeVisible()` |
   | `expect(await rows.count()).toBe(3)` | `await expect(rows).toHaveCount(3)` |
   | `for (const r of await rows.all())` | Assert the count first, then iterate |

3. **Register network waits before the action that triggers them**:

   ```ts
   const saved = page.waitForResponse(r => r.url().includes('/api/orders') && r.request().method() === 'POST')
   await page.getByRole('button', { name: 'Place order' }).click()
   expect((await saved).status()).toBe(201)
   ```

4. **Create data through the API** in a fixture, with a unique name per test. Use the UI only for the journey under test.
5. **Sign in once** in a setup project and save `storageState`. It holds cookies and local storage but not `sessionStorage`. If tests change server-side account state, use one account per `testInfo.parallelIndex`.
6. **Configure CI**:

   ```ts
   import { defineConfig } from '@playwright/test'

   export default defineConfig({
     fullyParallel: true,
     forbidOnly: !!process.env.CI,
     retries: process.env.CI ? 1 : 0,
     failOnFlakyTests: !!process.env.CI,
     use: { baseURL: process.env.BASE_URL, trace: 'retain-on-failure' },
   })
   ```

   Retried passes are reported as flaky and exit with code 0 unless `failOnFlakyTests` is set.

## Passes that mean nothing

- `await expect(spinner).toBeHidden()` succeeds at once if the spinner has not appeared yet. Assert the *result* that replaces it.
- `await expect(errors).toHaveCount(0)` right after a click has the same fault.
- A missing `await` on an assertion lets the test end first. Enable `@typescript-eslint/no-floating-promises`.
- `click({ force: true })` skips the check that the element receives events, so it clicks through an overlay that stops real users.
- An element with `opacity: 0` counts as visible.

## Pitfalls

- **`networkidle`** never settles with polling or analytics, and settles too early between two requests. Wait for a visible state.
- **Clicks lost to hydration** in server-rendered apps: the button is visible and enabled before its handler is attached. Have the app disable it until hydrated, or wait for a hydration marker. Retrying the click hides a defect that users meet.
- **`expect(...).toPass()`** has no timeout of its own by default, so it consumes the test timeout. Pass one.
- **Dialogs are dismissed automatically** when no `dialog` listener exists, so a delete confirmation is answered "Cancel".
- **Local success, CI timeout** is most often CPU starvation. Compare with `--workers=1` before raising timeouts.

## Verify

- `npx playwright test --repeat-each=20 --workers=4` passes for each new spec.
- Break the feature behind each test. The test fails on its assertion, not on a timeout somewhere else.
- `grep -rnE "waitForTimeout|networkidle|force: true" tests` prints nothing unexplained.

## References

- [Playwright auto-waiting](https://playwright.dev/docs/actionability)
- [Playwright best practices](https://playwright.dev/docs/best-practices)
- [Playwright authentication](https://playwright.dev/docs/auth)
