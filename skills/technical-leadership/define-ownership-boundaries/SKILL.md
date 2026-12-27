---
name: define-ownership-boundaries
description: Build an ownership map that covers services, tables, queues, jobs, alerts and domains, enforce it with CODEOWNERS and a catalog, and resolve orphans and shared items. Use when nobody knows who owns a service, pages reach the wrong team, two teams change the same table, or CODEOWNERS requests no reviewer. Not for reshaping teams; see align-teams-with-architecture.
license: MIT
metadata:
  subcategory: organization
  technologies: github, backstage
  stage: maintain
  level: senior
  environment: any
  tools: gh, git
  outputs: ownership map, codeowners file, orphan resolution list
  related: align-teams-with-architecture, reduce-bus-factor, identify-service-boundaries-with-bounded-contexts, eliminate-alert-fatigue, define-data-contracts-between-teams
  version: '1.0'
  provenance: original
---

# Define ownership boundaries

End state: given any alert, table, queue, scheduled job or hostname, anyone finds exactly one accountable team in under a minute, and that team agrees.

## Discover

- Generate the inventory from systems rather than from memory: cloud resources, cluster workloads, database schemas, topics, cron entries, DNS zones, certificates, alert rules, dashboards, package registries. Orphans live in what nobody thought to list.
- For each item compare three signals: who last changed it, who is paged for it, who pays. Disagreement between them marks a contested boundary.
- Validate the current file, if GitHub is used:

  ```bash
  gh api "repos/$OWNER/$REPO/codeowners/errors" --jq '.errors[] | [.line, .kind, .message] | @tsv'
  ```

## Workflow

1. **Define what "owns" obliges:** answers pages, approves changes, patches vulnerabilities, funds it, decides its retirement. A team unwilling to do all five does not own it.
2. **Assign to teams, never individuals.** Record a contact channel and escalation policy, not a name that will leave.
3. **Hold one 60-minute session on contested and orphaned items only.** Each ends as owned, retire by a date, or temporarily held by a named manager for at most 30 days.
4. **Put metadata beside the thing:** a catalog file in the repository, an `owner` tag on cloud resources, a `team` label on alerts. A central spreadsheet decays from its first week.

   ```yaml
   apiVersion: backstage.io/v1alpha1
   kind: Component
   metadata:
     name: invoice-api
   spec:
     type: service
     lifecycle: production
     owner: group:default/billing
   ```

5. **Write CODEOWNERS general to specific,** because the *last* matching line wins and replaces earlier ones.

   ```text
   *                       @acme/platform
   /services/billing/      @acme/billing
   /services/billing/tax/  @acme/billing @acme/tax
   /.github/CODEOWNERS     @acme/platform
   ```

6. **Turn on required code-owner review** in the branch rules. Without it, the file merely requests reviewers.
7. **Fail CI for a new service, topic or alert that has no owner.** Then reconcile the inventory monthly.

## Decisions

| Case | Rule |
|---|---|
| Two teams write one table | One owns the schema and exposes an interface; the other becomes a client |
| Shared library | One owning team, others contribute; "everyone" means nobody |
| Unused but running | Switch it off reversibly for a full business cycle, then delete |
| Vendor system | The internal owner is whoever holds the contract and the pager |

## Pitfalls

- **Two owners on a line do not both have to approve.** Any one of them satisfies GitHub's requirement. If tax must sign off, that path needs its own sole-owner line or a separate rule.
- **Owners listed without write access are ineffective.** The team itself must be visible and hold explicit write permission, even if its members have it otherwise.
- **`!` negation and `[ ]` ranges, familiar from gitignore, do not work.** Invalid lines are skipped, and the pull request simply lacks a reviewer.
- **Changing CODEOWNERS on a feature branch.** Review requests use the version on the base branch.
- **Reorganisations.** Team slugs vanish and ownership evaporates. Make remapping part of the reorganisation checklist.

## Verify

- Draw 20 random items from the inventory and ask the listed team, "Is this yours?" Expect 20 yeses.
- Send a test page for five services and check who receives it.
- Open a pull request touching each top-level path; the intended team is requested.
- The count of unowned items is charted and reaches zero, with no temporary holds past their date.

## References

- [GitHub: about code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)
- [GitHub REST: list CODEOWNERS errors](https://docs.github.com/en/rest/repos/repos#list-codeowners-errors)
- [Backstage descriptor format](https://backstage.io/docs/features/software-catalog/descriptor-format/)
