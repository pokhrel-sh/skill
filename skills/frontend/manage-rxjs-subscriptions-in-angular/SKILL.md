---
name: manage-rxjs-subscriptions-in-angular
description: Stop leaks, duplicate requests and race conditions caused by RxJS in Angular by choosing between async pipe, toSignal and takeUntilDestroyed, and the right flattening operator. Use when callbacks run after navigation, an HTTP call fires several times, NG0203 appears for takeUntilDestroyed or toSignal, search results arrive out of order, or double clicks create duplicate records.
license: MIT
metadata:
  subcategory: frameworks
  technologies: angular, rxjs
  stage: implement
  level: mid
  environment: angular
  tools: angular devtools, browser network panel, eslint
  outputs: refactored streams, teardown tests, operator choices
  related: migrate-angular-to-signals-and-standalone, find-browser-memory-leaks, implement-optimistic-updates-with-rollback, build-resilient-api-client
  version: '1.0'
  provenance: original
---

# Manage RxJS subscriptions in Angular

End state: no subscription outlives its owner, each request is issued once per intent, and concurrent requests resolve by an explicit rule.

## Discover

Search for `.subscribe(` in components, directives and `providedIn: 'root'` services, and mark each as finite (HTTP completes by itself) or endless (router events, form `valueChanges`, sockets, `interval`, subjects). Endless ones in components are the leaks. Endless ones in root services live for the page's lifetime, which may be intended.

## Decisions

| Need | Use |
|---|---|
| Show the latest value in a template | `toSignal(obs$, { initialValue })`, or a single `async` pipe |
| Run a side effect until destroyed | `.pipe(takeUntilDestroyed())` |
| Fetch from changing signals | `httpResource` or `rxResource` |
| Combine events, debounce, retry, cancel | Stay in RxJS |

| Overlapping inner requests | Operator |
|---|---|
| Only the newest matters (typeahead) | `switchMap` |
| Ignore repeats while busy (submit) | `exhaustMap` |
| Keep order (queue of edits) | `concatMap` |
| Independent (bulk uploads) | `mergeMap` with a concurrency number |

## Workflow

1. Flatten nested `subscribe` calls into one pipeline with the operator chosen above.
2. Create conversions in field initialisers or the constructor. In a method, pass `inject(DestroyRef)` saved earlier: `takeUntilDestroyed(this.destroyRef)`.
3. Put `takeUntilDestroyed` **last**, after flattening operators. Placed above `switchMap`, it ends the outer stream while the inner one continues.
4. Catch errors **inside** the inner observable so the outer stream survives:

   ```ts
   results = toSignal(
     toObservable(this.query).pipe(
       debounceTime(250),
       switchMap(q => this.api.search(q).pipe(catchError(() => of([])))),
     ),
     { initialValue: [] },
   );
   ```

5. Share cold sources once with `shareReplay({ bufferSize: 1, refCount: true })`.

## Pitfalls

- **`switchMap` on writes abandons the response, not the server's work.** Rapid saves can commit in either order, with no error shown.
- **`shareReplay(1)` keeps its source connected** after all subscribers leave. For an interval or socket that is a permanent leak.
- **Every `async` pipe subscribes separately**, so three pipes on one HTTP observable send three requests.
- **An error in a `toSignal` source is rethrown whenever the signal is read**, which can blank the template long after the failure.
- **`toSignal` subscribes immediately** and must not be called repeatedly, for example in a getter.
- **`toObservable` drops intermediate values.** Three synchronous `set` calls emit once, so do not count events with it.
- **`finalize` runs on unsubscribe too**; a spinner reset there also fires when the user leaves.
- **`firstValueFrom` rejects with `EmptyError`** if the stream completes without a value.

## Verify

- Navigate away and back ten times, then trigger one socket message: the handler logs once.
- Type a query quickly under throttling. Older requests show as cancelled and the list matches the text in the box.
- Double-click Save and count POST requests: one.
- In a unit test, `fixture.destroy()` followed by `subject.observed` returns `false`.

## References

- [takeUntilDestroyed](https://angular.dev/ecosystem/rxjs-interop/take-until-destroyed)
- [Signals interop: toSignal and toObservable](https://angular.dev/ecosystem/rxjs-interop)
- [RxJS shareReplay](https://rxjs.dev/api/operators/shareReplay)
