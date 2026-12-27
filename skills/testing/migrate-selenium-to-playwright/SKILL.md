---
name: migrate-selenium-to-playwright
description: Move a Selenium WebDriver suite to Playwright incrementally, translating waits, windows, dialogs and visibility semantics that differ rather than converting line by line. Use when a team plans to leave Selenium or Grid, ported tests hang on alerts or fail with strict mode violations, or text assertions change case after porting. Not for writing new specs from nothing; see write-stable-playwright-tests.
license: MIT
metadata:
  subcategory: e2e
  technologies: selenium, playwright
  stage: migrate
  level: senior
  environment: browser
  tools: selenium, playwright
  outputs: triaged test inventory, translation rules, parallel-run comparison, retired grid
  related: write-stable-playwright-tests, fix-flaky-tests, choose-test-portfolio-by-risk, run-automated-code-migrations
  version: '1.0'
  provenance: original
---

# Migrate Selenium to Playwright

End state: journeys worth keeping run in Playwright with defects detected at least as well as before, duplicates are gone, and Selenium remains only where Playwright cannot go.

## Decide what stays

- **Real Safari, iOS devices, or an Internet Explorer mode requirement**: keep these on WebDriver. Playwright's WebKit is a patched build, not Safari.
- **Client language**: Playwright has Java, Python and .NET clients. Changing the browser tool and the language together doubles the risk; do it only if the team already writes TypeScript.

## Workflow

1. **Triage before porting.** For each test record its last genuine catch, flake rate and duration. Delete duplicates and tests covered at a lower level. Porting a third fewer tests is the cheapest gain of the project.
2. **Port ten representative tests by hand**: login, a table, a file upload, an iframe, a popup, a dialog. Derive translation rules from these.
3. **Restructure isolation first.** Selenium suites often share one browser session in order. Playwright gives every test a new context, so hidden order dependencies fail at once. Move login into saved storage state and data into API calls.
4. **Convert by journey**, not by page object. Page classes keep their names but expose locators, never resolved elements.
5. **Run both suites on the same builds** for two to four weeks. Compare verdicts per journey, and seed several defects to compare detection. Agreement on green builds proves little.
6. **Delete the Selenium version in the change that promotes its replacement**, then remove Grid.

## Semantics that differ

| Selenium | Playwright |
|---|---|
| `findElement` returns the first match | Actions on several matches throw a strict mode violation |
| `isDisplayed()` is false at `opacity: 0` | Such an element is visible |
| `getText()` returns rendered text, so `text-transform: uppercase` yields capitals | `toHaveText` reads `textContent`; pass `useInnerText: true` for the old result |
| `sendKeys` appends and fires key events | `fill` replaces the value and fires `input`. Use `pressSequentially` when key handlers matter |
| An unexpected alert throws | Dialogs are dismissed silently unless `page.on('dialog')` is registered |
| `switchTo().window(handle)` after the click | Start `page.waitForEvent('popup')` before the click |
| `switchTo().frame()` changes global state | `page.frameLocator()` is scoped, with nothing to switch back |
| `WebDriverWait` plus conditions | Delete it. Keep only waits that encode a business delay |
| `StaleElementReferenceException` | Cannot occur with locators. Delete the retry wrappers |

## Pitfalls

- **Wrapping Playwright in the old `BasePage.click()` helper** with its sleeps and retries preserves the slowness and hides the traces.
- **Copying XPath.** It works but does not pierce shadow roots, whereas CSS and role locators do. Replace it as each test is moved.
- **Silent dialog dismissal in delete tests.** The ported test passes if it only checks that the page is still there. Assert that the row vanished.
- **Losing proxy, client-certificate or download settings** that lived in browser profiles. List the capabilities in use before starting.
- **Counting ported tests as progress.** Track journeys retired from Selenium instead.

## Verify

- For five seeded defects, the new suite detects every one the old suite did.
- `--repeat-each=10` over ported specs gives a flake rate below that recorded in step 1.
- No spec imports the Selenium client, and no CI job starts a Grid container.

## References

- [Playwright locators and strictness](https://playwright.dev/docs/locators)
- [Playwright dialogs](https://playwright.dev/docs/dialogs)
- [Selenium waiting strategies](https://www.selenium.dev/documentation/webdriver/waits/)
