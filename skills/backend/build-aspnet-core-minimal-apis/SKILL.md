---
name: build-aspnet-core-minimal-apis
description: Build production ASP.NET Core minimal APIs with working validation, typed results, problem details, default-deny authorization and correct service lifetimes. Use when validation attributes are ignored, when a DbContext is used after disposal, when a background service takes down the host, when client IPs are wrong behind a proxy, or when Program.cs keeps growing. Not for thread starvation; see avoid-csharp-async-deadlocks.
license: MIT
metadata:
  subcategory: frameworks
  technologies: aspnetcore, dotnet, csharp
  stage: implement
  level: mid
  environment: backend service
  tools: dotnet cli
  outputs: endpoint groups, validation and error contract, authorization defaults, integration tests
  related: avoid-csharp-async-deadlocks, diagnose-dotnet-production-with-dotnet-tools, design-api-error-contracts, validate-request-data-at-boundaries, coordinate-graceful-shutdown
  version: '1.0'
  provenance: original
---

# Build ASP.NET Core minimal APIs

End state: every endpoint has declared inputs, outputs and an authorization decision, bad requests return problem details, and `Program.cs` reads as a table of contents.

## Workflow

1. **Group endpoints by feature** with extension methods:

   ```csharp
   public static class OrderEndpoints
   {
       public static RouteGroupBuilder MapOrders(this IEndpointRouteBuilder app)
       {
           var group = app.MapGroup("/orders").WithTags("Orders").RequireAuthorization();
           group.MapGet("/{id:guid}", GetOrder);
           return group;
       }

       static async Task<Results<Ok<OrderDto>, NotFound>> GetOrder(
           Guid id, AppDbContext db, CancellationToken ct) =>
           await db.Orders.Where(o => o.Id == id).Select(OrderDto.Projection).FirstOrDefaultAsync(ct)
               is { } dto ? TypedResults.Ok(dto) : TypedResults.NotFound();
   }
   ```

   `Results<...>` makes the compiler check the declared outcomes and feeds OpenAPI, which plain `IResult` does not.
2. **Turn validation on.** DataAnnotations do nothing until you call `builder.Services.AddValidation()` (.NET 10+). Before .NET 10, use an endpoint filter.
3. **Reject unknown JSON properties** if typos matter. They are skipped by default; set `UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow` through `ConfigureHttpJsonOptions`.
4. **Unify errors**: `AddProblemDetails()`, `UseExceptionHandler()` and `UseStatusCodePages()`, so that exceptions and empty 404s share one format.
5. **Deny by default** with a fallback authorization policy that requires an authenticated user, then mark public endpoints with `AllowAnonymous()`. Health checks need it as well.
6. **Pass `CancellationToken`** to every awaited call; it fires when the client disconnects.
7. **Call other services through `IHttpClientFactory`**, with explicit timeouts and a resilience handler.

## Decisions

| Question | Choose |
|---|---|
| Endpoint filter or middleware? | Filter for logic that needs bound arguments; middleware for everything before routing decisions |
| Minimal API or controllers? | Controllers if you depend on MVC filters, custom model binders or content negotiation |
| Native AOT? | Only when startup or memory justifies it. It needs a `JsonSerializerContext` and libraries without runtime reflection |

## Pitfalls

- **Validation can be missing without a sound.** `AddValidation` is a source generator that sees types only in the assembly containing the call. If endpoints live in a class library, call it there too. No exception or log tells you.
- **Captive dependencies.** A singleton that takes a scoped `DbContext` keeps one instance for the process lifetime. Scope validation runs only in Development by default, so set `ValidateScopes` and `ValidateOnBuild` in tests or CI.
- **An unhandled exception in a `BackgroundService` stops the host** (since .NET 6). Catch inside the loop, and create a scope per iteration.
- **Forwarded headers trust only loopback** by default. Behind a load balancer add its network, or the client IP and scheme remain the proxy's.
- **Form endpoints need antiforgery.** Up to .NET 10 they require `UseAntiforgery()`. .NET 11 adds automatic cross-origin checks to form binding, but a cookie-authenticated *JSON* endpoint is not rejected by them.
- **.NET 11 emits OpenAPI 3.2 by default**, which older client generators may refuse. Set `options.OpenApiVersion` to 3.1 until they catch up.
- **Kestrel limits bodies to 30,000,000 bytes.** Raise it on the single endpoint that needs more.

## Verify

- With `WebApplicationFactory<Program>`, post an invalid body to *every* write endpoint and assert a 400 with `application/problem+json`. This detects the silent validation gap.
- Enumerate `EndpointDataSource` in a test, and fail for any endpoint without authorization metadata or an explicit `AllowAnonymous`.
- Abort a request during a slow query and confirm that the database command is cancelled.
- Stop the host while a job runs; it ends within `ShutdownTimeout`, 30 seconds by default.

## References

- [Validation in ASP.NET Core](https://learn.microsoft.com/en-us/aspnet/core/fundamentals/validation)
- [Minimal APIs quick reference](https://learn.microsoft.com/en-us/aspnet/core/fundamentals/minimal-apis)
- [Configure for proxies and load balancers](https://learn.microsoft.com/en-us/aspnet/core/host-and-deploy/proxy-load-balancer)
- [Hosting exception handling change](https://learn.microsoft.com/en-us/dotnet/core/compatibility/core-libraries/6.0/hosting-exception-handling)
