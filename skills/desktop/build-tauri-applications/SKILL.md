---
name: build-tauri-applications
description: Structure a Tauri 2 desktop app with scoped capabilities, non-blocking commands, sidecars and per-platform WebView testing. Use when a Tauri window freezes during an invoke, a call fails with "not allowed" or "Command not found", a sidecar is missing in the bundle, or local data vanishes after a config change. Not for picking a framework; see choose-desktop-application-framework.
license: MIT
metadata:
  subcategory: frameworks
  technologies: tauri, rust, typescript
  stage: implement
  level: mid
  environment: windows, macos, linux
  tools: cargo, tauri cli
  outputs: command layer, capability files, bundle configuration, cross-webview test list
  related: choose-desktop-application-framework, implement-desktop-auto-updates, design-rust-error-types, shrink-rust-build-times-and-binaries, package-linux-apps-as-flatpak-appimage-deb
  version: '1.0'
  provenance: original
---

# Build a Tauri 2 application

End state: the frontend can reach only the commands each window needs, long work never blocks the UI thread, and the app has been exercised on all three system WebViews.

## Workflow

1. **Decide the command boundary.** Commands are your public API to untrusted-ish web code. Name them after user intent (`export_report`), take typed structs, and return `Result<T, E>` where `E` implements `Serialize`, so the UI receives a structured error instead of a string.
2. **Make slow commands async.** A command declared without `async` runs on the main thread, and the window stops responding until it returns. Put blocking or CPU-heavy work inside `tauri::async_runtime::spawn_blocking`, because an async function that blocks merely stalls a runtime worker instead.

   ```rust
   #[tauri::command]
   async fn export_report(app: tauri::AppHandle, id: String) -> Result<String, ExportError> {
       tauri::async_runtime::spawn_blocking(move || run_export(&app, &id))
           .await
           .map_err(|_| ExportError::Cancelled)?
   }
   ```

   Async commands cannot simply take `&str`; use `String`, or return a `Result` when a borrowed `State` is needed.
3. **Move bytes efficiently.** Returning `Vec<u8>` serialises to a JSON number array. Use `tauri::ipc::Response` for one buffer and a `Channel` for progress or streams.
4. **Write capabilities per window.** Files in `src-tauri/capabilities/` are all enabled automatically until you list some in `tauri.conf.json`; from then on only the listed ones apply. Scope filesystem and shell permissions to specific directories and named commands.
5. **Restrict your own commands too.** Everything in `invoke_handler` is callable from every window unless you declare it through `AppManifest::commands` in `build.rs` and grant it in a capability. Teams often scope plugins and leave their own, more powerful commands open.
6. **Package sidecars with the target triple suffix**: `externalBin: ["binaries/tool"]` needs `binaries/tool-aarch64-apple-darwin` on disk. Get the suffix from `rustc --print host-tuple`. From Rust call `sidecar("tool")` with the file name only; from JavaScript use the configured path string.
7. **Test on each engine.** WebView2 updates itself on Windows, WKWebView is frozen to the user's macOS version, and WebKitGTK depends on the distribution. Set the build target of your bundler to the oldest Safari you support, not to current Chrome.
8. **Build each platform on that platform**, and build Linux artifacts on the oldest distribution you support, since glibc compatibility only goes forward.

## Pitfalls

- **Capabilities merge.** A window matched by two capability files receives the union, so a broad `"windows": ["*"]` file silently undoes a careful narrow one. Matching uses window labels, not titles.
- **Changing `useHttpsScheme` changes the page origin.** IndexedDB, localStorage and cookies from the old origin become unreachable, which users report as data loss. Pick it before the first release, and keep important data on the Rust side.
- **Holding a `std::sync::MutexGuard` across `.await`** fails to compile with a "future cannot be sent" error far from the cause. Copy what you need out of the state and drop the guard first.
- **A service left by a sidecar** outlives the window when the app crashes. Have the child exit when its stdin closes.
- **Allowing a remote URL to call commands**: on Linux and Android the runtime cannot tell an embedded iframe from the window itself, so third-party frames inherit that access.

## Verify

- Run a five-second command and drag the window. It keeps repainting.
- From a second, low-privilege window, `invoke` a privileged command and confirm it is refused.
- Install the bundle on a clean VM without developer tools; sidecars start and the WebView runtime is present or gets installed.
- Upgrade from the previous public version and check that stored settings survive.

## References

- [Calling Rust from the frontend](https://v2.tauri.app/develop/calling-rust/)
- [Capabilities](https://v2.tauri.app/security/capabilities/)
- [Embedding external binaries](https://v2.tauri.app/develop/sidecar/)
