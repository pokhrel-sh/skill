---
name: build-multi-architecture-images
description: Build and publish one image tag that runs natively on amd64 and arm64, using cross-compilation or native runners rather than slow emulation. Use when a container fails with "exec format error" or "no matching manifest for linux/arm64", QEMU builds take an hour, or a registry lists an unknown/unknown platform.
license: MIT
metadata:
  subcategory: containers
  technologies: docker, buildkit
  stage: implement
  level: mid
  environment: ci
  tools: docker buildx
  outputs: multi-platform image index, CI build matrix
  related: write-efficient-dockerfiles, shrink-container-images, speed-up-ci-pipelines, sign-artifacts-with-sigstore, debug-crashing-containers
  version: '1.0'
  provenance: original
---

# Build multi-architecture images

End state: one tag points to an index with a native manifest for each platform, each tested on its own architecture, built without emulating a compiler.

## Decisions

| Situation | Approach |
|---|---|
| Go, Rust, or Java and JS without native modules | Cross-compile on the build platform |
| C or C++ extensions, Python wheels from source | Native runners per architecture, merged by digest |
| Only a few cheap `RUN` lines in the final stage | QEMU is acceptable |
| No consumer on the second architecture | Do not build it; you would ship something nobody tests |

## Workflow

1. **Cross-compile where the toolchain allows.** Pin the builder stage to the machine doing the build:

   ```dockerfile
   # syntax=docker/dockerfile:1
   FROM --platform=$BUILDPLATFORM golang:1.26 AS build
   ARG TARGETOS TARGETARCH
   WORKDIR /src
   COPY . .
   RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH go build -o /out/app ./cmd/app

   FROM gcr.io/distroless/static-debian12:nonroot
   COPY --from=build /out/app /app
   ENTRYPOINT ["/app"]
   ```

   The final stage has no `RUN`, so nothing is emulated.
2. **Otherwise split by native runner.** Each job builds one platform and pushes by digest with `--output type=image,name=$REPO,push-by-digest=true,name-canonical=true,push=true`, then uploads the digest as an artifact.
3. **Merge once** in a final job: `docker buildx imagetools create -t "$REPO:$TAG" "$REPO@$DIGEST_AMD64" "$REPO@$DIGEST_ARM64"`.
4. **Give each platform its own cache scope or ref.** Sharing one makes the last job to finish overwrite the others.
5. **Sign the index digest after the merge.** Signatures made on per-platform digests do not cover the index that users pull.
6. **Schedule deliberately.** In a mixed cluster, workloads whose images are still single-architecture need a `kubernetes.io/arch` node selector.

## Pitfalls

- **`unknown/unknown` is not a broken platform.** It is the attestation manifest that Buildx attaches by default. If an old registry or tool rejects it, build with `--provenance=false`; otherwise leave it, as it carries provenance.
- **Retagging loses platforms.** `docker pull`, `tag` and `push` on the classic image store sends only the local platform. Copy with `imagetools create` or a registry tool such as `crane cp`.
- **`exec format error` at start** may also mean a script with no shebang line. Check `docker image inspect --format '{{.Architecture}}' IMAGE` before rebuilding.
- **Hard-coded downloads.** A `curl .../tool-linux-amd64` line builds without error on arm64 and fails only when the tool is run. Map `TARGETARCH` to the vendor's name (`amd64` to `x86_64`, `arm64` to `aarch64`).
- **Copying `node_modules` or a virtualenv from a `$BUILDPLATFORM` stage** ships native modules for the wrong CPU, seen as `invalid ELF header`.
- **Emulated crashes are not evidence.** Segfaults and illegal instructions under QEMU often disappear on real hardware, so retest natively before changing code.
- **A digest pinned to one platform** (`image@sha256:...` copied from an inspect of a single manifest) forces that architecture everywhere. Pin the index digest.

## Verify

- `docker buildx imagetools inspect "$REPO:$TAG"` lists every intended platform.
- Run the smoke test on real hardware for each, and check `uname -m` inside the container.
- `file` on the main binary and on every `.so` or `.node` file reports the expected machine type.
- Compare build time per platform. A leg several times slower than the other is still being emulated.

## References

- [Multi-platform builds](https://docs.docker.com/build/building/multi-platform/)
- [Multi-platform images with GitHub Actions](https://docs.docker.com/build/ci/github-actions/multi-platform/)
- [Buildx imagetools create](https://docs.docker.com/reference/cli/docker/buildx/imagetools/create/)
