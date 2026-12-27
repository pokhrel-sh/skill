---
name: write-security-regression-tests
description: Write automated tests that keep security properties true, such as route authorization matrices, tenant isolation, header and cookie checks, and tests that fail on the vulnerable commit. Use when a fixed vulnerability came back, new endpoints ship without auth, a pentest finding needs a lasting test, or security checks exist only as a yearly review. Not for random input generation; see fuzz-test-parsers-and-apis.
license: MIT
metadata:
  subcategory: operations
  technologies: pytest, semgrep, any
  stage: test
  level: mid
  environment: ci
  tools: pytest, semgrep
  outputs: invariant tests, route coverage check, static rules, negative controls
  related: remediate-reported-vulnerabilities, find-broken-object-level-authorization, fuzz-test-parsers-and-apis, choose-test-portfolio-by-risk, run-mutation-testing
  version: '1.0'
  provenance: original
---

# Write security regression tests

End state: a developer who forgets a security control gets a red build naming the control, including on code that did not exist when the test was written.

## Workflow

1. **State the invariant**, not the bug: "every non-public route rejects an anonymous request", "no response for tenant B contains tenant A's marker".
2. **Quantify over the code base.** Enumerate from the framework so new routes are included automatically (FastAPI shown):

   ```python
   import pytest
   from app.main import app

   PUBLIC = {("GET", "/health"), ("POST", "/login")}
   ROUTES = [(m, r.path) for r in app.routes
             for m in getattr(r, "methods", None) or ()
             if m not in ("HEAD", "OPTIONS")]

   @pytest.mark.parametrize("method,path", ROUTES)
   def test_requires_login(client, method, path):
       if (method, path) in PUBLIC:
           pytest.skip("reviewed as public")
       url = path.replace("{", "").replace("}", "")
       assert client.request(method, url).status_code in (401, 403)
   ```

   The public list becomes a reviewed file; protect it with code owners.
3. **Prove the test can fail.** Check out the vulnerable commit or revert the fix, run it, and keep the output in the pull request. A test never seen red may be testing the login redirect.
4. **Assert the effect as well as the status**: the row is unchanged, no email was sent, no job was queued.
5. **Pair each denial with an allowed case** using the same request and the right actor. Otherwise a broken fixture that returns 403 to everyone looks like success.
6. **Push down to the cheapest layer.** Unit-test policy functions exhaustively, sample at HTTP level, and use a static rule for "this API must not be called".
7. **Run a small safe subset after deployment** against production with synthetic accounts, since proxies and configuration break controls that code tests cannot see.

## Decisions

- Mistake recognisable from syntax (raw query helper, disabled TLS verification): static rule, runs in seconds.
- Mistake depends on data ownership or state: integration test with two actors.
- Mistake lives in the edge or infrastructure: probe of the deployed environment, or a policy test on the plan.
- Parser crash or memory error: add the input to the fuzz corpus and keep it as a fixed case.

## Pitfalls

- **Test configuration turns controls off.** CSRF protection, rate limits and secure cookies are commonly disabled in the test client. Have one suite that runs with production settings.
- **Mocked authorisation** in shared fixtures makes every test an administrator. Default the fixture to the least privileged user.
- **A 404 from a wrong URL passes a "not accessible" assertion.** The positive pair catches it.
- **Matching on payload strings** tests the filter instead of the property.
- **Validation before authentication**: a 422 for anonymous callers reveals the schema and hides whether auth exists. Treat it as a failure.
- **Security tests quarantined for flakiness** are silently off. Give them an owner and a short fix deadline.

## Verify

- Add a dummy unprotected route on a branch; the suite fails and names it.
- Delete one authorisation check, or run a mutation tool on the policy module; no mutant survives.
- Every closed security finding links to a test identifier.

## References

- [OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/)
- [OWASP authorization testing automation](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Testing_Automation_Cheat_Sheet.html)
- [Semgrep: writing rules](https://semgrep.dev/docs/writing-rules/overview)
