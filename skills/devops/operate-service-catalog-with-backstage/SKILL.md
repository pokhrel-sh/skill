---
name: operate-service-catalog-with-backstage
description: Run Backstage in production with a catalog that stays accurate, using entity providers, ownership rules, permissions and routine upgrades. Use when entities are missing, duplicated or orphaned, catalog data is stale, GitHub rate limits are exhausted, anyone can see or delete everything, or Backstage upgrades have been postponed for months.
license: MIT
metadata:
  subcategory: platform
  technologies: backstage, postgresql, typescript
  stage: operate
  level: senior
  environment: kubernetes
  tools: yarn, backstage-cli
  outputs: catalog ingestion configuration, permission policy, upgrade routine
  related: design-internal-developer-platform, build-golden-path-templates, define-ownership-boundaries, reduce-bus-factor, write-operational-runbooks
  version: '1.0'
  provenance: original
---

# Operate a service catalog with Backstage

End state: every production service appears once with a current owner, changes in source systems show up within a known delay, and upgrades are a monthly routine.

## Discover

- Compare three lists: deployed services, repositories, catalog components. The differences measure the real problem better than any opinion.
- See entities that failed processing. They do not appear in the normal UI; install the *unprocessed entities* plugin or query its API.
- Check the database. The scaffolded development configuration uses an embedded database; confirm that the running instance really loads `app-config.production.yaml` and a PostgreSQL server that is backed up.

## Workflow

1. **Ingest through entity providers**, not through hand-registered URLs. A GitHub or GitLab provider with a schedule finds new `catalog-info.yaml` files, and removes entities when the file goes away.
2. **Load users and groups from the identity provider first.** Ownership that refers to a group that is not in the catalog is accepted, but shows as a broken relation and belongs to nobody.
3. **Keep the descriptor small**: name, owner, system, lifecycle, type, and annotations that connect to CI, monitoring and on-call. Derive all else. A field that nobody consumes will be wrong within a year.
4. **Validate in the source repository.** A CI check on `catalog-info.yaml` catches errors where the author is, rather than in the Backstage log.
5. **Set the refresh rate by budget.** `catalog.processingInterval` applies to every entity. Raise it and use webhooks (events) for freshness if the source API throttles you.
6. **Turn on permissions** before adding anything that can change systems. Set `permission.enabled: true` and replace the shipped allow-all policy module with your own.
7. **Upgrade monthly**, following the release cadence: `yarn backstage-cli versions:bump`, then read the changelog and the upgrade helper for differences in the app template.

## Decisions

| Question | Rule |
|---|---|
| Component, Resource or API? | A component is something a team deploys, a resource is infrastructure it needs, an API is a contract others depend on |
| Should each library be listed? | Only if someone outside the owning team depends on it |
| Build docs in Backstage or CI? | In CI with external storage, once more than a few teams use TechDocs; local generation blocks the backend |
| Write a plugin or link out? | Link first. Build when users open the link daily and need it combined with catalog data |

## Pitfalls

- **Orphans are deleted automatically by default.** Moving a `catalog-info.yaml` without updating its registration removes the entity and links to it. `orphanStrategy: keep` changes that during a reorganisation.
- **Two sources with the same entity name conflict.** The first location keeps ownership and the second is refused with a log message only, so an edit in the "wrong" file appears to do nothing.
- **Defining `catalog.rules` replaces the defaults.** Adding `kind: Template` alone means Components stop being accepted.
- **Renaming an entity makes a new one.** References in other descriptors, bookmarks and scaffolder history point to the old name.
- **Service-account tokens with broad scope.** The backend acts for all users in templates and proxies, so a template can create resources its user could not. Pass on user credentials where supported, and restrict each integration.
- **Forked core plugins** are the main reason why upgrades stop. Use extension points, or contribute upstream.

## Verify

- Weekly report: share of production workloads that map to a component with an existing group as owner. Send exceptions to the previous owner's manager.
- Add a descriptor to a test repository. It appears within the promised delay, and disappears after deletion.
- As an ordinary user, try to unregister another team's component. It is denied.
- Restore the database into a scratch instance, then delete everything that providers supply. The catalog rebuilds itself, which proves that nothing essential was typed by hand.

## References

- [Life of an entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)
- [Catalog configuration](https://backstage.io/docs/features/software-catalog/configuration/)
- [Permission framework](https://backstage.io/docs/permissions/overview/)
- [Release and versioning policy](https://backstage.io/docs/overview/versioning-policy/)
