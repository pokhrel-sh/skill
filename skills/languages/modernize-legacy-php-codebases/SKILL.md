---
name: modernize-legacy-php-codebases
description: Bring an old PHP application onto a supported version with production-observed deprecations, characterisation tests, PHPStan baselines and small Rector steps. Use when stuck on PHP 5.x or 7.x, "Creation of dynamic property is deprecated" or "Passing null to parameter" floods the logs, comparisons change after PHP 8, or includes and globals have no autoloading.
license: MIT
metadata:
  subcategory: scripting
  technologies: php, composer, rector, phpstan
  stage: migrate
  level: senior
  environment: any
  tools: composer, rector, phpstan, phpunit
  outputs: supported PHP version, static analysis baseline, automated refactoring configuration
  related: characterize-legacy-code-before-change, migrate-with-strangler-fig, run-automated-code-migrations, decide-rewrite-versus-refactor
  version: '1.0'
  provenance: original
---

# Modernize legacy PHP codebases

End state: production runs a PHP version that still receives security fixes, static analysis blocks new problems, and each step was deployable on its own.

## Discover

- Versions in use: web, CLI and cron often differ. Compare `php -v` with `phpinfo()` through the web server.
- `composer why-not php 8.4` lists the packages that block the target. Without Composer, introducing it is step one.
- How errors are handled. Many old handlers turn every notice into an `ErrorException`. With those, a *deprecation* on the new version becomes an HTTP 500. Make the handler log `E_DEPRECATED` and `E_USER_DEPRECATED` without throwing before you upgrade anything.

## Workflow

1. **Create a safety net at HTTP level.** Record responses for the 50 most used URLs and compare them after each step. Unit tests come later, once code can be loaded in isolation.
2. **Introduce Composer autoloading beside the includes.** Use `autoload.classmap` for the old directories, since the names rarely satisfy PSR-4, and `autoload.files` for function libraries. Then delete `require` lines gradually.
3. **Baseline PHPStan.** Run `vendor/bin/phpstan analyse --level 1 --generate-baseline`, then raise the level one step at a time. Undefined variables and wrong argument counts at the lowest levels are real bugs in old code.
4. **Upgrade in hops and deploy each one**: 7.4, then 8.0, then onward one or two minors at a time. Run the test suite on current and next versions in the same pipeline.
5. **Apply Rector in levels**, not entire sets, so that each diff can be reviewed. It respects the PHP version in `composer.json`.

   ```php
   <?php
   use Rector\Config\RectorConfig;

   return RectorConfig::configure()
       ->withPaths([__DIR__ . '/src'])
       ->withPhpLevel(0)
       ->withTypeCoverageLevel(0);
   ```

   Run `vendor/bin/rector --dry-run`, commit, raise the number by one, repeat.
6. **Add `declare(strict_types=1)` file by file, and late.** It affects calls made *from* that file, so a file full of form input that relied on `"5"` becoming `5` starts to throw.

## What breaks where

| Version | Change that bites |
|---|---|
| 8.0 | `0 == "foo"` is now false; string-to-number comparisons in old `switch` and `in_array` calls change silently |
| 8.0 | Undefined array keys and variables are warnings, not notices; arithmetic on arrays throws |
| 8.1 | Passing `null` to built-in functions such as `strlen` or `trim` is deprecated |
| 8.2 | Dynamic properties are deprecated; declare them, or use `#[AllowDynamicProperties]` as a stopgap |
| 8.4 | `function f(string $s = null)` is deprecated; write `?string` |
| 8.5 | Backtick shell execution and `(integer)`-style casts are deprecated |
| 8.6 | Session cookies default to `HttpOnly` and `SameSite=Lax`, and strict session IDs are on: cross-site POST callbacks lose their session |

## Pitfalls

- **The 8.0 comparison change produces no message.** Search for `==`, `switch` and `in_array` without its third argument where one side is numeric and the other is user text. Test those paths explicitly.
- **Typed properties without defaults** are uninitialised, not `null`. Adding `public int $n;` to a class that is unserialised or hydrated by reflection throws on first read.
- **Suppression with `@`.** Since 8.0 it no longer hides fatal errors, so a script that "worked" may now stop.
- **Automated type additions from docblocks** trust comments that have been wrong for years. Take types only from code the analyser can prove, or log mismatches in production first.
- **Mixing formatting with behaviour.** Do the coding-style run in one commit and list it in `.git-blame-ignore-revs`.
- **OPcache** with `validate_timestamps=0` serves old code after a deploy until PHP-FPM is reloaded.

## Verify

- Run the new version on one production node with deprecation logging on for a full business cycle, including the month-end jobs, before moving the rest.
- Compare the recorded responses byte for byte after removing timestamps and tokens.
- `composer audit` is clean and `composer check-platform-reqs` passes on the target image.
- The PHPStan baseline has fewer entries than at the last release.

## Rollback

Keep the old PHP-FPM pool installed and switch the web server's upstream back. This stays safe only while the code still runs on both versions, so postpone syntax that requires the new one for a release.

## References

- [PHP migration guides](https://www.php.net/manual/en/appendices.php)
- [Rector levels](https://getrector.com/documentation/levels)
- [PHPStan baseline](https://phpstan.org/user-guide/baseline)
- [PHP supported versions](https://www.php.net/supported-versions.php)
