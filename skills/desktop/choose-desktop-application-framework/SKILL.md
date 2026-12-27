---
name: choose-desktop-application-framework
description: Pick between Electron, Tauri, Qt, WPF or WinUI, AppKit or SwiftUI, Flutter, Avalonia and similar by testing hard requirements first. Use when starting a desktop app, when debating "Electron or native", when planning a rewrite over memory complaints, or when one codebase must serve Windows, macOS and Linux.
license: MIT
metadata:
  subcategory: frameworks
  technologies: electron, tauri, qt, wpf, winui, swiftui, flutter, avalonia
  stage: design
  level: senior
  environment: windows, macos, linux
  tools: none
  outputs: requirement gates, scored shortlist, spike results, decision record
  related: compare-technical-approaches-with-decision-matrix, build-tauri-applications, secure-electron-applications, build-qt-quick-applications, design-desktop-application-interfaces
  version: '1.0'
  provenance: original
---

# Choose a desktop application framework

End state: a decision record listing the gates that eliminated options, the spike that tested the riskiest assumption, and the condition under which you would revisit it.

## Workflow

1. **Write the gates before the comparison table.** Gates eliminate; preferences only rank. Typical ones: operating systems and minimum versions, Linux as a real target or a courtesy, store distribution, offline install, accessibility obligations, a plugin ecosystem, low-latency input or video, and licence constraints.
2. **Name the team's production language.** A framework that needs a new language adds a hiring and review problem that outlives any memory saving.
3. **Shortlist two**, using the table below.
4. **Spike the thing each option is worst at**, not a hello-world. For web-based shells that is a 100,000-row grid, multi-window drag and drop, and memory with ten documents open. For self-drawn toolkits it is IME composition, a screen reader pass, and native text fields. For native toolkits it is your second platform.
5. **Measure both spikes identically**: packaged build, clean VM, oldest supported hardware, private memory rather than resident, cold start, installer size and update download size.
6. **Record the exit cost.** Keep domain logic in a library with no UI imports, so a wrong choice costs the shell and not the product.

## Decisions

| Choose | When | It will hurt when |
|---|---|---|
| Electron | Web team, identical rendering everywhere matters, large npm surface is acceptable | Many small always-running utilities, tight memory limits, you cannot keep up with Chromium patches |
| Tauri | Web UI plus some Rust, small download, modest UI complexity | You need the same engine on every OS, or advanced web APIs on Linux |
| Qt | One C++ codebase, heavy graphics, embedded or industrial siblings | Commercial licensing or LGPL relinking duties are unacceptable, or designers expect platform-native look |
| WPF or WinUI | Windows only, .NET team, deep shell integration | Another OS appears on the roadmap |
| AppKit with SwiftUI | macOS is the product | Same, in reverse |
| Avalonia | .NET team that needs Linux and macOS too | You depend on a commercial WPF control suite with no equivalent |
| Flutter | Mobile app already in Flutter, custom-branded UI | Rich text editing, native menus and multi-window behaviour are central |

## Pitfalls

- **Comparing hello-world memory.** Frameworks converge as application state grows. A 40 MB baseline difference is irrelevant next to a document model that uses 600 MB.
- **"Tauri uses less memory" read from one process.** The system WebView runs in separate processes that Task Manager may list under another name. Count the whole tree.
- **Static linking of LGPL Qt** without giving users a way to relink. Dynamic linking plus notices is the usual route; have the licence terms reviewed.
- **Assuming .NET MAUI covers Linux.** Microsoft's supported targets do not include it.
- **Rewriting to fix a leak.** If memory grows with time instead of starting high, profile first: the same design will leak in the next framework.
- **Ignoring the updater and installer** until late. Signing, silent updates and per-machine deployment differ more between options than widgets do.

## Verify

- Every eliminated option names the gate it failed, with a link or test that proves it.
- Spike numbers exist for both finalists from the same machine and the same document.
- Someone who uses a screen reader, or a tester running NVDA and VoiceOver, has completed the main task in the spike.
- The record states a revisit trigger, such as "Linux exceeds 10% of seats" or "engine updates slip past 30 days".

## References

- [Tauri webview versions](https://v2.tauri.app/reference/webview-versions/)
- [Qt licensing](https://doc.qt.io/qt-6/licensing.html)
- [Overview of Windows app frameworks](https://learn.microsoft.com/en-us/windows/apps/get-started/)
- [Electron process model](https://www.electronjs.org/docs/latest/tutorial/process-model)
