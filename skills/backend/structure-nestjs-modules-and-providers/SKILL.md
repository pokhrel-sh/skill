---
name: structure-nestjs-modules-and-providers
description: Organise NestJS modules, provider scopes, global guards and lifecycle hooks so that dependency injection stays predictable and fast. Use when "Nest can't resolve dependencies" appears, when forwardRef is spreading, when request-scoped providers slow the app, when shutdown hooks never fire, or when moving to NestJS 12. Not for HTTP server hardening; see harden-express-and-fastify-services.
license: MIT
metadata:
  subcategory: frameworks
  technologies: nestjs, typescript, nodejs
  stage: implement
  level: mid
  environment: backend service
  tools: nest cli
  outputs: module map, provider scope review, bootstrap configuration, module tests
  related: harden-express-and-fastify-services, coordinate-graceful-shutdown, break-circular-dependencies, implement-row-level-multi-tenancy
  version: '1.0'
  provenance: original
---

# Structure NestJS modules and providers

End state: modules depend in one direction, exports form a small public surface, almost every provider is a singleton, and startup and shutdown order is known.

## Workflow

1. **Group by feature, not by layer.** Each module owns its controllers, services and data access, and exports only the services that others call. Never export a repository.
2. **Read the resolution error literally.** `Nest can't resolve dependencies of the OrdersService (?, ConfigService)` marks the failing argument with `?`. Check in this order: is the provider exported, is its module imported *here*, was the class imported with `import type`, and does a barrel `index.ts` create a file cycle? Set `NEST_DEBUG=true` for the full trace.
3. **Remove cycles instead of wrapping them.** Extract the shared part into a third module, or publish an event. `forwardRef` keeps the coupling and leaves construction order undefined.
4. **Register cross-cutting classes through tokens**: `{ provide: APP_GUARD, useClass: AuthGuard }`. `app.useGlobalGuards(new AuthGuard())` sits outside the container, so it cannot inject anything.
5. **Validate at the edge**: `new ValidationPipe({ whitelist: true, forbidNonWhitelisted: true, transform: true })`, or `StandardSchemaValidationPipe` with Zod-like schemas in v12.
6. **Call `app.enableShutdownHooks()`.** It is off by default, so `onModuleDestroy` and the others are never called on SIGTERM.
7. **Surface route conflicts** on v12:

   ```typescript
   const app = await NestFactory.create(AppModule, {
     routeConflictPolicy: { duplicate: 'error', shadow: 'warn' },
   });
   ```

   On Express, `@Get(':id')` declared before `@Get('me')` otherwise swallows it silently.

## Decisions

| Need | Use |
|---|---|
| Current user, tenant or locale in a service | `AsyncLocalStorage` store; providers remain singletons |
| A different instance per tenant (for example a connection) | Durable providers with a `ContextIdStrategy`, and a bound on the number of tenants |
| Real per-request state | `Scope.REQUEST`, close to the controller |
| Configurable infrastructure module | Dynamic module with `register` or `forRoot` |

## Pitfalls

- **Request scope spreads upwards.** One request-scoped logger injected into a base service makes every consumer, up to the controllers, be rebuilt for each request.
- **Request-scoped classes get no lifecycle hooks**, and Passport strategies and cron handlers must not be request-scoped.
- **Dynamic modules are identified by object reference** (since v11). Calling `CacheModule.register({...})` in two places creates two instances, hence two pools. Assign the result to a constant, or re-export it from one module.
- **`@Global()` hides dependencies.** Limit it to configuration and logging.
- **v12 packages are ESM-only.** CommonJS apps still work, but need Node 20.19+ or 22.12+. AWS Lambda disables `require(esm)`, so set `NODE_OPTIONS=--experimental-require-module`. Jest needs Node 24.9+, or move to Vitest.
- **v12 calls lifecycle hooks by module distance from the root**, deepest first, and in reverse at shutdown. Recheck code that relied on the earlier order.
- **v12 no longer inherits `@Optional()`** when a subclass declares its own constructor, so a formerly `undefined` dependency now throws at startup.

## Verify

- `Test.createTestingModule({ imports: [OrdersModule] }).compile()` succeeds for each feature module alone, which proves that its imports are complete.
- Draw the module graph, or run a dependency linter, and confirm zero cycles; `grep -rn forwardRef src` returns nothing.
- Log in a provider's constructor and send two requests. A second line means it is not a singleton.
- Send SIGTERM and see each `onModuleDestroy` run, with connections closed last.

## References

- [NestJS migration guide](https://docs.nestjs.com/migration-guide)
- [Injection scopes and durable providers](https://docs.nestjs.com/fundamentals/injection-scopes)
- [Lifecycle events](https://docs.nestjs.com/fundamentals/lifecycle-events)
- [Common errors](https://docs.nestjs.com/faq/common-errors)
