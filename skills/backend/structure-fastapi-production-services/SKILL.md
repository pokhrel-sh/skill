---
name: structure-fastapi-production-services
description: Structure FastAPI services with correct resource lifetimes, transaction boundaries, thread use, limits and testable dependencies. Use when one slow call freezes every request, when "QueuePool limit of size 5 overflow 10 reached" appears, when clients get 200 but data was not saved, or when an app outgrows a single main.py. Not for event loop hangs in general; see diagnose-python-asyncio-deadlocks.
license: MIT
metadata:
  subcategory: frameworks
  technologies: fastapi, python, sqlalchemy
  stage: implement
  level: mid
  environment: backend service
  tools: uvicorn, pytest
  outputs: package layout, dependency graph, limits, integration tests
  related: diagnose-python-asyncio-deadlocks, coordinate-graceful-shutdown, validate-request-data-at-boundaries, build-reliable-background-jobs, pool-postgresql-connections-with-pgbouncer
  version: '1.0'
  provenance: original
---

# Structure FastAPI services for production

End state: shared resources open once per process, each request owns its transaction, a commit failure reaches the client, and nothing blocks the event loop.

## Workflow

1. **Check the version**: `python -c "import fastapi; print(fastapi.__version__)"`. FastAPI is still 0.x and minor releases can break, so pin it. Several features below are from late 2026.
2. **Lay out by feature**: `orders/{router,service,schemas,models}.py`, with `main.py` only assembling. Services take a session and plain arguments and never import `Request`, so jobs can call them.
3. **Open pools and HTTP clients once.** From 0.166 use `Depends(get_client, scope="lifespan")`; before that, the `lifespan=` context manager. The `on_event` hooks are deprecated.
4. **Commit before the response leaves.** Code after `yield` in a normal dependency runs *after* the response has been sent, so a failing commit there still yields a 200. Use function scope (0.121+):

   ```python
   async def get_session(factory: SessionFactory):
       async with factory() as session, session.begin():
           yield session          # commits on exit, rolls back on an exception

   Session = Annotated[AsyncSession, Depends(get_session, scope="function")]
   ```

   A `StreamingResponse` that reads from the session is the exception, since it needs request scope.
5. **Choose `def` or `async def` by what the body calls.** `async def` with a blocking library stalls every request in that process. Plain `def` runs in a thread pool.
6. **Size threads and connections together.** The pool has 40 threads by default, shared by sync endpoints, sync dependencies and file handling. SQLAlchemy allows 15 connections (5 plus 10 overflow). While those are held, the other 25 threads wait 30 seconds and then fail. Multiply by worker processes and replicas before comparing with the database limit.
7. **Set limits.** The request body is unlimited unless you pass `max_body_size` (0.164+) or cap it at the proxy. Put a timeout on every outgoing client. `Depends(..., max_concurrency=n)` (0.163+) bounds a scarce dependency *per process*.
8. **Run one process per container** under an orchestrator, and several workers on a plain host.

## Decisions

- **`BackgroundTasks` or a queue?** Background tasks live in the same process and vanish on a crash or deploy. Use them only for work you can lose.
- **Async or sync database stack?** Choose sync with `def` endpoints when the team's libraries are blocking and concurrency is modest. A mixed stack is harder to reason about than either.

## Pitfalls

- **`MissingGreenlet`** comes from lazy loading on an async session, often during response serialisation. Load relations eagerly, and set `expire_on_commit=False`.
- **Swallowed exceptions.** An `except` around `yield` that does not re-raise hides the failure from FastAPI's handlers.
- **Mounted sub-applications run their own lifespan**, which the parent does not start.
- **JSON clients without a `Content-Type`** fail validation since 0.132, because `strict_content_type` is on.
- **Behind a proxy, `request.client` is the proxy** unless Uvicorn's `--forwarded-allow-ips` names it. The literal `*` lets any client that reaches the port spoof its address.
- **Returning ORM objects without a response model** publishes every column.

## Verify

- Make the commit fail (deferred constraint) and assert that the client receives a 5xx.
- Add a one-second blocking call to an endpoint and hit `/health` concurrently; health latency should not move.
- Load test above the pool size and look for pool timeouts.
- Use `with TestClient(app) as client:`. Without the `with`, startup and shutdown do not run. Replace dependencies through `app.dependency_overrides` and clear it afterwards.

## References

- [Dependencies with yield: early exit and scope](https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/#early-exit-and-scope)
- [FastAPI lifespan](https://fastapi.tiangolo.com/advanced/events/)
- [Starlette thread pool](https://starlette.dev/threadpool/)
- [SQLAlchemy connection pooling](https://docs.sqlalchemy.org/en/20/core/pooling.html)
