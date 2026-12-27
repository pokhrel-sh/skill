---
name: secure-file-uploads
description: Accept user files safely with server-side type checks, generated names, quarantine, scanning, re-encoding and isolated delivery. Use when adding avatars, attachments or document intake, when uploads are served from the application's domain, a presigned URL accepts any size, SVG or HTML files run script, or antivirus "passes" huge archives. Not for chunked or resumable transfer; see implement-resumable-file-uploads.
license: MIT
metadata:
  subcategory: web
  technologies: http, s3, clamav
  stage: implement
  level: mid
  environment: backend service, object storage
  tools: file, clamav
  outputs: upload pipeline, storage policy, download headers, abuse tests
  related: implement-resumable-file-uploads, prevent-path-traversal, design-security-boundaries-and-sandboxing, secure-and-optimize-s3-buckets, handle-image-metadata-and-privacy
  version: '1.0'
  provenance: original
---

# Secure file uploads

End state: an uploaded file is inert until it passes checks, cannot choose its own path or type, and can never execute in your origin or on your servers.

## Workflow

1. **Authorise and size-limit before reading the body.** Set the limit at the proxy as well as in the application, and add per-user quotas for count and total bytes.
2. **Store under a generated key** such as `quarantine/TENANT/UUID`. Keep the original filename as metadata for display only.
3. **Decide type on the server** from an allowlist: extension and detected signature must agree. The `Content-Type` header in the multipart part is written by the client.
4. **Transform where possible.** Decode and re-encode images at a bounded pixel count; that drops metadata and most polyglots. Check dimensions from the header first, since a 50 KB PNG can declare 50,000 by 50,000 pixels.
5. **Scan in an isolated worker with no network**, then move to a clean prefix. Expose a state (`pending`, `clean`, `rejected`) and refuse downloads for anything else.
6. **Serve from a separate registrable domain** with these headers, through short-lived authorised URLs:

   ```text
   Content-Type: image/png              (your detected type, never the client's)
   Content-Disposition: attachment; filename*=UTF-8''report.png
   X-Content-Type-Options: nosniff
   Content-Security-Policy: sandbox; default-src 'none'
   ```

7. **Expire abandoned objects** with a lifecycle rule on the quarantine prefix.

## Decisions

- Direct-to-S3 uploads: use a presigned POST, whose policy can carry a `content-length-range` condition. A presigned PUT has no range condition, so check the size afterwards and delete.
- Inline viewing required: allow it for re-encoded raster images and for PDFs on the separate domain; force download for the rest.
- SVG wanted for logos: rasterise it, or sanitise and serve only through `<img>`, where scripts do not run.
- Office documents: conversion to PDF in a sandbox gives reviewers something safe to open; keep the original for authorised download.

## Pitfalls

- **ClamAV skips what it finds too big and reports it clean.** Files over `MaxFileSize`, or nested past `MaxRecursion`, are not flagged unless `AlertExceedsMax yes` is set; it is off by default. Align those limits with your upload limit.
- **Antivirus misses targeted files.** It lowers risk for recipients; it is not what stops server compromise.
- **Scanning then re-reading by user-controlled key** lets a second upload replace the object in between. Copy a specific version or make the clean prefix writable only by the scanner.
- **Web roots.** A file in a directory with a script handler runs. Object storage removes the problem.
- **ImageMagick and Ghostscript delegates** interpret far more formats than you allow; restrict coders in `policy.xml` or use a narrower decoder.
- **CSV exports of user text** open as formulas in spreadsheets; a leading `=`, `+`, `-` or `@` needs neutralising when you generate them.

## Verify

- Upload the EICAR test string, once plain and once inside an archive larger than the scan limit; neither becomes downloadable.
- Upload HTML renamed to `.png` and an SVG containing script, then open their URLs; the browser downloads or shows nothing.
- Request another tenant's file URL after expiry and while signed in as a different user; both are denied.
- Kill the scanner; uploads stay pending and an alert fires on queue age.

## References

- [OWASP file upload cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
- [S3 POST policy conditions](https://docs.aws.amazon.com/AmazonS3/latest/API/sigv4-HTTPPOSTConstructPolicy.html)
- [ClamAV configuration](https://docs.clamav.net/manual/Usage/Configuration.html)
