---
name: build-documentation-site
description: Build a documentation site with a maintained generator, strict link checks, preview deployments, redirects and a sane versioning policy. Use when choosing between Docusaurus, Starlight, Sphinx and MkDocs, when Material for MkDocs reaching end of life affects you, when search engines show old versions, or when renamed pages return 404. Not for producing API reference from code; see generate-api-reference-docs.
license: MIT
metadata:
  subcategory: docs
  technologies: docusaurus, starlight, sphinx, mkdocs, zensical, markdown
  stage: implement
  level: mid
  environment: any
  tools: static site generator, link checker
  outputs: documentation site, ci checks, redirect map, versioning policy
  related: generate-api-reference-docs, test-documentation-examples, write-effective-readme, design-information-architecture, automate-accessibility-checks
  version: '1.0'
  provenance: original
---

# Build a documentation site

End state: docs change in the same pull request as the code, reviewers see a rendered preview, a broken link fails the build, and no published URL ever dies.

## Decisions

| Situation | Generator |
|---|---|
| React team, versioned product docs, interactive pages | Docusaurus |
| Mostly prose, little client JavaScript, Astro is acceptable | Starlight. It is still 0.x, so pin it |
| Python API docs with cross-references between projects | Sphinx, with MyST for Markdown |
| Already on Material for MkDocs | Its maintainers announce end of life on 5 May 2027. Trial their successor Zensical (0.x), which reads `mkdocs.yml`, and check your plugins first. MkDocs 2 is not compatible with the theme |

Choose by who will write. A generator engineers like but writers cannot run locally yields stale docs.

## Workflow

1. **Sort existing pages by reader intent**: tutorial, how-to, reference, explanation. Delete or archive what is wrong before migrating. A page that mixes intents is the usual reason people say "I can't find it".
2. **Design URLs to last.** Use lowercase paths without file extensions, dates or team names. Keep the slug in front matter, so that moving the file does not change it.
3. **Make the build strict** from the first commit: `mkdocs build --strict`, `sphinx-build -W --keep-going -n`, or in Docusaurus `onBrokenLinks: "throw"` plus `onBrokenAnchors: "throw"`. In Docusaurus 3 the second only warns by default.
4. **Preview every pull request**, with `noindex` on preview hosts so they do not compete in search results.
5. **Version only if users are pinned to old releases.** For a hosted service, publish one version and mark differences inline. Otherwise keep the versions you support and point each page's canonical URL at the latest.
6. **Keep a redirect file** in the repository. A check compares the previous sitemap with the new one and fails if a URL vanished without an entry.
7. **Record searches with no results and 404 hits.** These two lists are the most useful backlog you will get.

## Pitfalls

- **Assets 404 on project pages.** GitHub Pages serves from `/REPO/`, so the base path must be configured. Branch-based publishing also runs Jekyll, which drops directories starting with an underscore; add an empty `.nojekyll`.
- **External links in the blocking check** make unrelated pull requests fail when a site is down. Check internal links on each change and external ones weekly.
- **Copying the docs folder for each patch release** multiplies build time and search duplicates. Version by minor or major at most.
- **Hosted search indexing old versions equally** puts v1 answers first. Filter by version in the search configuration.
- **Client-side redirects return 200**, so crawlers and scripts do not follow them reliably. Use the host's redirect rules where available.

## Verify

- Rename a page without a redirect in a test branch. The build must fail.
- Fetch every URL in last month's sitemap against the new deployment; expect only 200 and 301.
- Look at a long table, a code block and the navigation at 375 px width, in dark mode, and with keyboard only.
- Ask someone outside the team to complete two real tasks from the home page, and note where they turn to search.

## References

- [Docusaurus configuration](https://docusaurus.io/docs/api/docusaurus-config)
- [sphinx-build options](https://www.sphinx-doc.org/en/master/man/sphinx-build.html)
- [Zensical and MkDocs compatibility](https://zensical.org/docs/compatibility/mkdocs/)
- [Diátaxis](https://diataxis.fr/)
