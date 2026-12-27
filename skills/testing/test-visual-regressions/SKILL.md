---
name: test-visual-regressions
description: Set up screenshot comparison for web UI with a fixed rendering environment, sensible thresholds and a review step so real layout breaks are caught and font noise is not. Use when baselines differ between macOS and CI, screenshots flicker on dates or animations, a CSS change broke another page unnoticed, or the diff threshold keeps being raised. Not for GPU renderer output; see test-renderers-with-image-diffs.
license: MIT
metadata:
  subcategory: e2e
  technologies: playwright, css
  stage: test
  level: mid
  environment: browser, docker
  tools: playwright, docker
  outputs: baseline set, pinned rendering image, threshold policy, review process
  related: write-stable-playwright-tests, use-snapshot-tests-judiciously, test-renderers-with-image-diffs, automate-accessibility-checks
  version: '1.0'
  provenance: original
---

# Test visual regressions

End state: baselines are produced and compared in one pinned image, a diff means that something changed, and a person approves each new baseline.

## Workflow

1. **Choose the subjects.** Component states (default, hover, error, long text, empty) in isolation give small diffs with an obvious owner. Add a few full pages for layout. Do not screenshot everything that has a URL.
2. **Fix the renderer.** Generate and compare in the same container, matching the installed Playwright version:

   ```bash
   docker run --rm --platform linux/amd64 -v "$PWD":/w -w /w \
     "mcr.microsoft.com/playwright:v${PW_VERSION}-noble" \
     sh -c "npm ci && npx playwright test --grep @visual --update-snapshots"
   ```

   Pin the platform. An Apple silicon machine otherwise pulls the arm64 image, whose text rasterisation can differ from x86 CI. Use a named volume for `node_modules`, or this overwrites the host's.
3. **Remove volatility before adding tolerance**: fixed clock (`page.clock.setFixedTime`), seeded data, stubbed avatars and maps, a `stylePath` stylesheet hiding carets, videos and iframes. `toHaveScreenshot` already disables animations and retries until two consecutive captures agree.
4. **Set thresholds knowing what each does.** `threshold` (0.2 by default) is the colour difference allowed *per pixel*. `maxDiffPixels` is how many pixels may exceed it. Start with zero extra pixels and raise it per test with a comment.
5. **Lock the update path.** With the default update mode, a missing baseline is written and that test fails. `missing` mode passes instead, so do not use it as the CI gate. Update by an explicit job that commits images from the pinned container.
6. **Review images, not a green tick.** Attach expected, actual and diff to the pull request, and name a design owner for shared components.

## What the numbers hide

- **`maxDiffPixelRatio: 0.01` on a 1280 by 720 page permits 9,216 changed pixels**, a 96 by 96 square. A vanished icon or a wrong button label fits. Prefer an absolute count and element-level shots.
- **A subtle colour change**, such as light grey text getting lighter, can sit below 0.2 on every pixel. Assert design tokens separately with `toHaveCSS`.
- **Masks** paint over the element's box. They hide all content changes there, including a broken image.

## Pitfalls

- **Full-page shots with lazy images** record placeholders below the fold. Scroll through first, or force eager loading.
- **Hover state from the previous click.** Move the mouse to a neutral place before capture.
- **Scrollbars** differ between headed and headless mode. Compare only headless runs.
- **Browser upgrades change many baselines at once.** Upgrade in a change of its own, so that nothing real is approved in the crowd.
- **A baseline captured with the bug present** protects the bug. The first image needs the closest review.
- **Repository growth.** Images are not diffable in git; use Git LFS or a hosted service once they reach some hundreds of megabytes.

## Verify

- Ten consecutive runs on unchanged code give no diff.
- Shift one component by 2 px and change one label by a letter. Both are reported.
- A developer on another operating system regenerates the baselines, and `git status` stays clean.

## References

- [Playwright visual comparisons](https://playwright.dev/docs/test-snapshots)
- [Playwright Docker images](https://playwright.dev/docs/docker)
