---
name: shrink-container-images
description: Reduce container image size by finding which layers and files cost the most, then changing base image, stages and dependencies without breaking the runtime. Use when images are over a gigabyte, pulls or autoscaling are slow, registry storage is expensive, or a scanner reports hundreds of OS packages. Not for build speed; see write-efficient-dockerfiles.
license: MIT
metadata:
  subcategory: containers
  technologies: docker, buildkit
  stage: optimize
  level: mid
  environment: any
  tools: docker buildx, dive
  outputs: size breakdown by layer, smaller image, runtime smoke test
  related: write-efficient-dockerfiles, harden-container-runtime, generate-and-consume-sboms, set-artifact-retention-policies, build-multi-architecture-images
  version: '1.0'
  provenance: original
---

# Shrink container images

End state: the compressed size that nodes actually download is lower by a measured amount, and the image still passes its tests as the production user.

## Discover

Measure compressed bytes per platform, since that is what crosses the network:

```bash
docker buildx imagetools inspect --raw "$IMAGE@$PLATFORM_DIGEST" \
  | jq '[.layers[].size] | {layers: length, compressed_mb: (add/1048576|round)}'
docker history --no-trunc --format '{{.Size}}\t{{.CreatedBy}}' "$IMAGE" | sort -hr | head
```

Get `PLATFORM_DIGEST` from `docker buildx imagetools inspect "$IMAGE"`. Then use `dive "$IMAGE"` to see bytes that are written in one layer and deleted or rewritten in another.

## Workflow

1. **Separate build from runtime.** Compilers, headers, test data and package-manager caches stay in the builder stage. Copy named artefacts, never `/`.
2. **Remove duplicated bytes.** Deleting a file in a later `RUN` does not reduce the image, and `RUN chown -R` or `chmod -R` stores every touched file again. Use `COPY --chown=` and `--chmod=`.
3. **Trim dependencies before swapping bases.** Production-only installs, CPU-only wheels where no GPU is used, and no bundled browsers usually save more than the operating system layer.
4. **Pick the smallest base that still works** using the table.
5. **Order layers for sharing.** Ten services on one common 300 MB base cost a node 300 MB once. Ten individually optimised 150 MB bases cost 1.5 GB.
6. **Consider zstd** last: `--output type=image,name=$IMAGE,push=true,compression=zstd,force-compression=true`. It speeds up decompression, but confirm that every registry and runtime in use can read it.

## Decisions

| Base | Fits | Cost |
|---|---|---|
| `scratch` | Static binaries (`CGO_ENABLED=0`, musl Rust) | You supply CA certificates, `/etc/passwd` and time zone data |
| Distroless | Java, Node, Python or glibc-linked binaries | No shell or package manager; debug with `:debug` tags or ephemeral containers |
| `*-slim` Debian | Native extensions built for glibc | Tens of MB larger, familiar tools |
| Alpine | Small tools with packages in `apk` | musl: a Python package without `musllinux` wheels is compiled from source |

## Pitfalls

- **`docker images` changed meaning.** Fresh installs of Docker Engine 29 use the containerd image store, which keeps compressed and unpacked copies, so numbers rise without the image changing. Compare registry sizes instead.
- **Slim images fail at run time, not at build time.** Typical first errors are `x509: certificate signed by unknown authority`, `unknown time zone`, or a missing `libgomp.so.1` when a rarely used library is first imported.
- **`--squash`-style flattening** destroys layer sharing, so total bytes pulled across a fleet can go up.
- **UPX-packed binaries** are smaller on disk but are unpacked into private memory, so pods stop sharing pages, and malware scanners flag them.
- **Python bytecode and `__pycache__`**: removing it saves megabytes and slows every cold start on a read-only filesystem, because it cannot be written back.

## Verify

- Record compressed MB before and after for each platform, not only the one you built on.
- Run the integration suite against the final image as the production user with `--read-only --tmpfs /tmp`.
- Make one outbound TLS call and format a date in a non-UTC zone inside the container.
- Time a cold pull on a real node: delete the image there and read the duration from the `Pulled` event.
- Add a CI check that fails when compressed size grows past an agreed budget.

## References

- [Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [containerd image store in Docker Engine](https://docs.docker.com/engine/storage/containerd/)
- [Distroless images](https://github.com/GoogleContainerTools/distroless)
