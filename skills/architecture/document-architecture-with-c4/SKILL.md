---
name: document-architecture-with-c4
description: Produce C4 context, container and component diagrams as code, reviewed and validated in CI, so they stay true. Use when architecture diagrams are outdated or contradict each other, when a box-and-arrow picture has no legend or technology, when onboarding needs a system overview, or when setting up Structurizr DSL or Mermaid diagrams. Not for recording why a choice was made; see write-architecture-decision-records.
license: MIT
metadata:
  subcategory: evolution
  technologies: structurizr, c4, mermaid, plantuml
  stage: maintain
  level: mid
  environment: any
  tools: structurizr, docker
  outputs: workspace DSL, rendered diagrams, CI validation, drift check
  related: write-architecture-decision-records, onboard-to-unfamiliar-codebase, operate-service-catalog-with-backstage, threat-model-with-stride, identify-service-boundaries-with-bounded-contexts
  version: '1.0'
  provenance: original
---

# Document architecture with C4

End state: one model in the repository generates every diagram, each picture answers one question for one audience, and CI rejects a broken model.

## Decisions

| Diagram | Question | Keep it? |
|---|---|---|
| System context | Who uses it, and what does it depend on? | Always. One per system |
| Container | What runs separately, and how do the parts talk? | Always. The most valuable one |
| Component | What is inside one container? | Only for containers that people get lost in. It ages in weeks |
| Code | Class structure | Do not draw. The IDE generates it |
| Deployment | Where does it run, in which zones? | If operations or security review needs it |
| Dynamic | In which order does one tricky flow happen? | For two or three critical flows |

A *container* in C4 is a separately running application or data store. It is not a Docker container, and a shared library is not one.

**Tool**: Structurizr DSL when more than one diagram shares elements, because they come from a single model. Mermaid's C4 syntax has no shared model, no legend, and places shapes by statement order; use it for one or two small diagrams that must render inside a Markdown page.

## Workflow

1. **Collect the containers from reality**: deployment manifests, database list, topics, and traces for the connections. Interviews produce the system as intended.
2. **Write the model.**

   ```text
   workspace "Orders" {
     !identifiers hierarchical
     model {
       customer = person "Customer"
       shop = softwareSystem "Shop" {
         web = container "Web app" "Checkout UI" "Next.js"
         api = container "Orders API" "Prices and accepts orders" "Go"
         db = container "Orders database" "Orders, outbox" "PostgreSQL"
         placed = container "orders.placed" "One event per order" "Kafka topic"
       }
       customer -> shop.web "Checks out" "HTTPS"
       shop.web -> shop.api "Submits order" "JSON/HTTPS"
       shop.api -> shop.db "Writes order and outbox row" "SQL"
       shop.api -> shop.placed "Publishes order placed" "Kafka"
     }
     views {
       systemContext shop "Context" {
         include *
         autoLayout lr
       }
       container shop "Containers" {
         include *
         autoLayout lr
       }
     }
   }
   ```

3. **Label each arrow with intent and protocol**, in the direction of the dependency (who calls), not of the data. "Uses" says nothing.
4. **Validate and export in CI** with the unified image:

   ```bash
   docker run --rm -v "$PWD:/usr/local/structurizr" structurizr/structurizr \
     validate -workspace workspace.dsl
   docker run --rm -v "$PWD:/usr/local/structurizr" structurizr/structurizr \
     export -workspace workspace.dsl -format mermaid -output diagrams
   ```

   `validate` exits non-zero with the line number of an undefined element. Pin a dated image tag. Older guides use the separate `structurizr-cli` tool; its commands now live in this image.
5. **Link the diagram from the README** and put its update in the pull request template for changes to deployments, data stores or external dependencies.

## Pitfalls

- **One "Kafka" box in the middle** with arrows from everything hides who depends on whom. Model topics or queues as containers, grouped by owner.
- **More than about 20 elements** in a picture. Split by domain or by flow and filter with `include`, before reducing the font.
- **Levels mixed**: a class beside a cloud service beside a person. Each box must be of the level the diagram claims.
- **Manual layout lost.** Without `autoLayout`, positions are stored in `workspace.json`. Commit that file, or every render rearranges the picture.
- **Aspirational boxes** among real ones. Mark planned elements with a tag and a style, or keep them in a separate view.
- **Hiding the awkward parts**, such as the nightly export or the shared database. These are what readers need most.

## Verify

- Compare the container list with the running deployments by script or once a quarter. Missing and surplus names are drift.
- Give the container diagram to someone new, and let them say what fails if one box stops. Correct the picture where they are wrong.
- View the rendered output at the size used in the documentation, and check that labels are readable and lines do not cross text.

## References

- [C4 model: diagrams](https://c4model.com/diagrams)
- [C4 model: container](https://c4model.com/abstractions/container)
- [Structurizr DSL](https://docs.structurizr.com/dsl)
- [Structurizr validate command](https://docs.structurizr.com/validate)
- [Mermaid C4 diagrams](https://mermaid.js.org/syntax/c4.html)
