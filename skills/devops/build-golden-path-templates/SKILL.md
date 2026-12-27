---
name: build-golden-path-templates
description: Create service templates that give a new project production-ready CI, deployment, observability and ownership, and keep existing projects current. Use when new services take weeks to set up, repositories created from a template have drifted, every team copies an old repo, or a fix must reach all generated services. Not for generator mechanics; see build-project-scaffolding-tools.
license: MIT
metadata:
  subcategory: platform
  technologies: backstage, copier, github-actions
  stage: implement
  level: senior
  environment: any
  tools: copier, gh
  outputs: tested template, update channel, adoption report
  related: design-internal-developer-platform, build-project-scaffolding-tools, operate-service-catalog-with-backstage, build-reusable-github-actions, automate-dependency-updates
  version: '1.0'
  provenance: original
---

# Build golden path templates

End state: a new service serves a real request in production on its first day, and an improvement to the path reaches existing services without anyone copying files.

## Workflow

1. **Extract, do not invent.** Take the best service already in production, remove its business logic and have its team review the result.
2. **Put behaviour in versioned dependencies, not in generated files.** This decides whether the template can be maintained:

   | Concern | Where it lives | How it updates |
   |---|---|---|
   | Build and deploy logic | Reusable workflow or CI component | Version bump by a bot |
   | Logging, tracing, health endpoints | Library or framework starter | Version bump by a bot |
   | Kubernetes manifests | Shared chart, with a small values file in the repository | Chart version |
   | Repository layout, first handler, README | Generated once | Owned by the team afterwards |

   Aim for a generated repository in which nearly every line is something the team will change.
3. **Ask few questions.** Name, owner, exposure, datastore. Each option doubles what you must test, so replace a question by a default if 80% of the answers are the same.
4. **Include what teams forget**: ownership metadata, alert rules with a working route, a runbook stub, dependency update configuration, resource requests and least-privilege identity.
5. **Provision along with the code.** Creating the repository, registering it in the catalogue, setting branch rules and making the first deployment belong to one flow.
6. **Keep an update channel for the generated part.** With Copier, the repository stores `.copier-answers.yml`, and `copier update` performs a three-way merge with a newer template tag. Run it on a schedule as a pull request.
7. **Write down the support promise**: which template versions are supported, and until when.

## Decisions

- *Template or library*: if a security fix in it must reach everybody, it is a library.
- *One template with options or several*: split when conditional blocks cover more than about a third of the files, or when the two variants have different owners.
- *Monorepo*: generate a folder and register it with the build graph, rather than a new repository.

## Pitfalls

- **The template itself is never built.** Placeholders break syntax highlighting, linters and dependency bots, so it rots. Test the *generated* output for each supported answer set, every night.
- **Pinned versions grow old in the template** although the generated services receive updates. Every new service then begins with a stack of outdated dependency pull requests.
- **Example code reaches production.** A sample endpoint without authentication remains for years. Make the sample something that must be replaced, or secure it to production standard.
- **Three-way merges conflict** when teams reformat generated files. Keep the updateable files few and state in a header that they are managed.
- **Partial failure in creation** leaves a repository without catalogue entry or permissions. Make each step idempotent so the flow can be run again.
- **Success by count.** Fifty repositories created and forty unused is a failure; count services in production after 90 days.

## Verify

- Nightly job: generate, build, test, deploy to a sandbox, call the endpoint, check that a trace and a log line arrive, destroy.
- Someone new to the company creates a service with only the documentation while you watch in silence. Record the time and each question.
- Release a harmless change to a shared component. Measure how many days until 90% of services run it.
- Compare a six-month-old service with a newly generated one. Each difference is either intended or an update you could not deliver.

## References

- [Copier: updating a project](https://copier.readthedocs.io/en/stable/updating/)
- [Backstage software templates](https://backstage.io/docs/features/software-templates/)
- [Golden paths at Spotify](https://engineering.atspotify.com/2020/08/how-we-use-golden-paths-to-solve-fragmentation-in-our-software-ecosystem)
