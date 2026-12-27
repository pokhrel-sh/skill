---
name: build-computational-notebooks
description: Build a notebook product or custom front end on the Jupyter messaging protocol, or a reactive runtime, with correct execution state, rich outputs and isolation. Use when cells appear to finish before output arrives, first outputs go missing, interrupt does nothing, notebooks give different results when rerun, or untrusted notebooks execute HTML. Not for scheduling notebook jobs; see orchestrate-assets-with-dagster.
license: MIT
metadata:
  subcategory: engines-and-science
  technologies: jupyter, zeromq, python, javascript
  stage: implement
  level: senior
  environment: browser and server
  tools: jupyter-client, nbformat
  outputs: kernel client, document model, output renderer, sandbox
  related: build-spreadsheet-calculation-engine, design-security-boundaries-and-sandboxing, build-collaborative-editing-backend, orchestrate-assets-with-dagster
  version: '1.0'
  provenance: original
---

# Build computational notebooks

End state: cell status always reflects the kernel's true state, a reloaded page recovers outputs, and a notebook from a stranger cannot act as its viewer.

## Decisions

| | Kernel with ordered cells (Jupyter) | Reactive graph (marimo, Observable, Pluto) |
|---|---|---|
| Choose when | Many languages, existing ecosystem and `.ipynb` files | Reproducibility and app-like interactivity matter most |
| State | Hidden; depends on execution history | Derived; downstream cells rerun |
| Restriction | None | A name may be defined in one cell only; mutation across cells is not tracked |

## Workflow

These steps apply to the Jupyter protocol. Use `jupyter-client` or Jupyter Server's REST and WebSocket interface before writing ZeroMQ code.

1. **Correlate by `parent_header.msg_id`.** Give each execution a request ID and route every output, status and reply through it. Order of arrival across channels is not guaranteed.
2. **A cell is finished when two things have occurred**: the `execute_reply` on the shell channel and `status: idle` with the same parent on IOPub. Stopping at the reply loses trailing output.
3. **Avoid the slow-subscriber gap.** IOPub is publish-subscribe, so messages sent before the subscription takes effect are gone. Send `kernel_info_request` and wait until you see its status on IOPub before the first execution.
4. **Handle the output messages fully**: `stream` (append and merge), `display_data`, `update_display_data` (by `display_id`, possibly in another cell), `execute_result`, `error`, and `clear_output` with `wait=true`, which delays clearing until the next output.
5. **Interrupt as the kernelspec says.** `interrupt_mode: signal` means SIGINT to the kernel process; `message` means a request on the control channel. A blocking C extension ignores both, so provide restart as an escalation.
6. **Detect dead kernels** by the heartbeat channel and process exit. Out-of-memory termination yields no message, only silence.
7. **Save outputs server-side** as they arrive, so that closing the tab loses nothing.

## Document format

- `nbformat` 4.5 requires a unique `id` for each cell. Keep them stable, since comments and diffs depend on them.
- Outputs hold several MIME types for one result. Choose the richest you can render safely.
- Strip or store outputs separately for version control. Embedded images make diffs unreadable and may contain personal data.

## Pitfalls

- **Rendering `text/html` output in your main origin is stored cross-site scripting.** Use an iframe on another origin with `sandbox`, or a trust model in which only outputs produced by this user run scripts.
- A kernel is arbitrary code execution. One container per user, with no cloud metadata access, network policy, and CPU, memory and disk limits.
- An infinite print loop kills the browser. Limit rate and total size per cell, and say that output was truncated.
- Carriage returns from progress bars must overwrite a line instead of appending.
- `input()` blocks unless you answer on the stdin channel. Set `allow_stdin: false` when nobody can.
- With queued cells, an error aborts those following if `stop_on_error` is true. Show them as cancelled, not as finished.
- Idle kernels hold GPU memory. Cull on last activity, and exempt running cells.

## Verify

- A cell that prints 10,000 lines and then returns shows all of them before turning to finished, 100 times in succession.
- Reload the page during a long cell; status and output resume.
- Interrupt `time.sleep(60)`, then a long NumPy call, and record what each does.
- Open a notebook whose stored output includes a script reading `document.cookie`; it obtains nothing.
- Restart and run all in CI for the example notebooks.

## References

- [Jupyter messaging protocol](https://jupyter-client.readthedocs.io/en/latest/messaging.html)
- [Notebook file format](https://nbformat.readthedocs.io/en/latest/format_description.html)
- [marimo on reactivity](https://docs.marimo.io/guides/reactivity/)
