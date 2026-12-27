---
name: build-terminal-user-interfaces
description: Build full-screen or inline interactive terminal apps with Bubble Tea, Ratatui, Textual or Ink that restore the terminal, survive resize and work over SSH and tmux. Use when a crash leaves the shell without echo, keys fire twice on Windows, the screen flickers, borders misalign around emoji, or a picker must still work inside a pipe.
license: MIT
metadata:
  subcategory: cli
  technologies: go, rust, python, bubble tea, ratatui, textual, ink
  stage: implement
  level: mid
  environment: terminal
  tools: terminal emulator, tmux, asciinema or vhs
  outputs: event loop with cleanup, headless interaction tests, terminal compatibility notes
  related: design-command-line-interfaces, handle-unix-signals-correctly, design-keyboard-interaction-models, design-high-density-professional-interfaces
  version: '1.0'
  provenance: original
---

# Build terminal user interfaces

End state: the interface redraws without flicker, never blocks on I/O, and gives the shell back intact on every exit path, including panic, `SIGTERM` and Ctrl-Z.

## Decisions

| Need | Mode |
|---|---|
| The result matters after exit (picker, prompt, progress) | Inline, drawn below the prompt, final state left in scrollback |
| A workspace the user lives in | Alternate screen |
| The tool is used inside `$(...)` or a pipe | Draw to `/dev/tty` (or stderr) and print only the selection on stdout |

Pick the library by the language already in the repository. For Go, Bubble Tea v2 lives at `charm.land/bubbletea/v2`, and alternate screen and mouse mode are now fields on the `tea.View` returned by `View()`, not program options. Most tutorials still show v1.

## Workflow

1. **Install cleanup before entering raw mode**: leave the alternate screen, show the cursor, disable mouse and bracketed paste, restore the saved terminal attributes. Hook it to normal return, panic and termination signals. `ratatui::init()` installs a panic hook that does this; a hand-built `Terminal` does not.
2. **Keep the update function pure and fast.** Network and disk work runs elsewhere and returns as a message. If anything in the update path can take over about 50 ms, typing visibly lags.
3. **Draw from state, once per frame.** Coalesce events and cap the frame rate instead of redrawing per message. A burst of log lines should cost one frame.
4. **Lay out from the current size, every time.** Handle a terminal smaller than your minimum by drawing a "need 80x24" notice, not by panicking on a negative width.
5. **Measure cells, not characters.** CJK and most emoji occupy two cells and combining marks none. Use the library's width function for truncation and padding.
6. **Send logs to a file.** Anything written to stdout or stderr while the UI is up corrupts the frame, and that includes a dependency's warnings.
7. **Handle suspension.** In raw mode Ctrl-Z arrives as a key. Restore the terminal, stop the process, then re-enter raw mode and repaint fully on resume.

## Pitfalls

- **Every key acts twice on Windows.** Crossterm reports press and release there. Filter on `KeyEventKind::Press`.
- **Escape feels delayed.** A lone Esc is ambiguous with the start of a sequence, so parsers wait, and tmux adds its own `escape-time` (500 ms in older releases). Do not make Esc the only way to do something frequent.
- **Pasting runs commands.** Without bracketed paste, pasted text arrives as individual key presses and hits your single-letter shortcuts.
- **Ctrl-I is Tab and Ctrl-M is Enter** in the legacy encoding. Binding them separately works only on terminals with an extended keyboard protocol.
- **Tearing over SSH** is latency between partial writes. Buffer the frame into one write; terminals supporting synchronized output (DEC mode 2026) then swap it atomically, and others ignore the sequence.
- **Colour-only state** disappears for some users and under `NO_COLOR`. Pair colour with a symbol or label.

## Verify

- Force a panic, `kill -TERM` the process, and press Ctrl-Z then `fg`. After each, `stty -a` should show `echo` and `icanon`, and the cursor should be visible.
- Drive it headlessly: Ratatui's `TestBackend`, Textual's `run_test()` pilot, or a pseudo-terminal harness. Assert on the rendered cells after a key sequence, at two sizes.
- Look at it for real in tmux, over SSH, in a light theme and at 80 columns. Passing buffer tests say nothing about contrast or alignment.
- Run `tool | cat` and `tool </dev/null`. Both must exit with a message, not hang.

## References

- [Ratatui panic hooks](https://ratatui.rs/recipes/apps/panic-hooks/)
- [Bubble Tea v2 upgrade guide](https://github.com/charmbracelet/bubbletea/blob/main/UPGRADE_GUIDE_V2.md)
- [Textual testing guide](https://textual.textualize.io/guide/testing/)
