---
name: prevent-path-traversal
description: Keep user-influenced file names and archive entries inside an intended directory using canonical checks, root-scoped APIs and safe extraction. Use when a download endpoint takes a filename, code joins paths with request input, zip or tar uploads are unpacked, "../" appears in logs, or a scanner reports zip slip. Not for validating file contents; see secure-file-uploads.
license: MIT
metadata:
  subcategory: web
  technologies: python, go, nodejs, nginx
  stage: implement
  level: mid
  environment: backend service
  tools: curl, semgrep
  outputs: contained path helper, safe extraction, web server fix, tests
  related: secure-file-uploads, prevent-ssrf, prevent-sql-and-command-injection, write-security-regression-tests, design-security-boundaries-and-sandboxing
  version: '1.0'
  provenance: original
---

# Prevent path traversal

End state: no request, archive or symlink can make the process read, write or delete outside the directory meant for it.

## Discover

- Search for joins of input with a base: `os.path.join`, `path.join`, `filepath.Join`, `new File(base, name)`, `Path.Combine`, `send_file`, template names, locale or theme parameters, log viewers.
- Include writes. Archive extraction and "save as" are worse than reads because they can replace code or configuration.

## Workflow

1. **Remove the filename from the interface** when you can. Accept an ID, authorise it, and look up a path you generated. This also closes the access-control gap that a perfect path check leaves open.
2. **Otherwise resolve, then compare by path component**:

   ```python
   from pathlib import Path

   BASE = Path("/srv/reports").resolve()

   def contained(name: str) -> Path:
       target = (BASE / name).resolve()
       if not target.is_relative_to(BASE) or not target.is_file():
           raise FileNotFoundError(name)
       return target
   ```

3. **Prefer a root-scoped API** if the platform has one, since it closes the gap between check and use. Go 1.24 has `os.OpenRoot`, whose methods refuse escapes through `..` and symlinks. Linux offers `openat2` with `RESOLVE_BENEATH`.
4. **Extract archives defensively**: validate each entry name, reject links and device files, cap entry count, per-file size and total expanded size, and unpack into a new empty directory.
5. **Run the process under an account** that cannot read secrets or write to code, and mount what it serves read-only.

## Decisions

- Names must be human-readable: permit a strict pattern such as `[A-Za-z0-9_-]{1,64}` plus a fixed extension, and still run the containment check.
- Users share the directory with the service and can create links: only the descriptor-based APIs are safe. A resolve-then-open sequence can be raced.

## Pitfalls

- **Joining with an absolute path throws the base away** in Python: `os.path.join("/srv/reports", "/etc/passwd")` is `/etc/passwd`, and `Path("/a") / "/b"` behaves likewise.
- **String prefix checks accept siblings.** `/srv/reports-private` starts with `/srv/reports`. Compare components or include the trailing separator.
- **Python `tarfile`** gained extraction filters in 3.12, and `filter="data"` became the default only in 3.14. Pass it explicitly, and stay on a current patch release because filter bypasses were fixed during 2025.
- **Removing `../` from the string** turns `....//` back into `../`. Reject; do not clean.
- **Decode order.** A framework decodes once, your code decodes again, and `%252e%252e` gets through. Validate the final value passed to the filesystem.
- **Windows** treats backslash as a separator and also honours drive-relative paths, `CON`-style device names and `file.txt:stream`.
- **Nginx alias slip**: `location /static { alias /srv/static/; }` serves `/static../secret` from the parent. Give both sides a trailing slash.

## Verify

- Table-driven test: parent segments, absolute path, encoded and double-encoded separators, NUL byte, backslashes, a sibling directory sharing the prefix, and a symlink pointing outside. All rejected; a nested legitimate file accepted.
- Build a tar containing a parent-relative entry and a symlink entry, extract it with the production function, and check nothing appeared outside the target.
- Request `/static../` against the deployed web server and expect 404.

## References

- [OWASP path traversal](https://owasp.org/www-community/attacks/Path_Traversal)
- [Go os.Root](https://pkg.go.dev/os#Root)
- [Python tarfile extraction filters](https://docs.python.org/3/library/tarfile.html#extraction-filters)
