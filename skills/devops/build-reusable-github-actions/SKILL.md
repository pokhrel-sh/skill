---
name: build-reusable-github-actions
description: Package shared CI logic as composite actions, JavaScript actions or reusable workflows with stable inputs, versioning and tests. Use when the same steps are copied across repositories, when inputs that should be false behave as true, when secrets or env values are empty inside a called workflow, or when choosing between an action and workflow_call.
license: MIT
metadata:
  subcategory: ci
  technologies: github-actions, javascript
  stage: implement
  level: mid
  environment: github
  tools: gh, actionlint
  outputs: action.yml or reusable workflow, release tags, self-test workflow
  related: design-github-actions-workflows, secure-github-actions, build-golden-path-templates, structure-gitlab-ci-pipelines
  version: '1.0'
  provenance: original
---

# Build reusable GitHub Actions

End state: consumers reference one versioned unit, its interface is documented in `action.yml` or `workflow_call`, and a change is tested before any consumer receives it.

## Decisions

| Choose | When | Constraint that bites |
|---|---|---|
| Composite action | A few steps inside someone else's job | No `secrets` context and no post step of its own; every `run` needs `shell:` |
| JavaScript action (`using: node24`) | Cleanup in `post`, API calls, Windows and macOS support | The bundled `dist/` must be committed and match the source |
| Docker action | A tool that exists only as an image | Linux runners only, and the image is fetched for every job |
| Reusable workflow | You own whole jobs, runners, environments and permissions | Called at job level; at most 10 levels deep and 50 unique workflows per run on GitHub.com (4 and 20 on Enterprise Server) |

If the goal is to *enforce* a procedure such as signing, only a reusable workflow does it. A composite action runs inside a job whose other steps the caller controls.

## Workflow

1. **Design inputs first.** Mark `required`, give defaults, and validate in the first step. `required: true` on an action input is not enforced; an omitted value arrives as an empty string.
2. **Treat all composite inputs as strings.** The string `'false'` is truthy in an expression, so write `if: inputs.push == 'true'`. Reusable workflow inputs, in contrast, have real `boolean` and `number` types.
3. **Pass inputs through `env:`** in composite steps. `INPUT_NAME` variables are created for JavaScript and Docker actions only, and direct interpolation into `run` is an injection hole you export to every consumer.
4. **Reference siblings with `$/`.** On GitHub.com, `uses: $/.github/actions/setup` resolves to the file's own repository at the running commit. `./` resolves against whatever the caller checked out. For bundled scripts use `"$GITHUB_ACTION_PATH/run.sh"`.
5. **Expose results as outputs.** Neither `env` nor `GITHUB_ENV` crosses a `workflow_call` boundary, in either direction.
6. **Release** an immutable `v2.3.1` and document pinning. If you also move a `v2` tag, automate it from the release so the two never disagree.

## Pitfalls

- **Environment secrets are empty in a called workflow.** The caller cannot pass them. Put `environment:` on the job *inside* the reusable workflow, and note that an environment secret then wins over one passed with the same name.
- **`secrets: inherit` works only within the same organisation or enterprise** and hands over everything. Declare named secrets for shared workflows.
- **The called workflow cannot raise permissions.** If the caller grants `contents: read`, a nested job that asks for `packages: write` fails at startup, before any log exists.
- **The `github` context belongs to the caller**, so `actions/checkout` without arguments fetches the caller's repository, not the one holding your scripts.
- **Private repositories refuse calls by default.** Set the Access policy under Actions settings of the repository that holds the shared code.

## Verify

- A workflow in the action's repository runs `uses: ./` with typical, empty and malformed inputs on every OS you claim to support.
- For JavaScript, CI rebuilds `dist/` and fails on `git diff --exit-code dist/`.
- One real consumer runs against the release candidate's SHA before the tag moves.
- Call it with the lowest permissions the README states. It succeeds without extra scopes.

## References

- [Metadata syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/metadata-syntax)
- [Reusing workflow configurations](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations)
- [Reuse workflows](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)
