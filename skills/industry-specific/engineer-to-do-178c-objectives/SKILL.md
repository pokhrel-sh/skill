---
name: engineer-to-do-178c-objectives
description: Organise airborne software work so that DO-178C objectives for the assigned level can be demonstrated, covering planning, traceability, structural coverage, tool qualification and audits. Use when a team must certify avionics software, coverage gaps appear late, a code generator needs qualification, or old DO-178B code is reused. Not for road vehicles; see engineer-to-iso-26262-safety.
license: MIT
metadata:
  subcategory: aerospace-automotive
  technologies: c, c++, ada
  stage: design
  level: staff
  environment: avionics
  tools: requirements management, coverage analyser, static analyser
  outputs: certification planning outline, traceability structure, coverage plan, tool qualification list
  related: engineer-to-iso-26262-safety, interpret-coverage-usefully, turn-vague-requests-into-testable-requirements, write-static-analysis-rules, prove-code-with-dafny-or-verus
  version: '1.0'
  provenance: original
---

# Engineer to DO-178C objectives

End state: for every applicable objective there is an activity, a piece of evidence and an independent check where required, agreed with the authority before coding begins.

DO-178C (EUROCAE ED-12C) is sold by RTCA and EUROCAE. This skill does not reproduce it; work from a licensed copy, since objective wording and tables decide compliance. In the US, FAA AC 20-115D (2017) recognises it as an acceptable means of compliance, not the only one; EASA's counterpart is AMC 20-115D. The certification authority or its delegates make the finding. Involve them and an experienced certification lead from the outset.

## Workflow

1. **Get the software level from the system safety assessment** (A to E). It follows from the failure condition the software can contribute to; software teams do not choose it.
2. **Write the plans first:** the Plan for Software Aspects of Certification, then development, verification, configuration management and quality assurance plans, plus the standards for requirements, design and code. Obtain agreement on the first before spending on code. Reviews by the authority are commonly staged as planning, development, verification and final.
3. **Build traceability as data**, bidirectional: system requirement, high-level requirement, low-level requirement, source, test case, test procedure, result. Enforce it in CI. Rebuilding it at the end is the classic schedule disaster.
4. **Label derived requirements** (those that do not trace upward) and send each to the system safety process. Forgetting this is a frequent audit finding.
5. **Write tests from requirements**, including robustness cases. Then measure structural coverage obtained by those tests.
6. **Resolve each coverage gap** as a missing test, a missing requirement, dead code to remove, or deactivated code to justify. Adding a test that merely executes the line, without a requirement, defeats the purpose.
7. **Freeze a baseline** and run formal verification from controlled procedures, with problem reports handled under change control.

## Decisions

| Level | Structural coverage expected |
|---|---|
| A | Modified condition/decision (MC/DC), decision and statement |
| B | Decision and statement |
| C | Statement |
| D | None |

- **Object or source coverage:** at Level A, compiler-generated object code that does not trace directly to source needs extra verification. Choose compiler and optimisation settings with that in mind.
- **Tool qualification** is needed when a tool eliminates, reduces or automates a process *and* its output is not verified. Tools that could insert an error need the strictest treatment (TQL-1 at Level A, down to TQL-4 at Level D), under DO-330. Verifying the output is often cheaper than qualifying the tool.
- **Supplements apply when the technique is used:** DO-331 for models, DO-332 for object-oriented code, DO-333 for formal methods. They cannot stand alone.
- **Legacy DO-178B software:** AC 20-115D section 9 has a flow chart. Reuse is possible, but you may not claim DO-178C without meeting its conditions.
- **Multi-core processors:** add AC 20-193 and AMC 20-193, and analyse interference channels early.

## Pitfalls

- Independence is about who verifies, not another reading by the author. Record names.
- Data and control coupling coverage is an objective of its own; 100% statement coverage does not satisfy it.
- Unit tests in a host simulator may not count for objectives that require the target computer or a justified equivalent.
- Low-level requirements written after the code merely restate it, and reviewers notice.
- An open-source library brings its missing life-cycle data. Budget the reverse engineering or leave it out.

## Verify

- Choose ten requirements and ten source functions at random and walk the trace both ways, by hand, in front of someone outside the team.
- Run a mock audit after planning and again after the first feature is entirely complete, not at the end.
- Rebuild the executable from the baseline on a clean machine and compare it bit for bit.
- Confirm that each objective in the licensed annex tables has a named evidence item for your level.

## References

- [FAA AC 20-115D](https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_20-115D.pdf)
- [FAA AC 20-193, multi-core processors](https://www.faa.gov/documentLibrary/media/Advisory_Circular/AC_20-193.pdf)
- [FAA Order 8110.49A, software approval guidelines](https://www.faa.gov/documentLibrary/media/Order/FAA_Order_8110.49A.pdf)
