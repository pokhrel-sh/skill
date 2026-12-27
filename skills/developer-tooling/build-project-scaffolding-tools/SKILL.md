---
name: build-project-scaffolding-tools
description: Build a project generator with Copier, Cookiecutter or an npm create package whose output builds on day one and can receive template updates later. Use when new services start from a copied repository, when generated projects drift from the template, when .gitignore goes missing from an npm template, or when picking a templating tool. Not for platform self-service portals; see build-golden-path-templates.
license: MIT
metadata:
  subcategory: codegen
  technologies: copier, cookiecutter, npm, python, node.js
  stage: implement
  level: mid
  environment: any
  tools: copier, git, npm
  outputs: versioned template, generation test matrix, update procedure
  related: build-golden-path-templates, bootstrap-greenfield-project, build-code-generators, design-one-command-local-setup
  version: '1.0'
  provenance: original
---

# Build project scaffolding tools

End state: one command creates a project that passes its own CI unchanged, and a year later that project can pull template improvements as a reviewable diff.

## Decisions

| Need | Tool |
|---|---|
| Projects must receive later template changes | Copier, which has `copier update` built in |
| Existing Cookiecutter templates that now need updates | Cruft on top of Cookiecutter, or port to Copier |
| Public starter for a JavaScript framework | A `create-NAME` npm package, run with `npm create NAME` |
| Adding a component or module inside one repository | A small in-repo generator, not a project template |

Before building anything, ask how much can live in a shared library, base image or reusable CI workflow. Code in a template is copied and then ages; code in a dependency can be fixed once.

## Workflow

1. **Extract from a working project.** Take the newest healthy service, delete the business logic, and keep it runnable at each step. Templates written from imagination do not build.
2. **Ask few questions.** Each boolean doubles the combinations you must test. Aim for under six, derive the rest (`package_name` from `project_name`), and validate input with a pattern so a hyphen does not reach a Python module name.
3. **Separate managed from owned files.** Managed files (CI, lint config, Dockerfile) are updated by the template. Owned files are written once; in Copier list them under `_skip_if_exists`.
4. **Record the origin.** Copier needs the answers file in the output, named with its own variable:

   ```text
   # template file: {{_copier_conf.answers_file}}.jinja
   # Changes here will be overwritten by Copier; do not edit manually
   {{ _copier_answers|to_nice_yaml -}}
   ```

5. **Tag template releases.** `copier update` picks the newest tag by PEP 440 ordering, not the newest commit. Without tags or a Git-tracked destination, updating does not work.
6. **Test by generating.** In CI, render the default answers, every single-option variation and one "everything on" case, then run the generated project's own install, lint, test and build.
7. **Schedule updates.** Have a job run `copier update --defaults` in each project and open a pull request, with conflicts left inline for its owner.

## Pitfalls

- **`.gitignore` vanishes from npm-distributed templates.** npm treats it as packaging metadata and leaves it out of the tarball. Store it as `_gitignore` and rename during generation. Do the same for a nested `package.json` whose `files` or `name` would confuse tooling.
- **`npm create NAME my-app --template x` loses the flag**, because npm consumes it. Users need `npm create NAME my-app -- --template x`; print that in your help.
- **Post-generation hooks are arbitrary code.** Copier refuses templates with tasks or migrations unless run with `--trust`. Keep the template usable without them, and print next steps instead of performing them.
- **Curly braces in the payload.** GitHub Actions expressions, Helm charts and Go templates collide with Jinja. Suffix only real templates with `.jinja` and copy everything else verbatim, or change the delimiters with `_envops`.
- **Editing `.copier-answers.yml` by hand** makes the next update compute its diff from a state that never existed. Change answers through `copier update`.
- **Frozen dependency versions.** A template without its own update bot generates vulnerable projects within months. Run the bot against the template repository.

## Verify

- Generate into an empty directory on a machine without your global tools and run the documented first command.
- `grep -rnE '\{\{|\}\}|CHANGEME' .` in the output returns only intended matches.
- Generate from the previous tag, make a commit that edits one managed and one owned file, then update to the current tag. The managed change arrives and both edits survive.
- Time from command to first green CI run on a real repository, and ask the next person who uses it what they changed immediately. Those edits are template bugs.

## References

- [Copier: updating a project](https://copier.readthedocs.io/en/stable/updating/)
- [Copier: configuring a template](https://copier.readthedocs.io/en/stable/configuring/)
- [npm init and create](https://docs.npmjs.com/cli/commands/npm-init)
