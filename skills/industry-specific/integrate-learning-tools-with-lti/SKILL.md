---
name: integrate-learning-tools-with-lti
description: Connect a learning tool to Canvas, Moodle, Blackboard, D2L and similar platforms using LTI 1.3 and LTI Advantage for launch, deep linking, rosters and grades. Use when a launch fails with a state or nonce error in Safari, the tool works in a new tab but not embedded, scores do not appear in the gradebook, or one install mixes up courses. Not for general login; see implement-openid-connect-login.
license: MIT
metadata:
  subcategory: education-research
  technologies: lti 1.3, openid connect, jwt
  stage: implement
  level: senior
  environment: education technology
  tools: 1edtech reference platform, browser devtools
  outputs: launch handler, platform registry, grade sync job
  related: implement-openid-connect-login, issue-and-validate-jwts-safely, build-assessment-and-grading-systems, protect-student-data, build-reliable-background-jobs
  version: '1.0'
  provenance: original
---

# Integrate learning tools with LTI

End state: a launch from any registered platform is validated, maps to the right tenant, course and user, and grades arrive reliably with retries.

## Workflow

1. **Key registrations by issuer and client ID, then deployments beneath them.** Large cloud platforms share a single issuer across all schools, so `iss` alone cannot identify a customer. `deployment_id` is required in the launch and distinguishes installations.
2. **Implement the three-step launch:** the platform calls your login initiation URL, you redirect to its authorisation endpoint with `response_mode=form_post`, `prompt=none`, `state` and `nonce`, and it posts an `id_token`.
3. **Validate** signature against the platform's key set, `iss`, `aud` (and `azp` when present), `exp`, a single-use `nonce`, `state`, message type, LTI version `1.3.0` and a known deployment.
4. **Survive blocked cookies.** Embedded in an iframe, your cookie is third-party. Set `SameSite=None; Secure; Partitioned`, and also implement the 1EdTech platform storage flow: `postMessage` with `lti.put_data` and `lti.get_data`, sent to the authorisation endpoint's origin, with the reply's origin checked. If both fail, offer a button that opens a new window.
5. **Create your own session after launch**, scoped to that course and role. Do not reuse the `id_token` as an API credential.
6. **Post grades from a queue.** Append `/scores` to the line item URL's *path* and keep its query string. Send media type `application/vnd.ims.lis.v1.score+json`.
7. **Page through rosters** by following the `Link: rel="next"` header, and store `rel="differences"` for incremental sync.

## Grade rules that cause silent failures

- `timestamp` must strictly increase for a user and line item, with sub-second precision. A retry carrying an older time may be discarded as out of order. Stamp the time when the score changed, not when it was sent.
- Send `gradingProgress: "FullyGraded"` for a final score. Platforms may choose not to record anything else, such as `PendingManual`.
- `scoreGiven` and `scoreMaximum` are rescaled to the line item, so 1 out of 2 becomes 50 on a 100-point column.
- `userId` is the `sub` from that platform, not an email address.

## Decisions

- **Deep linking or manual links:** support deep linking so instructors can pick content and you can attach a line item to it. Manual links lack your resource ID.
- **Line item created by platform or tool:** use the one supplied in the launch claim when present. Create more only for multi-part grades; duplicates in gradebooks annoy teachers.
- **LTI 1.1:** support it solely for migration. It relies on a shared secret and OAuth 1 signatures, and 1EdTech has deprecated it.

## Pitfalls

- `sub` may be absent in anonymous launches, and name and email depend on the platform's privacy setting. Do not require email.
- Matching accounts by email across schools merges two people, or one person's roles.
- Copying a course duplicates links with old custom parameters. Two sections then share an assignment unless the context ID is part of your key.
- Platform keys rotate. Refresh the key set upon an unknown `kid`, with rate limiting.
- Administrators test as themselves; "student view" users are often synthetic and refuse grades.

## Verify

- Launch in Safari and in Firefox with strict tracking protection, embedded, with a fresh profile.
- Replay a captured launch form; it is refused.
- Alter `deployment_id` to an unregistered one and confirm the launch is rejected.
- Post a score, change it, revert to the first value: the gradebook shows every step correctly.
- Test at least two different platforms and a copied course.

## References

- [LTI 1.3 core specification](https://www.imsglobal.org/spec/lti/v1p3)
- [1EdTech security framework](https://www.imsglobal.org/spec/security/v1p0/)
- [Assignment and Grade Services 2.0](https://www.imsglobal.org/spec/lti-ags/v2p0)
- [LTI postMessage storage](https://www.imsglobal.org/spec/lti-pm-s/v0p1)
