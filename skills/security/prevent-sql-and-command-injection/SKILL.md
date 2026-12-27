---
name: prevent-sql-and-command-injection
description: Find and remove SQL, NoSQL and OS command injection, including the cases bind parameters cannot cover such as column names, sort order and argument injection. Use when queries or shell commands are built with string formatting, a scanner flags raw ORM calls, a dynamic ORDER BY comes from the request, or a filename reaches a subprocess. Not for browser-side injection; see prevent-cross-site-scripting.
license: MIT
metadata:
  subcategory: web
  technologies: sql, python, nodejs, postgresql, mysql
  stage: implement
  level: mid
  environment: backend service
  tools: semgrep, database client
  outputs: parameterised queries, identifier allowlists, argv-based process calls, regression tests
  related: prevent-cross-site-scripting, prevent-path-traversal, write-security-regression-tests, encrypt-and-audit-database-access
  version: '1.0'
  provenance: original
---

# Prevent SQL and command injection

End state: user input reaches interpreters only as bound data or as a value chosen from a fixed map, and the process or database role behind it can do little damage.

## Discover

- Search for the escape hatches rather than for "SQL": Django `RawSQL`, `.raw(`, `.extra(`; SQLAlchemy `text(f"`; Sequelize `literal(`; Prisma `$queryRawUnsafe`; Rails `where("... #{`; `shell=True`; `child_process.exec(`; `Runtime.exec(` with one string.
- Look inside stored procedures for `EXECUTE` or `sp_executesql` over concatenated text. A parameterised call to such a procedure is still injectable.
- Trace stored values too. A username saved safely and later interpolated by a nightly report is second-order injection.

## Workflow

1. **Bind every value.** For lists, prefer one array parameter (`WHERE id = ANY($1)` in PostgreSQL) to generating placeholders.
2. **Map identifiers.** Drivers cannot bind table names, columns, `ASC`/`DESC` or keywords, so translate request tokens to constants:

   ```python
   SORTS = {"created": "o.created_at", "total": "o.total_cents"}

   def order_clause(field: str, direction: str) -> str:
       column = SORTS.get(field, "o.created_at")
       return f"ORDER BY {column} {'ASC' if direction == 'asc' else 'DESC'}, o.id"
   ```

3. **Replace shells with argument vectors**, or better with a library call. Then stop option injection: a file named like `--output=x` is parsed as a flag. Put `--` before positional input, or `--end-of-options` for git revisions.
4. **Validate type before the driver sees it.** Reject objects where a scalar is expected.
5. **Cut the blast radius.** The application role should own no tables, lack `pg_execute_server_program` and superuser, and have no `FILE` privilege on MySQL.
6. **Add a lint rule** forbidding the unsafe helpers found in discovery, with a reviewed exception comment.

## Pitfalls

- **`mysql2` and `mysql` for Node: `query()` interpolates client-side.** An object passed where a string is expected expands into `key = value` pairs and can turn a comparison into a tautology. Use `execute()` plus schema validation, or set `stringifyObjects: true`.
- **MongoDB operator injection.** JSON bodies let a client send `{"$ne": null}` as a password. Cast to string or validate the schema at the edge.
- **`LIKE` with a bound parameter is safe but not correct**: `%` and `_` from the user still act as wildcards, which can force full scans. Escape them and declare `ESCAPE`.
- **Windows batch files.** Launching a `.bat` or `.cmd` goes through `cmd.exe`, which re-parses arguments even when you passed a list.
- **Escaping functions tied to the wrong charset or quote context.** An "escaped" value placed without quotes in a numeric position is unprotected.

## Verify

- For each fixed endpoint send a single quote, a backslash and an unknown sort key. Expect normal results or a 400, never a 500 with driver text.
- Enable statement logging in staging and confirm values arrive as parameters, separate from the SQL text.
- As the application role, attempt `DROP TABLE` and a server-side file read; both must be refused.
- Reintroduce one concatenated query on a branch and check that the lint rule fails the build.

## References

- [OWASP SQL injection prevention](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html)
- [OWASP OS command injection defense](https://cheatsheetseries.owasp.org/cheatsheets/OS_Command_Injection_Defense_Cheat_Sheet.html)
- [Python subprocess security considerations](https://docs.python.org/3/library/subprocess.html#security-considerations)
