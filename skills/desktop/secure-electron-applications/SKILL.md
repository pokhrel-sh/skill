---
name: secure-electron-applications
description: Harden an Electron app so a script injection in the renderer cannot become code execution on the machine. Use when auditing webPreferences, preload bridges, ipcMain handlers, shell.openExternal, custom protocols or fuses, or when a review flags nodeIntegration, contextIsolation or "remote content with Node access". Not for sizing or startup work; see reduce-electron-memory-and-startup.
license: MIT
metadata:
  subcategory: frameworks
  technologies: electron, javascript, typescript
  stage: implement
  level: senior
  environment: windows, macos, linux
  tools: '@electron/fuses, devtools'
  outputs: hardened window defaults, validated ipc surface, flipped fuses, regression checks
  related: design-desktop-ipc-protocols, design-security-boundaries-and-sandboxing, prevent-path-traversal, sign-and-notarize-macos-apps, sign-windows-binaries-and-build-msix
  version: '1.0'
  provenance: original
---

# Harden an Electron application

End state: arbitrary JavaScript running in any renderer can call only the handful of typed operations you chose to expose, and the shipped binary cannot be repurposed as a Node interpreter.

## Discover

- List every `BrowserWindow`, `WebContentsView` and `<webview>` with its `webPreferences`. Modern defaults are safe (context isolation since Electron 12, sandbox since 20), so look for code that switches them off. `nodeIntegration: true` disables the sandbox for that window even when nobody wrote `sandbox: false`.
- List every `ipcMain.handle` and `ipcMain.on` channel and what the worst argument could do. This is the real attack surface.
- Find every place a URL from content, a deep link or a server reaches `shell.openExternal`, `loadURL` or a file path.

## Workflow

1. **Shrink the bridge first.** Expose one function per operation, never a generic `send(channel, ...args)`. A pass-through bridge lets injected script call every handler in the app.

   ```javascript
   contextBridge.exposeInMainWorld('files', {
     openRecent: (id) => ipcRenderer.invoke('files:open-recent', id),
     onProgress: (cb) => ipcRenderer.on('files:progress', (_e, pct) => cb(pct)),
   });
   ```

   Drop the event object as above: it carries references the page should not hold.
2. **Check the sender in each privileged handler.** Parse `event.senderFrame.url` with `new URL()` and compare `origin` (or protocol plus host for a custom scheme). `startsWith('https://example.com')` also matches `https://example.com.attacker.net`. `senderFrame` can be null once the frame has navigated away; treat that as a rejection.
3. **Validate arguments in main.** Pass opaque IDs and look paths up in main; do not accept a path from the renderer unless it came from a dialog main itself opened.
4. **Pin navigation.** In `app.on('web-contents-created')`, deny `will-navigate` to unknown origins and return `{ action: 'deny' }` from `setWindowOpenHandler`, sending approved links outside.
5. **Allowlist `openExternal` by scheme**, usually `https:` and `mailto:`. `file:`, `smb:` and vendor schemes can start programs or leak credentials.
6. **Set a permission handler on every session.** Without `setPermissionRequestHandler`, Electron approves all permission requests. Partitions have their own session, so the default session's handler does not cover them.
7. **Serve local UI from a custom protocol** registered with `protocol.handle` instead of `file://`, normalise the requested path, and reject anything that leaves the bundle. Then set a CSP without `unsafe-inline` for scripts.
8. **Flip fuses, then sign.** Changing them afterwards breaks the signature. Turn off `RunAsNode`, `EnableNodeOptionsEnvironmentVariable` and `EnableNodeCliInspectArguments`; turn on `OnlyLoadAppFromAsar` and `EnableEmbeddedAsarIntegrityValidation` (macOS and Windows only, off by default).

## Pitfalls

- **Disabling `RunAsNode` breaks `child_process.fork` in main.** Move that work to `utilityProcess.fork` before flipping it.
- **`RunAsNode` left on is not a local curiosity.** Malware can launch your signed app with `ELECTRON_RUN_AS_NODE=1` and inherit the privacy permissions users granted it.
- **ASAR integrity without `OnlyLoadAppFromAsar`** can be sidestepped by placing an unpacked `app` directory where Electron searches.
- **Staying several majors behind.** Chromium fixes are public before you ship them; an old Electron is a known-exploit target regardless of your own code.

## Verify

- In a renderer's DevTools, `typeof require` and `typeof process` are both `undefined`, and the exposed object lists only intended functions.
- `npx @electron/fuses read --app "$APP_PATH"` on the packaged artifact shows the intended state.
- Change one byte in the packaged `app.asar`: the app refuses to start.
- An automated test loads a page from an unapproved origin in a frame and gets a rejection from each privileged channel.
- `ELECTRON_RUN_AS_NODE=1` with `-e "console.log(1)"` starts the normal app instead of printing `1`.

## References

- [Electron security checklist](https://www.electronjs.org/docs/latest/tutorial/security)
- [Electron fuses](https://www.electronjs.org/docs/latest/tutorial/fuses)
- [ASAR integrity](https://www.electronjs.org/docs/latest/tutorial/asar-integrity)
