---
name: test-mobile-apps-with-maestro-or-appium
description: Choose between Maestro and Appium and build mobile UI tests with stable identifiers, controlled app state and permissions on emulators and devices. Use when mobile E2E flows fail to find elements, each Appium step takes ten seconds, login state survives between iOS runs, permission prompts block a flow, or a team is starting mobile UI automation. Not for in-process unit or screenshot tests.
license: MIT
metadata:
  subcategory: e2e
  technologies: maestro, appium, android, ios, react native, flutter
  stage: test
  level: mid
  environment: emulator, simulator, device
  tools: maestro, appium
  outputs: tool choice, flows with ids, reset policy, device matrix
  related: write-stable-playwright-tests, fix-flaky-tests, symbolicate-and-triage-mobile-crashes, implement-mobile-accessibility
  version: '1.0'
  provenance: original
---

# Test mobile apps with Maestro or Appium

End state: a handful of flows cover the journeys that matter on the release build, each starts from a known state, and elements are found by identifier.

## Decisions

| Situation | Choose |
|---|---|
| Smoke journeys, small team, cross-platform app | Maestro: YAML, built-in waiting |
| Rich logic, existing page objects, device-farm contracts, deep device control | Appium |
| Android only, needs in-process synchronisation | Espresso or Compose tests |
| iOS only | XCUITest |
| Validation rules, many input variants | None of these. Test below the UI |

## Workflow

1. **Expose identifiers first.** They land in the accessibility tree, so check with `maestro studio` or Appium Inspector.
   - React Native: `testID`. On iOS a parent with `accessible={true}` merges its children, so a button inside is missing from the tree although it is on screen.
   - Compose: `Modifier.semantics { testTagsAsResourceId = true }` on the root, or test tags never appear as resource ids.
   - Flutter: `Semantics(identifier: ...)`. Widget keys are not visible to Maestro.
2. **Start every flow from a defined state.**

   ```yaml
   appId: com.example.shop
   ---
   - launchApp:
       clearState: true
       clearKeychain: true
       permissions: { notifications: deny, location: allow }
   - tapOn:
       id: "email"
   - inputText: "qa@example.com"
   - tapOn: "Continue"
   - extendedWaitUntil:
       visible: "Your orders"
       timeout: 20000
   ```

   `clearState` does not cover the iOS keychain, which survives even reinstalling the app. That is how a "logged out" test starts logged in.
3. **Set permissions deliberately.** Maestro grants all by default, so the denied path is never seen. In Appium, `appium:autoGrantPermissions` (Android) and `appium:autoAcceptAlerts` (iOS) have the same blind spot.
4. **Seed through the backend**, and pass the server address or test token as launch arguments.
5. **Run the release variant.** R8 shrinking, Hermes bytecode and signing problems are absent from debug builds.
6. **Pick devices from analytics**: the lowest supported OS, the most common device, one small screen, one low-memory device. Pull requests get one emulator; the matrix runs nightly.
7. **Parallelise** with `maestro test --shard-split=3 flows/`. `--shard-all` runs everything on each device instead.

## Slow or stuck steps

- **About ten seconds per Appium command** on a screen with an endless animation or video: both drivers wait for the app to become idle, up to 10 s by default. On UiAutomator2 lower it with `driver.setSetting("waitForIdleTimeout", 500)`; on XCUITest use `appium:waitForIdleTimeout`. Better still, disable that animation in test builds.
- **Maestro finds nothing though the text is there**: `text` is a regular expression matched against the whole string. "Continue" does not match "Continue (2)", and `$`, `(`, `[` need escaping.
- **A tap registers but nothing happens** while a sheet is moving: insert `waitForAnimationToEnd`, or set `retryTapIfNoChange: true`.

## Pitfalls

- **`appium:noReset: true`** to save time makes test order significant.
- **A Maestro `retry` block around a journey** turns an app that works half the time into a pass. Limit it to one unstable step; the maximum is 3.
- **Coordinates and `index`** break on another screen size or locale.
- **The keyboard covers the button** on small screens only. Dismiss it explicitly.

## Verify

- Run each flow 20 times on a freshly created emulator.
- Run flows in reverse order and get the same results.
- Block the login endpoint. The flow fails at the login step with a screenshot.

## References

- [Maestro launchApp](https://docs.maestro.dev/reference/commands-available/launchapp)
- [Maestro wait commands](https://docs.maestro.dev/maestro-flows/flow-control-and-logic/wait-commands)
- [Appium XCUITest capabilities](https://appium.github.io/appium-xcuitest-driver/latest/reference/capabilities/)
- [Appium UiAutomator2 driver](https://github.com/appium/appium-uiautomator2-driver)
