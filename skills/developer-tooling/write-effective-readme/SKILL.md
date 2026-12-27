---
name: write-effective-readme
description: Write or repair a README that lets a stranger decide in a minute and succeed in five, and that renders correctly on GitHub, npm and PyPI. Use when people keep asking how to run the project, when images or links break on the package page, when the README is a wall of badges, or when an internal repo has no owner or run instructions.
license: MIT
metadata:
  subcategory: docs
  technologies: markdown, github, npm, pypi
  stage: maintain
  level: junior
  environment: any
  tools: twine, markdown previewer
  outputs: README.md, list of content moved elsewhere
  related: test-documentation-examples, build-documentation-site, design-one-command-local-setup, manage-open-source-project-governance
  version: '1.0'
  provenance: original
---

# Write an effective README

End state: the first screen says what the project is, who it is for and whether it is alive; the next one gets the reader to a visible result with commands that were run today.

## Discover

- Decide the main reader. For a library it is someone comparing options. For a service it is a teammate on call or on their first day. For an application it is an end user. Serve that one first and link out for the others.
- Collect the questions people really ask: issues tagged as questions, chat history, onboarding notes.
- Run every command in the current README on a clean checkout, and note which fail.

## Workflow

1. **Opening sentence**: "X is a KIND that does JOB for WHO". Compare it with the closest known alternative in the next sentence. Test it by covering the project's name: if it could describe ten other projects, rewrite it.
2. **Show the result** before the installation: a short code sample with its output, or one screenshot with alternative text.
3. **Quickstart**: prerequisites with version numbers, one install command, one use command, the expected output. If it takes more than about five steps, the setup needs fixing, not the prose.
4. **Add only the sections this reader needs**:

   | Library | Service |
   |---|---|
   | Supported versions and platforms | Owner team and channel |
   | Limitations and non-goals | Run, test and deploy commands |
   | Link to full docs and changelog | Dashboards, alerts and runbook links |
   | Contributing, security contact, licence | Upstream and downstream dependencies |

5. **Move the rest out.** Configuration tables, architecture and long FAQs belong in `docs/`. Move content first, then link, so nothing is lost.
6. **State the status honestly**: experimental, stable, maintenance only, or looking for maintainers. This saves more time than any badge.

## Pitfalls

- **Relative links and images break on PyPI**, which renders the text without the repository. Use absolute URLs to a tagged version for anything in a published README. GitHub-only syntax such as `> [!NOTE]` shows as a plain quote there.
- **npm and PyPI show the README from the last publish.** Fixing a typo on main changes nothing until a release.
- **GitHub shows only one README**, and `.github/README.md` beats the root file, which beats `docs/`. If your edit does not appear, look for a second copy.
- **Badges that nobody acts on** push the explanation below the fold. Keep build status, version and licence, at most.
- **A hand-written table of contents** goes stale; GitHub already generates an outline from headings.
- **"Simply" and "just"** mark the steps that are missing an explanation.
- **Example secrets that look real** trigger scanners and get copied. Use obviously fake values.

## Verify

- `python -m build && twine check --strict dist/*` reports rendering errors for PyPI. For npm, inspect the page of a prerelease published under the `next` tag.
- Have someone who does not know the project read only the first screen for a minute, then say what it does and when they would not use it.
- The same person follows the quickstart without help. Fix the document at each hesitation rather than answering.
- View it in GitHub's dark theme and on a phone; diagrams with transparent backgrounds often become unreadable.

## References

- [GitHub: about READMEs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes)
- [PyPI-friendly README](https://packaging.python.org/en/latest/guides/making-a-pypi-friendly-readme/)
- [npm: about package README files](https://docs.npmjs.com/about-package-readme-files)
