---
name: govern-design-systems
description: Run a design system as a product with contribution paths, versioning rules for visual changes, deprecation windows, adoption measurement and staffing limits. Use when teams fork or detach components, when upgrades are feared, when requests pile up on two maintainers, when nobody knows which button is current, or when deciding what belongs in the shared library. Not for token tooling; see build-design-token-pipeline.
license: MIT
metadata:
  subcategory: systems
  technologies: any
  stage: maintain
  level: staff
  environment: any
  tools: static analysis, codemods, issue tracker
  outputs: governance document, contribution process, deprecation policy, adoption report
  related: build-design-token-pipeline, test-visual-regressions, translate-figma-designs-to-code, design-stable-library-apis, audit-wcag-2-2-conformance
  version: '1.0'
  provenance: original
---

# Govern design systems

End state: a team knows within a day whether its need is met by the system, a local build or a contribution, and can upgrade on a predictable schedule.

## Discover

- **Measure use from code, not surveys.** Scan consumer repositories for imports and props, for example with `react-scanner`, and record version, count per component, overrides through `className` or `style`, and local lookalikes.
- **Ask forkers why.** Most forks trace to a missing variant, slow review or a blocked upgrade. Each has a different remedy.
- **Compare the design library with the code**: components present in one alone, and props without a matching variant.

## Workflow

1. **Write the entry test.** A pattern enters when at least three teams need it, its behaviour is stable, and an owner exists. Otherwise it stays local with a link from the docs.
2. **Publish the tiers**: core (supported, versioned), labs (may change, prefix visible in the import path), local recipes (copied on purpose).
3. **Define change classes**, because semantic versioning does not say what counts as breaking for visuals:

   | Change | Release |
   |---|---|
   | Removed or renamed prop, token, slot or CSS hook | Major |
   | DOM structure or role changed | Major; tests and selectors depend on it |
   | Size change that can reflow a consumer's layout | Major, or behind a flag in a minor |
   | Colour or radius within the same role | Minor, with captures in the notes |
   | Contrast or accessibility correction | Patch, announced |

4. **Set contribution lanes with time limits**: fix (review in two days), variant (one week, needs evidence from two products), new component (proposal first).
5. **Deprecate in four moves**: announce with a replacement, warn in lint or at runtime in development, supply a codemod, remove in the next major after the stated window (two quarters is a workable start).
6. **Define done** for a component: states, keyboard and screen reader notes, forced colours, right-to-left, documentation of when not to use it, visual baselines.
7. **Report quarterly**: share of interface built from the system, version spread, override rate, time to answer requests.

## Decisions

- **Central team** when consistency or regulation dominates. **Federated** with product-team maintainers when needs differ. In both, one person can say no.
- **Escape hatches**: allow composition and slots freely; treat style overrides as signals to be counted and read.
- **Extend or split**: when a component passes about 15 props or has boolean pairs that contradict each other, split it.

## Pitfalls

- **Adoption as the only target** pushes teams to use components where they do not fit. Pair it with override rate and satisfaction.
- **Large majors that arrive yearly** accumulate fear. Prefer small ones, each with a codemod that has been run against real consumer code.
- **Two versions on one page** duplicate global styles and context. Check for duplicates in the bundle.
- **The system inherits blame for accessibility.** Accessible parts still make inaccessible pages; consumers keep their audit duty.
- **Undocumented exceptions** spread by copying. Record each with an expiry date.

## Verify

- Upgrade two real consumer applications to the release candidate before publishing. Their visual diffs are only those listed in the notes.
- Pick ten recent requests; the median reached a decision within its lane's limit.
- Run the scanner again: overrides and local copies of the top five components are falling.
- A new engineer finds the current button and its rules in under two minutes.

## References

- [Semantic Versioning](https://semver.org/)
- [react-scanner](https://github.com/moroshko/react-scanner)
- [jscodeshift](https://github.com/facebook/jscodeshift)
