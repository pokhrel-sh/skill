---
name: design-llm-tool-schemas
description: Design function and tool definitions that a model picks correctly and fills with valid arguments, including names, descriptions, parameters and result shape. Use when a model calls the wrong tool, omits or invents arguments, confuses two similar functions, floods its context with raw API responses, or when wrapping a REST API as agent tools. Not for running the calls; see execute-tool-calls-robustly.
license: MIT
metadata:
  subcategory: tools
  technologies: json schema
  stage: design
  level: mid
  environment: any
  tools: none
  outputs: tool definitions, result contracts, selection test set
  related: execute-tool-calls-robustly, manage-large-tool-catalogs, produce-reliable-structured-outputs, build-mcp-servers, design-agent-loops
  version: '1.0'
  provenance: original
---

# Design LLM tool schemas

End state: tools shaped around what the user is trying to accomplish, whose definitions prevent most invalid calls and whose results are small enough to read.

## Workflow

1. **List the tasks, then derive tools.** One tool per intent beats one per endpoint. If `find_customer`, `get_plan` and `create_ticket` always run in that order, offer `open_ticket_for_customer`.
2. **Write the description as a selection rule**: what it does, when to use it, when to use a neighbour instead, what it returns, and what it will not do. Boundaries between siblings matter more than detail about either.
3. **Accept what the model has.** Models hold names and emails, not UUIDs. Resolve them inside the tool, and on ambiguity return the candidates.
4. **Make bad calls unrepresentable.** One enum `state` instead of `on` and `off` booleans; units in the parameter name (`timeout_seconds`); ISO 8601 with offset spelled out.
5. **Remove parameters your code already knows.** Tenant, user id and authorisation come from the session. If they are model-supplied, an injected instruction can change them.
6. **Turn on strict mode where offered.** With OpenAI strict functions, all properties must be in `required`; express optional ones as nullable.

   ```json
   {
     "name": "search_orders",
     "description": "Find orders by customer email or order number. Use before refund_order when the user has not given an order number. Returns at most 20, newest first. Does not include carts.",
     "strict": true,
     "parameters": {
       "type": "object",
       "properties": {
         "query": {"type": "string", "description": "Email or order number, e.g. A-10442"},
         "placed_after": {"type": ["string", "null"], "description": "ISO 8601 date, or null for any time"}
       },
       "required": ["query", "placed_after"],
       "additionalProperties": false
     }
   }
   ```

   The envelope varies: Anthropic and MCP call the schema `input_schema` and `inputSchema`.
7. **Design the result as carefully as the input.** Return the fields needed for the next decision, a total count, and a note when truncated: "20 of 312, narrow by date".
8. **Write errors as instructions**: "No order A-1044. Numbers have five digits. Try search_orders with the email."

## Pitfalls

- **Generated from OpenAPI without editing.** You inherit forty optional filters and descriptions written for people who can see the portal.
- **Large integer identifiers.** Values beyond 2^53 lose digits in JavaScript parsers. Send identifiers as strings.
- **Side effects hidden in a read-sounding tool.** `check_status` that also restarts a job will be called freely. Separate reads from writes so approval policy can tell them apart.
- **Relying on description text for safety.** "Only call this for admins" is a hint. Enforce it in the handler.
- **Renaming a tool in a live conversation.** History still contains calls to the old name, and the model imitates them.

## Verify

- Build 30-50 prompts with the expected tool, including "no tool" and near-miss cases. Score selection and argument accuracy separately.
- Swap the order of the definitions and rerun; selections should not move.
- Measure tokens of definitions and of the p95 result. A result larger than a few thousand tokens needs pagination or a summary field.

## References

- [OpenAI function calling](https://developers.openai.com/api/docs/guides/function-calling)
- [Anthropic tool definitions](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools)
- [Writing tools for agents](https://www.anthropic.com/engineering/writing-tools-for-agents)
