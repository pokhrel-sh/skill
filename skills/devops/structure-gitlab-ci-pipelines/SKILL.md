---
name: structure-gitlab-ci-pipelines
description: Organise .gitlab-ci.yml with workflow rules, needs graphs, components, child pipelines and resource groups. Use when GitLab creates duplicate branch and merge request pipelines, a job fails with "does not exist in the pipeline", variables are empty on feature branches, rules:changes runs everything, or deployments finish out of order.
license: MIT
metadata:
  subcategory: ci
  technologies: gitlab-ci
  stage: design
  level: mid
  environment: gitlab
  tools: glab
  outputs: gitlab-ci configuration, shared components, deployment locking
  related: design-github-actions-workflows, speed-up-ci-pipelines, maintain-jenkins-pipelines-as-code, structure-javascript-monorepos
  version: '1.0'
  provenance: original
---

# Structure GitLab CI pipelines

End state: one pipeline per change, a job graph limited by real dependencies, and deployments that cannot overtake each other.

## Workflow

1. **Decide pipeline types once, in `workflow:rules`.** This prefers merge request pipelines and suppresses the branch duplicate:

   ```yaml
   workflow:
     auto_cancel:
       on_new_commit: interruptible
     rules:
       - if: $CI_PIPELINE_SOURCE == "merge_request_event"
       - if: $CI_COMMIT_BRANCH && $CI_OPEN_MERGE_REQUESTS
         when: never
       - if: $CI_COMMIT_BRANCH
       - if: $CI_COMMIT_TAG
   ```

2. **Mark everything except deployment `interruptible: true`.** The default is `false`, and with the default `conservative` mode one started non-interruptible job stops the entire pipeline from being cancelled.
3. **Use `needs` for speed and `stages` for reading.** `needs: []` starts a job immediately. The array is limited to 50 entries, so fan-in jobs should depend on a small collector.
4. **Share through components, not copies.** Publish with `spec:inputs` and include `$CI_SERVER_FQDN/group/project/name@1.4.0`. Reserve `~latest` for experiments, since it follows breaking majors.
5. **Split a monorepo into child pipelines** using `trigger:include` with `rules:changes`, and set `strategy: depend` or the parent goes green while the child fails.
6. **Protect deployments** with `resource_group: production`, and set the group's process mode through the API. The default, `unordered`, lets an older pipeline deploy after a newer one.

## Decisions

- *Cache or artifact*: artifacts for what later jobs must have; cache for what a job can do without. A cache miss must never break a job.
- *`extends`, `!reference` or anchors*: `extends` merges maps but **replaces arrays**, so a child's `script` discards the parent's. Use `!reference [.base, script]` to compose lists. YAML anchors do not cross `include` files.
- *`cache:policy: pull`* on every job except the one that installs dependencies; otherwise each job uploads the same archive again.

## Pitfalls

- **`'build' job needs 'compile' job, but 'compile' does not exist in the pipeline`.** The needed job was removed by its rules. Add `optional: true` to that need, or give both jobs the same rules.
- **`rules:changes` is true when there is nothing to compare with**: a new branch, a tag or a schedule runs everything. Add `compare_to: refs/heads/main` and pair it with an `if`.
- **Protected variables are silently empty on unprotected branches**, so a deploy test on a feature branch reports an authentication error, not a missing variable.
- **One merge request rule on one job splits the pipeline.** Jobs with no rules default to excluding merge requests, so each push produces a branch pipeline holding those and a merge request pipeline holding the rest. Decide in `workflow:rules`, not in individual jobs.
- **Protected and unprotected refs keep separate caches** by default, so the default branch never warms the cache for feature branches unless you change that project setting.
- **`when: manual` inside `rules` blocks the pipeline** because `allow_failure` defaults to `false` there, unlike a job-level `when: manual`.

## Verify

- `glab ci lint` passes, and the pipeline editor's "Full configuration" tab shows the job you expect after merging includes.
- Validate with pipeline simulation for the default branch, then open a real merge request. Exactly one pipeline appears for each push.
- Start two production deployments together. The second waits, and the newest commit is what ends up live.
- Make a child pipeline fail and confirm the parent turns red.

## References

- [CI/CD YAML reference](https://docs.gitlab.com/ci/yaml/)
- [Specify when jobs run with rules](https://docs.gitlab.com/ci/jobs/job_rules/)
- [CI/CD components](https://docs.gitlab.com/ci/components/)
- [Resource groups](https://docs.gitlab.com/ci/resource_groups/)
