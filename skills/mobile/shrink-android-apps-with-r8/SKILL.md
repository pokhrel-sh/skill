---
name: shrink-android-apps-with-r8
description: Enable R8 full mode with resource shrinking, narrow keep rules and fix release-only crashes. Use when a release build throws ClassNotFoundException, NoSuchMethodException or returns null JSON fields while debug works, when keep rules contain package wildcards, or when Play Console flags low DEX code optimization. Not for total download size; see reduce-mobile-app-download-size.
license: MIT
metadata:
  subcategory: android
  technologies: android, r8, gradle, kotlin
  stage: optimize
  level: senior
  environment: android
  tools: gradle, retrace, r8 configuration analyzer
  outputs: optimized release build, minimal keep rules, archived mapping files
  related: reduce-mobile-app-download-size, reduce-mobile-app-startup-time, symbolicate-and-triage-mobile-crashes, harden-mobile-app-security
  version: '1.0'
  provenance: original
---

# Shrink Android apps with R8

End state: the release build runs R8 in full mode with rules that name specific members, and each release archives the mapping that decodes its traces.

## Discover

- AGP version decides the syntax and the defaults:

  | AGP | Behaviour |
  |---|---|
  | 8.0 | Full mode is the default. Look for `android.enableR8.fullMode=false` left in `gradle.properties` |
  | 9.0 | `proguard-android.txt` is rejected because it contains `-dontoptimize`. `-keep class A` no longer keeps A's no-argument constructor. Optimized resource shrinking is on |
  | 9.3 | New DSL: `optimization { enable = true }`, with rules in `src/main/keepRules/*.keep` |

- Which code uses reflection: Gson models, class names in XML or JSON, JNI callbacks, `Class.forName`, enums parsed by name.

## Workflow

1. Turn on code and resource shrinking for release, and make a release-like variant that CI can run UI tests on.
2. Dump what R8 really received by adding `-printconfiguration build/r8/full-config.txt`. Libraries ship their own consumer rules, and one `-keep class com.vendor.** { *; }` can cancel most of the benefit.
3. For each broad rule, find the reflective access it protects and name it. Keep members, not packages:

   ```text
   -keepclassmembers class com.example.api.** {
       @com.google.gson.annotations.SerializedName <fields>;
   }
   -keepclasseswithmembernames class * { native <methods>; }
   -keep class com.example.plugin.CsvExporter { <init>(); }
   ```

4. Replace reflection with generated code where you can. kotlinx.serialization and Moshi codegen need almost no rules.
5. Delete one broad rule at a time, build, and run the release-variant tests. Bulk deletion makes failures hard to attribute.
6. Upload `mapping.txt` with every release. An App Bundle includes it for Play, but your crash reporter needs its own upload.

## Diagnose

| Symptom | Likely cause |
|---|---|
| JSON fields are null or default, no exception | Field names were obfuscated |
| `NoSuchMethodException: <init> []` | Constructor removed; keep `<init>()` |
| Missing type parameter in a `TypeToken` | Generic `Signature` stripped in full mode. Gson 2.11 and later ships the rules |
| `Resources$NotFoundException` | Resource fetched with `getIdentifier`; list it in `res/raw/keep.xml` with `tools:keep` |
| `AbstractMethodError` or missing enum value | Interface or enum reached only from native code or by name |

Ask R8 directly with `-whyareyoukeeping class com.example.Foo`, and use `-printusage` to list what it removed.

## Pitfalls

- **`-dontwarn` to silence missing classes** hides real removals. Confirm each reported class is unused at runtime.
- **`-dontobfuscate` for readable traces** gives up size. Retrace instead.
- **Rules in a library's `proguard-rules.pro`** do not reach consumers; publish them through `consumerProguardFiles`.
- **Play visibility.** Android vitals wants at least 25% for shrinking, optimization and obfuscation in apps with 10 MB or more of uncompressed DEX. Google says shortfalls may affect store visibility from 15 February 2027. Upgrading AGP can reveal a finding that older, broken statistics had hidden.

## Verify

- Run the release variant's UI suite and every deserialisation path, including error responses.
- Compare DEX size, method count and cold start with the previous release.
- Run `android analyze app.aab` for the same percentages Play reports.
- Crash on purpose, then decode it with `retrace mapping.txt trace.txt` using the archived file.

## References

- [Enable app optimization](https://developer.android.com/topic/performance/app-optimization/enable-app-optimization)
- [R8 full mode](https://developer.android.com/topic/performance/app-optimization/full-mode)
- [DEX code optimization in Android vitals](https://developer.android.com/google/play/vitals/code-optimization)
