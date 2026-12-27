---
name: build-qt-quick-applications
description: Structure a Qt 6 Quick app with compiled QML modules, typed C++ models, correct object ownership and measured scene-graph performance. Use when QML objects vanish or crash after garbage collection, bindings stop updating, "module is not installed" appears at run time, or list scrolling stutters. Not for worker threads; see manage-qt-threading-and-signals.
license: MIT
metadata:
  subcategory: frameworks
  technologies: qt 6, qml, c++, cmake
  stage: implement
  level: mid
  environment: windows, macos, linux
  tools: cmake, qmllint, qml profiler
  outputs: qml modules, registered c++ types, lint gate, deployed bundle
  related: manage-qt-threading-and-signals, build-gpu-accelerated-desktop-ui, choose-desktop-application-framework, implement-desktop-accessibility-apis
  version: '1.0'
  provenance: original
---

# Build a Qt Quick application

End state: every QML file belongs to a compiled module that lints clean, C++ exposes typed models with explicit ownership, and frame times are known rather than guessed.

## Workflow

1. **Create modules with `qt_add_qml_module`** rather than hand-written `qmldir` files and `.qrc` entries. It wires the type registration, the ahead-of-time compiler and lint targets together.

   ```cmake
   qt_policy(SET QTP0001 NEW)
   qt_add_qml_module(app_ui
     URI Company.App.Ui
     QML_FILES Main.qml OrderDelegate.qml
     SOURCES ordermodel.h ordermodel.cpp
   )
   ```

   Policy `QTP0001` puts resources under `/qt/qml/`, the engine's default import path. Without it, a module builds and then fails at run time as "not installed".
2. **Register C++ types with `QML_ELEMENT`**, `QML_SINGLETON` or `QML_UNCREATABLE`. Avoid `setContextProperty`: those names are invisible to `qmllint` and to the compiler, so every binding that touches one falls back to the interpreter.
3. **Expose collections as `QAbstractListModel`** with precise `beginInsertRows` and `dataChanged(roles)` calls. Emitting `modelReset`, or returning a `QVariantList` property, destroys and recreates every delegate and loses scroll position.
4. **Declare `required property` in delegates** for each role used. It replaces injected context lookups, documents the delegate and lets the compiler type it.
5. **State ownership at the boundary.** An object returned from a `Q_INVOKABLE` with no parent belongs to the JavaScript engine and can be collected later. Give it a parent, or call `QJSEngine::setObjectOwnership(obj, QJSEngine::CppOwnership)`.
6. **Defer off-screen UI** with `Loader { asynchronous: true }` and `StackView` components instead of `visible: false`, which still instantiates everything.
7. **Deploy with the QML directory named**: `windeployqt --qmldir SRC` and `macdeployqt App.app -qmldir=SRC`. The tools find imports by scanning source, so omitting it ships a binary that starts to a blank window.

## Pitfalls

- **Imperative assignment kills a binding.** `width = 200` in a handler permanently replaces `width: parent.width`. Find these with `QT_LOGGING_RULES="qt.qml.binding.removal.info=true"`, and use `Qt.binding()` or a `Binding` element when assignment is required.
- **Large images decoded at full size.** Set `sourceSize` on `Image`; scaling by `width` alone keeps the entire bitmap in memory and on the GPU.
- **`clip: true` or `layer.enabled` on each delegate** splits batches or allocates a texture per row. Apply clipping once, on the view.
- **`reuseItems: true` without resetting state.** Pooled delegates keep local properties from the previous row; reset them in `onReused`.
- **Anchors combined with a parent `Layout`.** The layout owns geometry, and mixing both gives warnings and unstable sizes. Use `Layout.*` attached properties inside layouts.
- **Import path problems** are quicker to read with `QML_IMPORT_TRACE=1` than to guess at.

## Verify

- `cmake --build BUILD_DIR --target all_qmllint` passes in CI with unqualified access treated as an error.
- `QSG_RENDER_TIMING=1` output on the slowest supported machine keeps render time inside the display's frame interval while scrolling the longest list.
- Run with `QSG_RHI_BACKEND=opengl` as well as the platform default, since driver bugs differ.
- Call `gc()` from a debug button after exercising every C++ factory; no object disappears.
- Launch the deployed folder on a VM that has never had Qt installed.

## References

- [qt_add_qml_module](https://doc.qt.io/qt-6/qt-add-qml-module.html)
- [Property binding and binding removal logging](https://doc.qt.io/qt-6/qtqml-syntax-propertybinding.html)
- [Memory management in the JavaScript engine](https://doc.qt.io/qt-6/qtqml-javascript-memory.html)
- [Qt Quick best practices](https://doc.qt.io/qt-6/qtquick-bestpractices.html)
