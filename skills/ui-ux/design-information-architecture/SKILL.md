---
name: design-information-architecture
description: Structure and label content so people predict where things live, using a content inventory, card sorting and tree testing before any navigation is drawn. Use when users say "I can't find it" about things that exist, when the menu mirrors the org chart, when a Resources or More section keeps growing, or before merging two products or sites. Not for menus and wayfinding controls; see design-navigation-systems.
license: MIT
metadata:
  subcategory: structure
  technologies: any
  stage: design
  level: mid
  environment: any
  tools: tree testing tool, spreadsheet, web analytics
  outputs: content inventory, tested category tree, label glossary, redirect map
  related: design-navigation-systems, design-search-and-filter-experiences, map-user-journeys-and-task-flows, implement-technical-seo-for-spas
  version: '1.0'
  provenance: original
---

# Design information architecture

End state: a category tree in which people given a goal choose the right first branch most of the time, proven on the bare tree before visual design.

## Discover

- Export every page or screen with owner, last update, views and inbound links. In mature products a sizeable share is unused; decide keep, merge or delete before regrouping.
- Pull internal search terms and "where is" support tickets. These are the user's words for your content.
- List objects the product is about (invoice, project, member) and how they contain each other. A tree that contradicts the data model breaks at permissions and breadcrumbs.

## Workflow

1. **Pick one primary organising principle per level**: by object, by task, by audience, or by lifecycle. Mixing them at one level ("Invoices", "Get started", "For admins") forces people to evaluate every item.
2. **Generate groupings with an open card sort**, 30-50 cards written as content titles, about 15 participants per audience. Read the similarity matrix for pairs grouped together by most people, and note cards that scatter, because these need two access paths or a better name.
3. **Draft two competing trees**, not one. Give every leaf one home and cross-link from the others.
4. **Name categories so that each excludes something.** If "Resources" could hold anything, it will. Test by asking what would *not* go there.
5. **Tree-test both** with 8-10 tasks and no visual design. Tasks must not contain label words. Track success, directness (no backtracking) and first click.
6. **Fix by first click.** If people begin in the wrong branch, change the top-level label or move the item. If they begin right and then wander, fix the second level.
7. **Publish a glossary**: term, meaning, words it replaces. Apply it to buttons, emails, docs and API names together.
8. **Migrate URLs** with one-hop 301 redirects, keep old terms as search synonyms, and announce moves inside the old location.

## Decisions

- **Broad and shallow by default.** People recover from scanning 10 clear labels more easily than from three wrong descents. Go deeper once the items at a level stop fitting on one screen or need different explanations.
- **Audience-based top level** only if people reliably know which audience they are and rarely need the other side.
- **Alphabetical** only for sets where users already know the exact name.
- **Repeat an item in two places** if fewer than about two thirds of testers choose the same branch; otherwise cross-link.

## Pitfalls

- **Card sorts show how people group, not whether they can find.** Shipping a sort result without a tree test skips the validation.
- **Cards that share a word get grouped by the word.** "Payment methods" and "Payment history" pair up regardless of meaning; reword them.
- **High success with low directness** means a lucky search by exhaustion. Treat it as a failure for frequent tasks.
- **Team names leaking into labels** ("Growth", "Platform") mean nothing outside the building.
- **A single way in.** WCAG 2.4.5 (AA) requires more than one way to locate a page within a set, except for steps of a process.

## Verify

- The chosen tree beats the current one on the same tasks with fresh participants, reported as counts with the sample size.
- Take twenty recent "where is" tickets; each resolves by following labels from the top.
- Crawl the old URL list: every address returns 200 or a single 301 to an equivalent page.
- Thirty days on, internal searches for the moved items have not risen.

## References

- [NN/g: Tree testing](https://www.nngroup.com/articles/tree-testing/)
- [NN/g: Card sorting, how many users to test](https://www.nngroup.com/articles/card-sorting-how-many-users-to-test/)
- [WCAG 2.2: Multiple Ways](https://www.w3.org/WAI/WCAG22/Understanding/multiple-ways.html)
