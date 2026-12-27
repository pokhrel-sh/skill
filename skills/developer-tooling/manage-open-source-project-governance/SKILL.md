---
name: manage-open-source-project-governance
description: Set up roles, decision rules, contributor licensing, release authority and succession for an open source project. Use when one person holds every key, when contributors ask how to become maintainers, when choosing between DCO and CLA, when a relicensing or foundation move is discussed, or when CODEOWNERS reviews are not being requested.
license: MIT
metadata:
  subcategory: maintenance
  technologies: github
  stage: maintain
  level: staff
  environment: github
  tools: gh, github settings
  outputs: GOVERNANCE.md, MAINTAINERS file, access inventory, succession plan
  related: triage-open-source-issues, sunset-repositories-and-packages, audit-software-license-compliance, publish-packages-to-npm-and-pypi, secure-github-actions
  version: '1.0'
  provenance: original
---

# Manage open source project governance

End state: a newcomer can find out who decides, how to gain responsibility and how disputes end, and the project survives any one person leaving tomorrow.

## Discover

Build an access inventory before writing policy. For each asset, list who can administer it: repository organisation, package registries, domain and DNS, website hosting, CI secrets, signing keys, social accounts, chat server, bank or sponsorship account. Any line with one name is the first problem to solve.

## Workflow

1. **Get to two administrators on every asset** within a week. Repository admin does not imply registry ownership: npm, PyPI and the domain registrar each have their own lists.
2. **Write down how it works today**, in one page. A true description of "the founder decides after discussion" is better than an aspirational committee.
3. **Define a ladder** with evidence for each step: contributor, triager, reviewer, maintainer. State who nominates, how approval works, and when inactive people move to emeritus (for example, after 12 months). Removing access from inactive accounts is a security measure; say so to avoid offence.
4. **Set decision rules by cost of reversal**, using the table.
5. **Separate the right to merge from the right to release.** Publish from a protected environment that needs a second person's approval, not from laptops.
6. **Add the enforcement files**: `CODEOWNERS`, a security policy with private vulnerability reporting enabled, and a code of conduct naming at least two contacts, so that a complaint about one can go to the other.
7. **Record decisions** where contributors look, with the rejected options.

## Decisions

| Decision | Rule to start from |
|---|---|
| Bug fix, docs | One reviewer |
| New public API, new dependency | Lazy consensus: a written proposal open for at least 72 hours |
| Breaking release, governance change | Vote of maintainers, with the majority stated beforehand |
| Conduct | Small named group, private, recusal required |

**DCO or CLA?** A DCO (`Signed-off-by`) certifies the right to contribute, and copyright stays with contributors. A CLA can also give the project the right to relicense; it deters some contributors, and people read it as a sign of a future licence change. Take legal advice before adopting a CLA or changing the licence.

**Foundation?** Consider one when several companies depend on the project, or when someone must hold trademarks and money. It adds process that a three-person project will feel.

## Pitfalls

- **Relicensing needs consent from every copyright holder** whose code remains, unless a CLA covers it. Find out before announcing.
- **CODEOWNERS silently ignored.** Owners need explicit write access, teams must be visible, the last matching line wins, and the version on the pull request's *base* branch is used.
- **Company staff as the only maintainers.** A reorganisation then ends the project. Track affiliation in the maintainers file.
- **Granting access as a thank-you** to a fast, friendly newcomer is how at least one widely used compression library was backdoored. Require a long record, and keep release rights apart.
- **Private chat decisions.** Contributors see only the outcome and stop proposing. Post a summary publicly.

## Verify

- Rehearse absence: a second maintainer ships a patch release while the lead does nothing.
- Compare the maintainers file with the real access lists each quarter: `gh api repos/OWNER/REPO/collaborators --jq '.[] | [.login, .role_name] | @tsv'`, plus `npm owner ls PACKAGE`.
- Ask a recent contributor to explain how a feature gets accepted. Fix the page if the answer differs.

## References

- [Open Source Guides: leadership and governance](https://opensource.guide/leadership-and-governance/)
- [Developer Certificate of Origin](https://developercertificate.org/)
- [GitHub: about code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)
- [Apache voting process](https://www.apache.org/foundation/voting.html)
