---
name: bridge-swift-and-objective-c
description: Make Swift and Objective-C work together in one app or framework - headers, nullability, error and async mapping, and replacing Objective-C classes one file at a time. Use for "Cannot find type in scope" across languages, "-Swift.h file not found", "cannot be marked @objc because its type cannot be represented in Objective-C", or unexpected nil crashes from Objective-C APIs.
license: MIT
metadata:
  subcategory: apple
  technologies: swift, objective-c, xcode
  stage: migrate
  level: senior
  environment: macos
  tools: swiftc, xcode
  outputs: annotated headers, bridging setup, migrated implementation files
  related: adopt-swift-strict-concurrency, prevent-swift-retain-cycles, mix-uikit-and-swiftui, migrate-with-strangler-fig
  version: '1.0'
  provenance: original
---

# Bridge Swift and Objective-C

End state: Objective-C headers describe their real contract to Swift, new code is Swift, and classes move across one at a time without their callers changing.

## Discover

- App target or framework? An app uses a bridging header. A **framework target cannot**: Swift sees only what its umbrella header exports, or a private module map for internal headers.
- Which headers lack `NS_ASSUME_NONNULL_BEGIN`. Their pointers arrive as implicitly unwrapped optionals, so a `nil` crashes at the first use in Swift, far from the cause.
- Which classes are archived with `NSKeyedArchiver`, named in storyboards, or looked up with `NSClassFromString`. Their runtime names are persistent data.

## Workflow

1. **Audit nullability first**, header by header, by reading the implementation. A wrong `nonnull` is worse than none, because Swift then removes the check completely.
2. **Improve the Swift view in the header** without touching Objective-C callers:

   | Macro | Effect |
   |---|---|
   | `NS_SWIFT_NAME(fetch(id:))` | Natural Swift name |
   | `NS_REFINED_FOR_SWIFT` | Imports with a `__` prefix so that you can wrap it |
   | `NS_ENUM` / `NS_CLOSED_ENUM` | Swift enum, with or without unknown cases |
   | `NS_SWIFT_UI_ACTOR` | Main-actor isolation |
   | lightweight generics | `[Item]` rather than `[Any]` |

3. **Break the include cycle.** Import `ProductName-Swift.h` only in `.m` files. In headers use `@class Foo;`. The generated header itself needs the bridged headers to be compiled, so importing it from one of them is circular.
4. **Expose Swift deliberately.** Annotate the members Objective-C needs with `@objc`; `@objcMembers` on the class exports everything and enlarges the binary. Swift structs, enums with payloads, generics, `Int?`, and throwing functions that return `Int` cannot be represented. Return an object, or `Void`, or wrap the value.
5. **Replace an implementation and keep its header.** With Swift 6.1 or later, keep `Foo.h`, delete `Foo.m` and write:

   ```swift
   @objc @implementation extension Foo {
       @objc var name: String
       @objc(initWithName:) init(name: String) { self.name = name; super.init() }
       @objc(fetchWithCompletion:) func fetch() async throws -> String { name }
   }
   ```

   The compiler reports "does not provide all required implementations" until every declared member exists. Objective-C callers and subclasses are unaffected. Ordinary Swift classes, by contrast, cannot be subclassed from Objective-C.
6. **Pin runtime names** when a persisted class becomes pure Swift: `@objc(MYAccount) final class Account`. Otherwise its name becomes `Module.Account` and old archives no longer decode.

## Pitfalls

- **Swift cannot catch `NSException`.** An out-of-range `NSArray` access or a KVC typo in Objective-C terminates the process, even inside `do/catch`. Wrap such calls in an Objective-C function that uses `@try` and returns an `NSError`.
- **`NSError **` is judged by the return value.** Swift throws when the method returns `nil` or `NO`. A method that fills the error but returns success is treated as success.
- **Completion handlers imported as `async`** must be called exactly once. An early return that forgets the block leaves the Swift caller suspended for ever, and a second call is a crash or undefined behaviour.
- **String and collection bridging copies.** Passing a large `[String]` to Objective-C in a loop converts it each time. Keep it as `NSArray` across the loop.
- **Method swizzling and KVO** need `@objc dynamic`. With `@objc` alone, Swift may call the method directly and bypass the replacement.
- **Unit tests that import only the Swift module** never see a broken `-Swift.h`. Keep at least one `.m` test file.

## Verify

- Open the generated interface of each header (Related Items, then Generated Interface) and check for `!` types and `Any`.
- Build with `-Wnullable-to-nonnull-conversion` and run the static analyzer on the audited files.
- Decode an archive that was produced by the last shipped version, after every class rename.
- Clean build on CI. Stale generated headers in derived data hide ordering problems locally.

## References

- [Importing Swift into Objective-C](https://developer.apple.com/documentation/swift/importing-swift-into-objective-c)
- [Designating nullability in Objective-C APIs](https://developer.apple.com/documentation/swift/designating-nullability-in-objective-c-apis)
- [SE-0436: Objective-C implementations in Swift](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0436-objc-implementation.md)
