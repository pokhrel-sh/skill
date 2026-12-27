---
name: write-neovim-plugins
description: Write Neovim plugins in Lua that load lazily by themselves, avoid deprecated APIs and come with health checks and headless tests. Use when a plugin adds startup time, when E5560 "must not be called in a fast event context" appears, when autocommands fire twice after reload, or when updating for Neovim 0.12 or 0.13.
license: MIT
metadata:
  subcategory: editors
  technologies: lua, neovim
  stage: implement
  level: mid
  environment: neovim
  tools: neovim, luals, stylua
  outputs: plugin with plugin and lua directories, health check, vimdoc, headless tests
  related: build-vscode-extensions, build-language-server, build-terminal-user-interfaces
  version: '1.0'
  provenance: original
---

# Write Neovim plugins

End state: installing the plugin is enough to use it, it costs almost nothing at startup, and `:checkhealth` explains any problem to the user.

## Workflow

1. **Choose the supported range.** The stable release at the end of 2026 is 0.13. State a minimum, test on it and on nightly, and guard newer calls with `vim.fn.has("nvim-0.12") == 1`.
2. **Lay out by when code should load.**

   ```text
   plugin/NAME.lua            always sourced: commands and <Plug> maps only
   ftplugin/FILETYPE.lua      per-buffer behaviour
   lua/NAME/init.lua          loaded on first require
   lua/NAME/health.lua        found by :checkhealth NAME
   doc/NAME.txt               :help NAME
   ```

3. **Put `require` inside the callback**, not at the top of `plugin/NAME.lua`. That single habit makes the plugin lazy for every user, with no plugin-manager configuration:

   ```lua
   if vim.g.loaded_example then return end
   vim.g.loaded_example = true
   vim.api.nvim_create_user_command("Example", function(opts)
     require("example").run(opts.args)
   end, { nargs = "?" })
   vim.keymap.set("n", "<Plug>(ExampleRun)", function() require("example").run() end)
   ```

4. **Do not require `setup()`.** Let it merge configuration only. Defaults must work without it.
5. **Offer `<Plug>` maps** instead of claiming keys. A user mapping to a `<Plug>` name does not error when the plugin is missing.
6. **Run processes with `vim.system()`** and an argument list, so filenames never reach a shell. Its callback runs in a fast context; wrap editor calls in `vim.schedule`.
7. **Own your namespaces.** Create one augroup with `clear = true`, one extmark namespace, and buffer-local autocommands for plugin buffers.
8. **Document and tag.** Users of the built-in `vim.pack` (0.12 and later) and of other managers pin to semver tags; use `vim.deprecate()` for at least one minor release before removing anything.

## Pitfalls

- **The `buffer` key was renamed to `buf`** in the autocommand APIs in 0.13. `buffer` is deprecated, not gone, but `buf` does not exist there on older versions, so choose by version if you support both.
- **0.13 removed the `BufModifiedSet` event.** Use `OptionSet` with the pattern `modified`.
- **0.12 renamed `vim.diff` to `vim.text.diff`** and moved LSP JSON nulls to `vim.NIL`, which is truthy in Lua. `if result.field then` now passes for null.
- **Mixed indexing.** API rows are 0-based and end-exclusive, cursor rows are 1-based, and columns are bytes. Convert LSP positions with the client's `offset_encoding`, or edits land wrong after an emoji.
- **Callbacks that assume the original buffer.** By the time an asynchronous job returns, the user may have closed it. Check `nvim_buf_is_valid` and compare `changedtick` before writing.
- **Setting `filetype` first on a plugin window** lets your later options override the user's `FileType` autocommand. Set it last.
- **Global side effects**, such as changing `updatetime` or `vim.notify`, get your plugin blamed for unrelated bugs.

## Verify

```bash
nvim --clean --headless --cmd "set rtp+=." -c "runtime plugin/example.lua" -c "checkhealth example" -c "%print" -c "qa!"
nvim --clean --cmd "set rtp+=." --startuptime start.log -c "qa!" && grep example start.log
nvim --clean --headless --cmd "set rtp+=." -l tests/run.lua
```

- `start.log` lists `plugin/example.lua` and no `lua/example/` modules.
- Source the plugin twice and trigger the event. The handler runs once.
- Run the tests in CI on the minimum version, stable and nightly; let nightly fail without blocking.
- Uninstall every optional dependency and confirm the health check names what is missing.

## References

- [Neovim: developing Lua plugins](https://neovim.io/doc/user/lua-plugin.html)
- [Neovim: deprecated features](https://neovim.io/doc/user/deprecated.html)
- [Neovim: writing health checks](https://neovim.io/doc/user/health.html)
