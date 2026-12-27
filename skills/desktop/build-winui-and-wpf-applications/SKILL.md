---
name: build-winui-and-wpf-applications
description: Build or repair .NET Windows desktop apps in WPF or WinUI 3, covering deployment mode, dispatcher use, virtualisation, DPI and binding leaks. Use when a picker throws a COM error for a missing window handle, a DataGrid is slow, bindings fail silently, text is blurry on a second monitor, or an unpackaged WinUI app will not start on another PC.
license: MIT
metadata:
  subcategory: frameworks
  technologies: wpf, winui 3, .net, windows app sdk
  stage: implement
  level: mid
  environment: windows
  tools: visual studio, dotnet cli, perfview
  outputs: project configuration, responsive views, binding error gate, deployable build
  related: sign-windows-binaries-and-build-msix, implement-desktop-accessibility-apis, choose-desktop-application-framework, analyze-windows-performance-with-etw
  version: '1.0'
  provenance: original
---

# Build WinUI 3 and WPF applications

End state: the app starts on a clean machine in its chosen deployment mode, stays responsive with production-size data, and reports binding failures instead of hiding them.

## Decisions

- **Existing WPF app:** stay on WPF and move to current .NET. Rewriting views for WinUI rarely pays unless you need its controls or materials.
- **New app needing notifications, share targets or background tasks:** WinUI 3 packaged with MSIX, because package identity unlocks those features.
- **New app installed by an existing MSI or xcopy:** unpackaged, with `WindowsPackageType` set to `None` and `WindowsAppSDKSelfContained` set to `true` if you cannot install the runtime. Framework-dependent unpackaged apps fail at startup where the Windows App Runtime is missing, which is why they work only on developer PCs.
- Each Windows App SDK release has its own support end date. Check the release channel page before pinning a version.

## Workflow

1. **Fix deployment mode first**, then test on a VM with no SDKs. It changes which APIs work.
2. **Declare per-monitor DPI awareness.** WinUI does so by default. WPF needs `PerMonitorV2` in `app.manifest`; without it Windows bitmap-stretches the window on a monitor with another scale.
3. **Give pickers an owner.** WinRT pickers and dialogs in a desktop process need `InitializeWithWindow.Initialize(picker, WindowNative.GetWindowHandle(window))` before showing.
4. **Marshal to the UI thread deliberately.** WPF: `Dispatcher.InvokeAsync`. WinUI: `DispatcherQueue.TryEnqueue`, whose `false` return means the queue is shutting down and your work was dropped. Never block with `.Result` on the UI thread; the continuation needs that thread.
5. **Keep lists virtualised.** Confirm by counting realised containers in the live visual tree: it should be near the visible row count, not the item count.
6. **Prefer `x:Bind` in WinUI**, remembering that its default mode is `OneTime`, unlike `Binding`. "The value never updates" is usually this.
7. **Make binding errors loud.** In WPF debug builds attach a listener to `PresentationTraceSources.DataBindingSource` that throws, and run UI tests with it active.

## Pitfalls

- **Virtualisation silently off in WPF.** A `ListView` inside a `StackPanel` or an outer `ScrollViewer` gets infinite height and realises everything. Grouping disables it unless `VirtualizingPanel.IsVirtualizingWhenGrouping` is `True`, and `ScrollViewer.CanContentScroll="False"` disables it as well; use `ScrollUnit="Pixel"` for smooth scrolling.
- **Binding to a plain CLR property leaks.** When the source implements neither `INotifyPropertyChanged` nor a dependency property, WPF tracks it through a `PropertyDescriptor` held in a static table, keeping the view model alive. Implement the interface even on immutable models, or bind `OneTime`.
- **Unfrozen brushes and bitmaps** created on a worker throw when used by the UI and cost change tracking. Call `Freeze()`.
- **`PublishTrimmed` on WPF** is unsupported and the SDK blocks it. Use ReadyToRun to improve startup.
- **Running elevated** breaks drag and drop from Explorer, and app notifications fail without an error. Elevate a small helper instead of the UI.
- **`async void` outside event handlers** turns an ordinary exception into a process crash with no awaiting caller.

## Verify

- Load the largest real dataset and scroll with the VS Application Timeline or an ETW trace recording; no UI thread stall exceeds 100 ms.
- Drag the window between a 100% and a 150% monitor. Text stays sharp and layout does not jump.
- Open and close each window 50 times, collect, and confirm in a heap snapshot that no closed window or its view model survives.
- The Output window shows zero `System.Windows.Data Error` lines across the main flows.

## References

- [Retrieve a window handle](https://learn.microsoft.com/en-us/windows/apps/develop/ui-input/retrieve-hwnd)
- [Windows App SDK release channels](https://learn.microsoft.com/en-us/windows/apps/windows-app-sdk/release-channels)
- [Deploy unpackaged Windows App SDK apps](https://learn.microsoft.com/en-us/windows/apps/windows-app-sdk/deploy-unpackaged-apps)
- [Optimize WPF control performance](https://learn.microsoft.com/en-us/dotnet/desktop/wpf/advanced/optimizing-performance-controls)
