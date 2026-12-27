---
name: manage-maven-dependency-convergence
description: Resolve Maven version conflicts deliberately and stop them from returning with enforcer rules. Use when a build compiles but fails at run time with NoSuchMethodError, NoClassDefFoundError or AbstractMethodError, when dependencyConvergence or requireUpperBoundDeps fails, or when overriding a BOM version has no effect. Not for build speed; see manage-gradle-build-performance.
license: MIT
metadata:
  subcategory: jvm
  technologies: maven, java
  stage: maintain
  level: mid
  environment: any
  tools: mvn, maven-enforcer-plugin
  outputs: corrected dependencyManagement, enforcer configuration, conflict notes
  related: resolve-dependency-version-conflicts, manage-gradle-build-performance, upgrade-major-dependency-versions, triage-dependency-vulnerabilities
  version: '1.0'
  provenance: original
---

# Manage Maven dependency convergence

End state: each conflicting library has one version chosen in `dependencyManagement` with a reason, and the build fails if a new conflict appears.

## How Maven decides

This describes Maven 3. Check yours with `mvn --version`, and read the release notes if it reports 4.x.

- **Nearest wins, not newest.** The version at the shallowest depth is used; at equal depth, the first declared. Adding an unrelated direct dependency can therefore *downgrade* a transitive one.
- **`dependencyManagement` beats depth** for transitives. A version written on a direct dependency beats management.
- **Among imported BOMs the first declared wins**, and explicit entries in your own `dependencyManagement` beat all imports.
- **Management does not travel.** Consumers of your library ignore yours, so a convergent library build does not make their application convergent.

## Workflow

1. **Find which jar supplied the class.** Start the application with `-Xlog:class+load` (JDK 9+) or `-verbose:class` and grep the class named in the error. This also exposes shaded copies that the dependency tree cannot show.
2. **See the losers.**

   ```bash
   mvn dependency:tree -Dverbose -Dincludes=com.fasterxml.jackson.core
   mvn help:effective-pom -Dverbose -Doutput=effective.xml
   ```

   Verbose output needs maven-dependency-plugin 3.2 or newer. Entries marked "omitted for conflict" are the versions that lost. The verbose effective POM annotates which file each managed version came from.
3. **Choose the version.** Take the highest that all requesters support; check major-version boundaries in their release notes. Libraries released together, such as Jackson, Netty and gRPC, must move as a set through their BOM.
4. **Pin in `dependencyManagement`** in the root POM. Prefer this to `<exclusions>`: an exclusion must be repeated on every path and fails silently when a new path appears.
5. **Enforce.**

   ```xml
   <plugin>
     <groupId>org.apache.maven.plugins</groupId>
     <artifactId>maven-enforcer-plugin</artifactId>
     <executions>
       <execution>
         <id>dependency-rules</id>
         <goals><goal>enforce</goal></goals>
         <configuration>
           <rules>
             <requireUpperBoundDeps/>
             <banDuplicatePomDependencyVersions/>
           </rules>
         </configuration>
       </execution>
     </executions>
   </plugin>
   ```

## Decisions

| Rule | Fails when | Use for |
|---|---|---|
| `requireUpperBoundDeps` | The resolved version is lower than one some dependency asked for | Default for applications; finds the dangerous downgrades |
| `dependencyConvergence` | Any two paths request different versions | Libraries and platforms you control; noisy with large trees |

`dependencyConvergence` skips `provided` and `test` scopes by default, so a conflict that only breaks tests remains invisible.

## Pitfalls

- **Overriding a version property works only with a parent POM.** `<jackson-bom.version>` does nothing when Spring Boot is brought in as an imported BOM. Declare the managed dependency before the import.
- **Relocated coordinates never conflict.** `javax.*` and `jakarta.*` artifacts, or a library that changed its groupId, sit together on the classpath. `banDuplicateClasses` from the MojoHaus extra-enforcer-rules detects the overlap.
- **`mvn dependency:tree` in one module of a reactor** may resolve siblings from a stale local repository. Run from the root with `-pl MODULE -am`.
- **Version ranges** make resolution depend on what was published today. Replace them with fixed versions.
- **Test scope can leak upward**: the nearest declaration also decides the scope, so a direct `test` dependency removes a library that production code needs transitively.

## Verify

- `mvn -U clean verify` passes with the rules active, from an empty local repository in CI.
- Remove one pin locally. The enforcer fails, which shows the rule covers it.
- Start the packaged application and exercise the call that failed. A linkage error appears only when that line runs, so a green compile is no evidence.
- `mvn dependency:tree` output is compared before and after; only the intended artifacts changed.

## References

- [Maven dependency mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Enforcer: requireUpperBoundDeps](https://maven.apache.org/enforcer/enforcer-rules/requireUpperBoundDeps.html)
- [Enforcer: dependencyConvergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html)
