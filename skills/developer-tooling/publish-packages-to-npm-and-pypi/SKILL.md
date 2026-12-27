---
name: publish-packages-to-npm-and-pypi
description: Publish libraries to npm and PyPI from CI using trusted publishing (OIDC), provenance and a pre-release inspection of the exact artefact. Use when setting up a release workflow, replacing NPM_TOKEN or PYPI_TOKEN secrets, or when a publish fails with E404, ENEEDAUTH, invalid-publisher, or "older than 14 days". Not for writing pyproject.toml or an exports map.
license: MIT
metadata:
  subcategory: sdk
  technologies: npm, pypi, github actions, gitlab ci
  stage: release
  level: mid
  environment: ci
  tools: npm, twine, github actions
  outputs: tokenless release workflow, registry configuration, release checklist
  related: package-python-projects-with-pyproject, publish-dual-esm-cjs-packages, secure-github-actions, reach-slsa-build-levels, sunset-repositories-and-packages
  version: '1.0'
  provenance: original
---

# Publish packages to npm and PyPI

End state: a protected tag triggers a job that publishes the already-tested artefact with a short-lived identity, and no long-lived registry token exists to steal.

## Workflow

1. **Inspect what will ship.** `npm pack --dry-run` lists the files; `python -m build && twine check --strict dist/*` validates metadata. Install the tarball or wheel into an empty project and import it. Source maps, `.env` files and missing type definitions are found here or by users.
2. **Register the publisher.**
   - *npm*: package settings, Trusted Publisher. The package must already exist, so create a brand-new one with an interactive publish or with `npm stage publish`. Complete a publish within 2 days or the configuration expires. npm does not validate the values when you save them.
   - *PyPI*: project settings, or a **pending publisher** for a name that does not exist yet. Pending does not reserve the name.
3. **Split build from publish.** Tests and build run without `id-token: write`. A second job in a protected environment downloads the artefact and publishes it, so a compromised build dependency cannot mint a credential.

   ```yaml
   jobs:
     publish-npm:
       needs: build
       runs-on: ubuntu-latest
       environment: release
       permissions:
         contents: read
         id-token: write
       steps:
         - uses: actions/download-artifact@v4
           with: { name: npm-tarball }
         - uses: actions/setup-node@v4
           with: { node-version: 24, registry-url: "https://registry.npmjs.org" }
         - run: npm publish ./package.tgz
     publish-pypi:
       needs: build
       runs-on: ubuntu-latest
       environment: pypi
       permissions:
         id-token: write
       steps:
         - uses: actions/download-artifact@v4
           with: { name: python-dist, path: dist }
         - uses: pypa/gh-action-pypi-publish@release/v1
   ```

   Pin the actions to commit SHAs in the real file.
4. **Require a human for high-impact packages.** Allow the npm publisher only `npm stage publish`; a maintainer then runs `npm stage approve STAGE_ID` with 2FA.
5. **Close the token path** after the first successful run: on npm choose "Require two-factor authentication and disallow tokens", which does not affect trusted publishers, then revoke old tokens on both registries.

## Decisions

- **npm version**: trusted publishing needs npm 11.5.1 or later and Node 22.14 or later. Only cloud-hosted GitHub, GitLab.com and CircleCI runners qualify; self-hosted runners do not.
- **Still on a granular token that bypasses 2FA**: npm's documentation schedules removal of direct publishing with those for January 2027, so migrate now.
- **Pre-releases**: npm needs an explicit `--tag next` for a prerelease version. PyPI has no tags; installers skip `1.0rc1` unless asked.

## Pitfalls

- **npm answers E404 when identity does not match**, which reads like a missing package. Compare the workflow filename with extension, the environment, and `repository.url` in `package.json` with the real repository.
- **The workflow name checked is the one that was triggered.** On PyPI a reusable workflow cannot be the trusted one, and `pull_request_target` and `issue_comment` triggers are refused.
- **`invalid-publisher` on a project that used to work** usually follows a repository rename or a changed environment name.
- **Provenance silently missing** on npm: it needs a public repository as well as a public package, and CircleCI does not produce it.
- **Adding wheels later fails.** PyPI rejects new files for releases older than 14 days, so wheels for a new Python version need a new release.
- **Versions are burned on upload.** Neither registry lets you reuse a filename or version after deletion.

## Verify

- `npm view PACKAGE@VERSION dist --json` shows an attestations entry, and `npm audit signatures` passes in a project that installs it.
- The PyPI file page shows the source repository and commit under its provenance details.
- A run from a branch outside the environment rule is refused.
- Install the published version from a clean cache on the lowest supported runtime.

## Rollback

Publish a fixed higher version first. Then `npm deprecate PACKAGE@BAD "use X"` and move `latest` with `npm dist-tag add`; on PyPI, yank the release, which keeps exact pins working.

## References

- [npm trusted publishers](https://docs.npmjs.com/trusted-publishers)
- [npm access tokens and staged publishing](https://docs.npmjs.com/about-access-tokens)
- [PyPI: publishing with a trusted publisher](https://docs.pypi.org/trusted-publishers/using-a-publisher/)
- [PyPI: trusted publisher troubleshooting](https://docs.pypi.org/trusted-publishers/troubleshooting/)
