---
name: build-nix-development-environments
description: Provide project toolchains with a Nix flake dev shell, direnv and a binary cache that non-Nix users can adopt without pain. Use when "works on my machine" comes from system library versions, when nix develop cannot see a new file, when pip wheels fail with libstdc++.so.6 missing, or when a shell takes minutes to enter.
license: MIT
metadata:
  subcategory: environments
  technologies: nix, direnv, linux, macos
  stage: implement
  level: senior
  environment: linux or macos
  tools: nix, direnv, nix-direnv
  outputs: flake.nix with dev shells, lock file, ci check, cache configuration
  related: manage-toolchain-versions, configure-dev-containers, design-one-command-local-setup, make-builds-reproducible
  version: '1.0'
  provenance: original
---

# Build Nix development environments

End state: `cd` into the repository provides the exact toolchain from a lock file, CI uses the same one, and entering a warm shell takes under a second.

## Decisions

| Situation | Choose |
|---|---|
| Only language runtimes differ between people | A version manager; see `manage-toolchain-versions` |
| Native libraries, compilers or several languages must match | Nix dev shell |
| Windows without WSL is required | Dev containers; Nix does not run natively there |
| Services such as PostgreSQL are part of the problem | Dev shell for tools plus Compose, or a Nix process runner |

Flakes are still behind an experimental flag in upstream Nix, although widely used. Tell people to add `experimental-features = nix-command flakes` to `nix.conf`, or offer a plain `shell.nix`.

## Workflow

1. **Write the smallest shell**, covering each system your team has:

   ```nix
   {
     inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
     outputs = { self, nixpkgs }:
       let
         systems = [ "x86_64-linux" "aarch64-linux" "aarch64-darwin" ];
         each = f: nixpkgs.lib.genAttrs systems (s: f nixpkgs.legacyPackages.${s});
       in {
         devShells = each (pkgs: {
           default = pkgs.mkShell {
             packages = [ pkgs.nodejs_24 pkgs.python313 pkgs.postgresql.lib ];
           };
         });
       };
   }
   ```

2. **Commit `flake.lock`** and update it on a schedule with `nix flake update`, reviewed like any dependency bump. One nixpkgs revision fixes *all* versions, so a tool that must stay old needs a second pinned nixpkgs input.
3. **Load it with direnv.** Put `use flake` in `.envrc` and have people install `nix-direnv`, which caches the evaluation and protects the shell from garbage collection. Users keep their own shell, where `nix develop` drops them into bash.
4. **Leave language packages to their own managers.** npm, uv and cargo lockfiles stay the source of truth; Nix supplies runtimes and native libraries.
5. **Set up a binary cache** before asking the team to switch, and push from CI. A first shell that compiles for forty minutes ends the adoption.
6. **Use the shell in CI**: `nix develop -c make test`. This is the only thing that keeps it honest.

## Pitfalls

- **"No such file or directory" for a file you just created.** In a Git repository a flake sees only tracked files. `git add -N path` is enough.
- **The whole tree is copied to the world-readable store** when a flake is evaluated by path outside Git. Keep secrets out of it, and do not read `.env` from Nix code.
- **Downloaded binaries fail on NixOS** with "No such file or directory" though the file exists, because the ELF loader path is missing. Use the nixpkgs package, `autoPatchelfHook` or `nix-ld`. Playwright browsers and prebuilt npm binaries are typical cases.
- **pip wheels cannot find `libstdc++.so.6`.** Expose `pkgs.stdenv.cc.cc.lib` through `LD_LIBRARY_PATH` in this shell only. Setting it globally breaks host programs started from the shell.
- **Substituters in the flake are ignored** with a warning unless the user is in `trusted-users` or the administrator configured the cache.
- **Compiler variables leak in.** `mkShell` includes a C toolchain and sets `CC`; use `mkShellNoCC` if you want the system compiler, as Xcode builds do.

## Verify

- `nix flake check --all-systems` evaluates every system, not only yours.
- `nix develop --ignore-environment -c make build` proves that no host tool is used. Anything missing must be added to `packages`.
- On a second machine, compare `nix develop -c sh -c 'command -v node'`. The store path should be identical for the same system.
- Time `direnv reload` cold and warm.

## References

- [nix develop](https://nix.dev/manual/nix/latest/command-ref/new-cli/nix3-develop.html)
- [nix flake reference](https://nix.dev/manual/nix/latest/command-ref/new-cli/nix3-flake.html)
- [nix-direnv](https://github.com/nix-community/nix-direnv)
- [nixpkgs: mkShell](https://nixos.org/manual/nixpkgs/stable/#sec-pkgs-mkShell)
