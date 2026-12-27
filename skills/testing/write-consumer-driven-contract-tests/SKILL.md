---
name: write-consumer-driven-contract-tests
description: Set up Pact consumer-driven contracts with loose matchers, provider states, a broker and a can-i-deploy gate so services can deploy independently. Use when one service's field rename breaks another in production, a shared staging environment is the only integration check, provider builds fail because of a consumer's new pact, or can-i-deploy says no for unclear reasons. Not for schemas on data pipelines; see define-data-contracts-between-teams.
license: MIT
metadata:
  subcategory: integration
  technologies: pact, rest, messaging
  stage: test
  level: senior
  environment: ci
  tools: pact, pact broker cli
  outputs: consumer pacts, provider verification job, deployment gate
  related: define-data-contracts-between-teams, stub-external-http-services, define-release-validation-gates, version-http-apis, test-message-driven-systems
  version: '1.0'
  provenance: original
---

# Write consumer-driven contract tests

End state: each consumer publishes only what it reads, each provider verifies against the versions actually deployed, and neither side deploys without a yes from the broker.

## Fit

Use this when you can influence both sides and there are few enough consumers to name. For a public API, or a provider team that will not run verification, use schema diffing on the OpenAPI document instead.

## Workflow

1. **Consumer: test your real client class against the Pact mock server.** Calling the mock with a raw `fetch` in the test records a contract that production code may not honour.
2. **Ask only for fields you use, and match by type.** `like(...)` and `eachLike(...)` instead of literal values. An exact value in a response turns provider test data into a breaking change. Extra response fields are allowed by design; unexpected request fields are not.
3. **Publish from CI** with the git SHA as version and the branch name:

   ```bash
   pact-broker publish ./pacts --consumer-app-version "$GIT_SHA" --branch "$GIT_BRANCH"
   ```

4. **Provider: verify against a locally running instance** with downstream calls stubbed. Implement each provider state ("order 42 exists") as a data-setup hook, not as a mocked response.
5. **Select pacts by role, not `latest`**: `mainBranch: true` and `deployedOrReleased: true`. The second one is what protects the consumer version still in production.
6. **Enable pending pacts** and set the provider branch. A new expectation then reports failure without failing the provider build until it has been verified once. Without the branch property, pending status cannot be worked out properly.
7. **Publish verification results only from CI**, never from laptops.
8. **Gate, deploy, record**, in this order:

   ```bash
   pact-broker can-i-deploy --pacticipant orders --version "$GIT_SHA" --to-environment production
   ./deploy.sh
   pact-broker record-deployment --pacticipant orders --version "$GIT_SHA" --environment production
   ```

   Record after the last old instance is gone. After a rollback, call `record-deployment` again with the older version. Mobile apps and libraries use `record-release`, since old versions remain in use.

## Removing a field

Provider adds the new field, consumers move and deploy, then `can-i-deploy` for the version without the old field turns to yes. The broker shows who still reads it, which replaces asking in chat.

## Pitfalls

- **`can-i-deploy` says no with no failed row.** Usually nothing has been verified yet: the webhook that triggers provider verification is missing. Add `--retry-while-unknown 12 --retry-interval 10`.
- **An empty `eachLike` example** asserts that at least one element exists. The empty-list case needs its own interaction and state.
- **Testing provider logic through pacts**: twenty validation cases per endpoint. One example per distinguishable response shape is enough.
- **Forgetting to record one service's deployments.** The gate then compares with a stale version and still says yes.
- **Verification with authentication disabled** misses header changes. Inject a valid token in a request filter instead.

## Verify

- Rename a field the consumer reads, on a provider branch. Provider CI fails and names the consumer and the path.
- Rename a field no one reads. Provider CI passes.
- Ask `can-i-deploy` for an unpublished version. It exits non-zero.

## References

- [Can I Deploy](https://docs.pact.io/pact_broker/can_i_deploy)
- [Recording deployments and releases](https://docs.pact.io/pact_broker/recording_deployments_and_releases)
- [Pending pacts](https://docs.pact.io/pact_broker/advanced_topics/pending_pacts)
