---
name: harden-container-runtime
description: Lock down how containers run with non-root users, dropped capabilities, seccomp, read-only filesystems and user namespaces, without breaking the application. Use when a pod runs as root or privileged, Pod Security admission rejects a workload, "container has runAsNonRoot and image has non-numeric user" appears, or docker.sock is mounted. Not for running hostile code; see design-security-boundaries-and-sandboxing.
license: MIT
metadata:
  subcategory: infrastructure
  technologies: kubernetes, docker, containerd
  stage: implement
  level: mid
  environment: kubernetes, linux
  tools: kubectl, docker
  outputs: hardened security context, namespace admission labels, exception list
  related: design-security-boundaries-and-sandboxing, manage-kubernetes-rbac-and-pod-security, shrink-container-images, harden-linux-servers, debug-crashing-containers
  version: '1.0'
  provenance: original
---

# Harden the container runtime

End state: a process that is taken over inside a container has no root, no extra capabilities, nowhere to write tools, and no handle on the host.

## Discover

- List the worst first: `privileged: true`, `hostPID`, `hostNetwork`, `hostPath` mounts, and any mount of `docker.sock` or the containerd socket. A runtime socket is root on the node, whatever else you set.
- See what enforcement would reject without changing anything:

  ```bash
  kubectl label --dry-run=server --overwrite ns --all \
    pod-security.kubernetes.io/enforce=restricted
  ```

## Workflow

1. **Fix the image first.** Create a user with a numeric ID and use it in `USER 10001`. The kubelet cannot prove that a named user is non-root, which causes the "non-numeric user" failure.
2. **Apply a complete security context**:

   ```yaml
   spec:
     automountServiceAccountToken: false
     securityContext:
       runAsNonRoot: true
       runAsUser: 10001
       fsGroup: 10001
       seccompProfile: {type: RuntimeDefault}
     containers:
       - name: app
         image: registry.example.com/app@sha256:DIGEST
         securityContext:
           allowPrivilegeEscalation: false
           readOnlyRootFilesystem: true
           capabilities: {drop: ["ALL"]}
         volumeMounts:
           - {name: tmp, mountPath: /tmp}
     volumes:
       - {name: tmp, emptyDir: {sizeLimit: 256Mi}}
   ```

3. **Find what it writes** before enabling the read-only root: run it, then `docker diff CONTAINER` lists changed paths. Mount each one deliberately.
4. **Add back single capabilities only on evidence.** Binding ports below 1024 usually needs none; listen on 8080 and map the service port.
5. **Turn on user namespaces** with `hostUsers: false`, stable since Kubernetes 1.36. Container root then maps to an unprivileged host ID, which helps workloads that truly need to be root inside.
6. **Enforce per namespace**: `warn` and `audit` at `restricted`, fix, then `enforce`. Keep exceptions in a dedicated namespace.

## Decisions

- Node agent (CNI, CSI, log collector) needs host access: isolate it in its own namespace at the `privileged` level, pin by digest, and restrict who may create pods there.
- Build jobs want a Docker daemon: use a rootless or daemonless builder rather than Docker-in-Docker with `--privileged`.
- Vendor image insists on root: try `hostUsers: false` before granting the exception.

## Pitfalls

- **Kubernetes does not apply seccomp by default.** Pods run `Unconfined` unless they ask for `RuntimeDefault` or the kubelet sets `seccompDefault: true`. Plain Docker does apply its profile, so local tests mislead.
- **`--privileged` disables seccomp and AppArmor and exposes devices**; other settings beside it are decoration.
- **The `restricted` level does not require a read-only root filesystem.** Check that separately.
- **`fsGroup` on a large volume** recursively changes ownership at every mount and looks like a hung pod. Set `fsGroupChangePolicy: OnRootMismatch`.
- **User namespaces need idmapped-mount support** in the kernel and each volume's filesystem; NFS volumes are the common blocker.
- **Docker-published ports bypass ufw** on Linux hosts. Bind to `127.0.0.1:8080:8080` when a local proxy is in front.

## Verify

- In the running container: `id` shows a non-zero UID, `grep -E 'CapEff|Seccomp|NoNewPrivs' /proc/1/status` shows zero capabilities, mode 2 and 1.
- `touch /usr/bin/x` fails; the health check and a graceful shutdown still work.
- Submitting a privileged pod to the namespace is rejected by admission.

## References

- [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/)
- [Kubernetes seccomp tutorial](https://kubernetes.io/docs/tutorials/security/seccomp/)
- [Kubernetes user namespaces](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/)
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final)
