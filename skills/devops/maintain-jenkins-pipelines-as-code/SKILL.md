---
name: maintain-jenkins-pipelines-as-code
description: Keep Jenkins reproducible with declarative Jenkinsfiles, versioned shared libraries, Configuration as Code and pipeline tests. Use when a pipeline throws NotSerializableException or "Method code too large", secrets leak through Groovy string interpolation, executors are held by input steps, or jobs were configured by hand in the UI.
license: MIT
metadata:
  subcategory: ci
  technologies: jenkins, groovy
  stage: maintain
  level: senior
  environment: jenkins
  tools: jenkins cli, curl
  outputs: Jenkinsfiles, shared library, controller configuration in git
  related: structure-gitlab-ci-pipelines, design-github-actions-workflows, speed-up-ci-pipelines, secure-github-actions
  version: '1.0'
  provenance: original
---

# Maintain Jenkins pipelines as code

End state: a new controller can be rebuilt from Git, every job is a Jenkinsfile, and shared code is versioned and tested outside production.

## Discover

- Export `Manage Jenkins > Configuration as Code > Export` and the plugin list with versions. Differences between that and Git are your undocumented state.
- List freestyle jobs, jobs without SCM, and builds running on the controller. Anything executing on the built-in node can read `$JENKINS_HOME/secrets`; set its executor count to 0.

## Workflow

1. **Go declarative, move logic out.** Keep Groovy to orchestration and put real work in scripts the repository owns. Pipeline Groovy executes on the controller, so a JSON parse of a large file there slows every job.
2. **Version shared libraries.** Load `@Library('ci-lib@v3.2.0') _`. Turn off implicit loading and default-branch versions for production pipelines, because one push to the library's main branch otherwise changes every build at once.
3. **Allocate agents late.** Use `agent none` at the top and an agent per stage. Put `input` in a stage without an agent, or an approval holds an executor all weekend.
4. **Add guards**: `timeout`, `disableConcurrentBuilds(abortPrevious: true)` for branch builds, `buildDiscarder`, and `skipDefaultCheckout()` where stages do not need sources.
5. **Bind credentials narrowly** with `withCredentials`, and write the shell body in single quotes:

   ```groovy
   withCredentials([string(credentialsId: 'npm', variable: 'TOKEN')]) {
     sh 'curl -fsS -H "Authorization: Bearer $TOKEN" "$REGISTRY_URL"'
   }
   ```

   Double quotes make Groovy expand the secret first, which exposes it to `ps` and to shell metacharacters.
6. **Put the controller in Git** using the JCasC YAML, a pinned `plugins.txt` for `jenkins-plugin-cli`, and Job DSL or organisation folders for job creation.

## Pitfalls

- **`java.io.NotSerializableException`** means a live object (a `Matcher`, `JsonSlurper` map or iterator) was in scope when the pipeline paused at a step. Use `readJSON`, null the variable before the next step, or move the code to an `@NonCPS` method.
- **`@NonCPS` methods must not call pipeline steps.** Calling `sh` or `echo` from one gives wrong return values or partial execution rather than a clear error.
- **Stage-level `timeout` includes waiting for the agent**, whereas a pipeline-level `timeout` with a top-level agent starts after allocation. Busy periods therefore fail stage timeouts without any code problem.
- **`Method code too large`** comes from the JVM's 64 KB limit on one `pipeline` block. Move stages into library functions; splitting lines does not help.
- **`when` is evaluated after the agent starts** unless you add `beforeAgent true`, so skipped stages still provision machines.
- **Script approvals accumulate.** Each approved signature widens the sandbox for everyone; code in a global trusted library does not need them.

## Verify

- Lint without running: `curl -fsS -u "$USER:$API_TOKEN" -F "jenkinsfile=<Jenkinsfile" "$JENKINS_URL/pipeline-model-converter/validate"`.
- Unit-test library steps with JenkinsPipelineUnit, and run a canary job against the library's release-candidate tag.
- Restart the controller during a long `sh` step. The build resumes instead of failing.
- Build a throwaway controller from the Git configuration and run one representative job on it.
- Search console logs for a known test credential, both plain and base64-encoded.

## References

- [Pipeline syntax](https://www.jenkins.io/doc/book/pipeline/syntax/)
- [Extending with shared libraries](https://www.jenkins.io/doc/book/pipeline/shared-libraries/)
- [Pipeline best practices](https://www.jenkins.io/doc/book/pipeline/pipeline-best-practices/)
- [Configuration as Code plugin](https://plugins.jenkins.io/configuration-as-code/)
