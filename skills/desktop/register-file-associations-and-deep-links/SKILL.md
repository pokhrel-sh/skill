---
name: register-file-associations-and-deep-links
description: Register document types and custom URL schemes on Windows, macOS and Linux, and route activations into one running instance. Use when double-clicking a file opens a second window or the wrong app, a myapp:// link does nothing or loses its URL on cold start, or an OAuth callback never reaches the desktop app.
license: MIT
metadata:
  subcategory: integration
  technologies: windows shell, launch services, xdg, electron, tauri
  stage: implement
  level: mid
  environment: windows, macos, linux
  tools: lsregister, xdg-mime, regedit
  outputs: manifests and registration, single-instance activation router, link validation
  related: secure-electron-applications, implement-openid-connect-login, prevent-path-traversal, package-linux-apps-as-flatpak-appimage-deb, sign-windows-binaries-and-build-msix
  version: '1.0'
  provenance: original
---

# Register file associations and deep links

End state: opening a file or link reaches the already running instance or starts one, arrives exactly once, and is validated before anything happens.

## Workflow

1. **Build one activation router** that accepts a normalised list of file paths and URLs. Every platform entry point feeds it, and it queues items until the UI is ready. Most cold-start bugs are activations delivered before a listener existed.
2. **Handle each delivery route.**
   - macOS: an Apple event, not arguments. In Electron subscribe to `open-url` and `open-file` at the top level of the main script, before `ready`.
   - Windows and Linux: command-line arguments to a *new* process. Take a single-instance lock, forward to the first instance, exit.
   - Packaged Windows apps: activation arguments through `AppInstance`; redirect to the main instance before creating a window.
3. **Declare on macOS in `Info.plist`.** Use `UTExportedTypeDeclarations` only for a format you own; for others' formats import the type and set `LSHandlerRank` to `Alternate`, or you take over defaults users chose.
4. **Declare on Windows per user** under `HKCU\Software\Classes`, with a versioned ProgID for files. A scheme key needs an empty string value literally named `URL Protocol`, without which the shell ignores it. Quote the argument: `"C:\...\app.exe" "%1"`. Afterwards call `SHChangeNotify(SHCNE_ASSOCCHANGED, ...)`.
5. **Declare on Linux in the `.desktop` file**: `MimeType=application/x-myformat;x-scheme-handler/myapp;` and `Exec=myapp %U`. Ship a shared-mime-info XML for new formats, and run `update-desktop-database`. Without `%U` or `%u` the app launches with no argument.
6. **Validate as untrusted input.** Any web page can fire your link. Parse with a URL parser, accept a fixed set of routes, and require confirmation for anything that changes data. Never pass a link's parameter to a shell or use it as a file path.

## Pitfalls

- **You cannot make yourself the default on Windows.** The `UserChoice` key is protected by a hash; writing it resets the association. Open the Default Apps settings page and let the user pick.
- **Wrong copy launches on macOS.** Launch Services remembers every build, including ones in DerivedData and mounted disk images. Inspect with `lsregister -dump`, delete stale copies, and test on a clean account.
- **Development registration misleads.** On macOS a scheme works only for the packaged app; on Windows an unpackaged Electron run needs `setAsDefaultProtocolClient(scheme, process.execPath, [path])`.
- **Custom schemes for OAuth can be claimed by any app.** Use a loopback redirect or claimed HTTPS link where the provider allows it, and always PKCE.
- **Argument position is not stable.** Chromium-based shells reorder and add switches in `second-instance`, so search the array for your scheme or for an existing file instead of reading a fixed index.
- **Relative paths** in a forwarded command line resolve against the *second* process's working directory; forward that directory along with the arguments.
- **Uninstall leaves dead handlers.** Remove only values that still point at your ProgID, so a newer app's registration survives.

## Verify

- For each OS test the four cases: cold and warm start, file and link. Exactly one window reacts and the payload is complete.
- Select 20 files in Explorer or Finder and press Open. One instance receives all of them.
- Try names with spaces, `&`, `%20`, emoji and more than 260 characters.
- Send `myapp://unknown/../../x` and a link with a 1 MB query. The app rejects both and stays usable.

## References

- [Electron deep links](https://www.electronjs.org/docs/latest/tutorial/launch-app-from-url-in-another-app)
- [Registering an application to a URI scheme (Windows)](https://learn.microsoft.com/en-us/previous-versions/windows/internet-explorer/ie-developer/platform-apis/aa767914%28v=vs.85%29)
- [Desktop Entry specification: Exec key](https://specifications.freedesktop.org/desktop-entry-spec/latest/exec-variables.html)
- [OAuth 2.0 for native apps](https://www.rfc-editor.org/rfc/rfc8252)
