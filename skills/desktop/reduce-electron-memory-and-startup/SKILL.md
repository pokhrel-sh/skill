---
name: reduce-electron-memory-and-startup
description: Cut Electron launch time and resident memory by measuring per-process cost, bundling and deferring main-process code, and removing surplus renderers. Use when an Electron app shows a blank window at launch, takes seconds to open, uses gigabytes with a few windows, or leaks after closing views. Not for heap leaks inside one web page; see find-browser-memory-leaks.
license: MIT
metadata:
  subcategory: frameworks
  technologies: electron, nodejs, chromium
  stage: optimize
  level: senior
  environment: windows, macos, linux
  tools: chrome devtools, contenttracing, app.getappmetrics
  outputs: startup trace, per-process memory table, reduced budget with regression check
  related: find-browser-memory-leaks, find-nodejs-memory-leaks, choose-desktop-application-framework, secure-electron-applications
  version: '1.0'
  provenance: original
---

# Reduce Electron memory and startup time

End state: a cold-start number and a per-process memory table from a packaged build, both lower than the baseline, with a CI check that stops them drifting back.

## Workflow

1. **Measure the packaged, signed app on a cold machine.** Development runs load thousands of loose files and skip antivirus scanning, so they mislead in both directions. Reboot between cold runs or you are timing the OS page cache.
2. **Timestamp four points**: process start (`process.getCreationTime()`), `app` `ready`, first `did-finish-load`, and a renderer mark when the UI is usable. The largest gap decides which section below applies.
3. **Profile the main process** when the gap is before `ready`. Launch with `--inspect-brk`, attach from `chrome://inspect` and record a CPU profile, or use `contentTracing`. Look for synchronous `require` chains and `fs.*Sync`.
4. **Bundle main and preload into single files.** Module resolution inside ASAR is many small reads; a bundler turns hundreds into one. Keep native modules external and unpacked.
5. **Defer what the first screen does not need**: updater, telemetry, spell-check dictionaries, crash upload. Trigger these from a renderer "ready" message rather than a fixed timeout, which slow machines hit mid-render.
6. **Paint early.** Create the window with `show: false`, set `backgroundColor` to match the theme, and show on `ready-to-show`. For heavy apps that event is late, so show a themed skeleton instead of waiting for data.
7. **Inventory processes** with `app.getAppMetrics()`. Every top-level site instance normally costs a renderer. Replace hidden windows kept "for speed" with one reusable window, and move background jobs from hidden renderers to `utilityProcess`.
8. **Release views explicitly.** Closing a `BaseWindow` does not destroy the `webContents` of its `WebContentsView` children. Call `view.webContents.close()` in the window's `closed` handler.

## Decisions

| Finding | Do |
|---|---|
| Main thread busy before `ready` | Bundle, lazy import, and if still slow, a V8 startup snapshot |
| Long white window after `ready` | Split the renderer bundle, inline critical CSS, stop awaiting IPC before first paint |
| Memory scales with windows | Share one renderer per workspace, discard background views and restore from saved state |
| One renderer grows forever | Heap snapshots in that page, not Electron tuning |
| GPU process dominates | Fewer composited layers, smaller canvases, close offscreen views |

## Pitfalls

- **Summing resident size across processes overstates usage**, because shared framework pages are counted once per process. Compare private memory on Windows and the physical footprint shown by Activity Monitor on macOS.
- **`paintWhenInitiallyHidden: false` together with `ready-to-show`** never shows the window, since the event does not fire.
- **`backgroundThrottling: false` set for one timer** keeps the whole window rendering at full rate while hidden. Move the timer to main.
- **Raising `--max-old-space-size` past about 4 GB does nothing.** Electron builds V8 with pointer compression, so the JavaScript heap cannot exceed that. Large data belongs in `ArrayBuffer`s or another process.
- **Disabling the GPU process to save memory** moves rasterisation to the CPU and usually costs battery and scroll smoothness.
- **Blocking `ipcRenderer.sendSync` during load** serialises renderer startup behind main; it is a common hidden cause of a slow first paint.

## Verify

- Median and worst of at least ten cold starts, before and after, on the slowest hardware you support.
- Open and close every window type 20 times. The process count returns to the starting value and private memory plateaus.
- Idle the app for ten minutes with windows hidden: CPU stays near zero in the per-process metrics.
- CI launches the packaged app, reads the usable-UI mark, and fails beyond an agreed margin over the baseline.

## References

- [Electron performance guide](https://www.electronjs.org/docs/latest/tutorial/performance)
- [app.getAppMetrics](https://www.electronjs.org/docs/latest/api/app#appgetappmetrics)
- [BaseWindow resource management](https://www.electronjs.org/docs/latest/api/base-window)
