---
name: manage-qt-threading-and-signals
description: 'Run work off the Qt GUI thread with worker objects, correct thread affinity, explicit connection types and clean shutdown. Use when you see "QObject::startTimer: Timers cannot be started from another thread", "Cannot create children for a parent that is in a different thread", "QThread: Destroyed while thread is still running", or a frozen window.'
license: MIT
metadata:
  subcategory: frameworks
  technologies: qt 6, c++
  stage: implement
  level: senior
  environment: windows, macos, linux
  tools: threadsanitizer, gdb
  outputs: worker objects, connection audit, shutdown sequence
  related: build-qt-quick-applications, find-memory-bugs-with-sanitizers, use-atomics-and-memory-ordering, apply-cpp-raii-and-smart-pointer-ownership
  version: '1.0'
  provenance: original
---

# Manage Qt threading and signals

End state: only the GUI thread touches widgets and pixmaps, each worker has one known thread, and closing the window mid-job exits cleanly.

## Decisions

| Work | Use |
|---|---|
| One-shot computation returning a value | `QtConcurrent::run` with `QFutureWatcher`, or `QFuture::then(context, ...)` |
| Long-lived service with timers, sockets or a database handle | Worker `QObject` moved to a `QThread` with an event loop |
| Many short tasks | `QThreadPool`, own instance if tasks block, so the global pool is not starved |
| Network requests | None. `QNetworkAccessManager` is already asynchronous on the GUI thread |

## Workflow

1. **Build the worker without a parent and move it.** `moveToThread` does nothing useful for an object with a parent; Qt prints a warning and leaves it where it was.

   ```cpp
   auto *thread = new QThread(this);
   auto *worker = new Importer;              // no parent
   worker->moveToThread(thread);
   connect(thread, &QThread::started,  worker, &Importer::start);
   connect(thread, &QThread::finished, worker, &QObject::deleteLater);
   connect(worker, &Importer::progress, this, &MainWindow::showProgress);
   thread->start();
   ```

2. **Create timers, sockets and `QSqlDatabase` connections inside `start()`**, not in the worker's constructor. The constructor still runs on the caller's thread. Members created there without `this` as parent are not moved along with the worker.
3. **Always pass a context object to lambda connections.** `connect(worker, &W::done, [this]{...})` has no receiver, so it runs directly in the emitting thread and touches the UI from there. `connect(worker, &W::done, this, [this]{...})` queues it.
4. **Send values, not pointers.** Queued arguments are copied; implicitly shared types such as `QImage` and `QByteArray` make this cheap. Use `QImage` in workers and convert to `QPixmap` on the GUI thread.
5. **Coalesce progress.** Queued signals have no back-pressure. A worker emitting per row can enqueue faster than the GUI drains, which looks like a freeze plus growing memory. Emit on a 50 to 100 ms elapsed timer.
6. **Stop cooperatively**: `requestInterruption()`, check `isInterruptionRequested()` in the loop, then `quit()` and `wait()` before the `QThread` object is destroyed. `quit()` only ends the event loop; a loop inside a slot will not notice it.

## Pitfalls

- **Slots added to a `QThread` subclass run in the thread that created it**, not in `run()`. The class represents the handle. Reserve subclassing for a `run()` with no slots.
- **`AutoConnection` is resolved at emission**, by comparing the emitting thread with the receiver's affinity. Moving an object after connecting therefore changes behaviour without any code change at the connection.
- **`BlockingQueuedConnection` to the same thread deadlocks**, and so does a worker blocked on the GUI while the GUI sits in `wait()` during shutdown.
- **`processEvents()` as a cure for a frozen window** permits re-entrancy: the user can press Import twice or close the dialog under the running function.
- **`terminate()`** can stop a thread while it holds the allocator lock, hanging the process later in unrelated code.
- **ThreadSanitizer reports inside Qt itself** are often noise when Qt was not built with instrumentation. Trust reports whose both stacks are in your code, or test against an instrumented Qt build.

## Verify

- Add `Q_ASSERT(thread() == QThread::currentThread())` at the top of worker slots and GUI slots in debug builds, then run the full flow.
- Close the window at random points during a long job, 100 times by script. No hang and no "Destroyed while thread is still running".
- Break in the debugger while busy: the GUI thread is in its event loop, not in your code.
- A run under ThreadSanitizer has no report with two application stacks.

## References

- [Threads and QObjects](https://doc.qt.io/qt-6/threads-qobject.html)
- [QThread](https://doc.qt.io/qt-6/qthread.html)
- [Qt::ConnectionType](https://doc.qt.io/qt-6/qt.html#ConnectionType-enum)
