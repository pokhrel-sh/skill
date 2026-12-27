---
name: build-vscode-extensions
description: Build, test, package and publish VS Code extensions that activate lazily, respect Workspace Trust and work in remote and browser windows. Use when an extension slows startup, works in the debug host but fails once installed, cannot find files over SSH or in Codespaces, or when vsce publishing must move off personal access tokens.
license: MIT
metadata:
  subcategory: editors
  technologies: typescript, vscode, node.js
  stage: implement
  level: mid
  environment: vscode
  tools: vsce, esbuild, vscode test cli
  outputs: bundled vsix, extension host tests, tokenless publish workflow
  related: build-language-server, build-jetbrains-plugins, write-neovim-plugins, publish-packages-to-npm-and-pypi
  version: '1.0'
  provenance: original
---

# Build VS Code extensions

End state: a small bundled VSIX that activates only when needed, passes tests in a real extension host, and is published by CI without a stored token.

## Workflow

1. **Set the API floor deliberately.** `engines.vscode` decides who can install it; keep `@types/vscode` at the same minor, since `vsce` refuses to package types newer than the engine. VS Code forks often lag, so check their base version if you support them.
2. **Let contributions activate you.** Since 1.74, contributed commands, views, languages and custom editors activate the extension without an `activationEvents` entry. Avoid `*`; use `onStartupFinished` if you really need early background work.
3. **Bundle** with esbuild: `platform: "node"`, `format: "cjs"`, `external: ["vscode"]`. esbuild strips types without checking them, so run `tsc --noEmit` beside it. Add a `browser` entry only if you support the web.
4. **Dispose everything.** Push each command, watcher and provider to `context.subscriptions`. Anything left behind duplicates after a reload.
5. **Go through the platform APIs** to survive remote windows: `workspace.fs` for files, `Uri.joinPath` instead of string paths, `env.asExternalUri` for local ports, `SecretStorage` for credentials. Set `extensionKind` to `["workspace"]` if you need the project's files or tools and `["ui"]` if you need the user's machine.
6. **Declare Workspace Trust.** If a workspace setting can name an executable you run, list it in `capabilities.untrustedWorkspaces.restrictedConfigurations` and use `supported: "limited"`. Otherwise opening a hostile repository runs its binary.
7. **Publish from CI.** Global Azure DevOps tokens are retired on 27 January 2027. Create a Trusted Publishing policy in the Marketplace publisher page, grant the job `id-token: write`, and run `npx @vscode/vsce publish --oidc`. That needs vsce 4 and Node 22. For a private repository, run the workflow within 48 hours of creating the policy.

## Decisions

- **Webview or native UI?** Use tree views, quick picks and status items first. A webview has its own process, theming, accessibility and state restoration to handle. `retainContextWhenHidden` is expensive; save state with `setState` instead.
- **In-process or language server?** Anything that parses whole projects should leave the extension host, which all extensions share. See `build-language-server`.
- **Native modules**: publish one VSIX per platform with `--target`, or prefer WebAssembly.

## Pitfalls

- **"command 'x' not found" only after install** normally means activation threw. The bundle is missing a file or a runtime dependency that `.vscodeignore` excluded. Open the Extension Host output channel, and list the contents with `npx vsce ls`.
- **Semver prerelease tags are not supported.** Use an even minor for stable and an odd minor for `--pre-release`; pre-release users are moved to a stable build if its number is higher.
- **SVG icons are rejected**, as are SVGs in the README from hosts that are not approved badge providers.
- **Deleting an extension burns its name permanently.** Deprecate it in the Marketplace page instead.
- **Diagnostics computed on every keystroke** freeze completions for everyone. Debounce, and honour the `CancellationToken`.

## Verify

- `npx vsce package`, then `code --profile clean-test --install-extension ./NAME.vsix`. Test that build, not the F5 host.
- Run integration tests with `@vscode/test-cli` on both the `engines` floor and stable.
- "Developer: Show Running Extensions" reports activation time; confirm the extension is absent there until you use it.
- Open a folder in a dev container or over SSH, and one in Restricted Mode, and exercise each command.

## References

- [Publishing extensions](https://code.visualstudio.com/api/working-with-extensions/publishing-extension)
- [Activation events](https://code.visualstudio.com/api/references/activation-events)
- [Workspace Trust guide](https://code.visualstudio.com/api/extension-guides/workspace-trust)
- [Supporting remote development](https://code.visualstudio.com/api/advanced-topics/remote-extensions)
