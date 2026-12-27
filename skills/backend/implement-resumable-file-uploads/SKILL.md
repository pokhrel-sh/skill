---
name: implement-resumable-file-uploads
description: Let large uploads survive dropped connections and page reloads using S3 multipart with presigned parts, or the tus protocol. Use when uploads fail at 90% and restart from zero, when parts complete but the final object is missing, when the browser cannot read ETag, or when incomplete parts run up storage cost. Not for validating untrusted content; see secure-file-uploads.
license: MIT
metadata:
  subcategory: capabilities
  technologies: s3, tus, javascript
  stage: implement
  level: mid
  environment: browser, backend service
  tools: aws cli
  outputs: upload session api, client resume logic, bucket lifecycle and cors rules
  related: secure-file-uploads, process-large-files-in-streams, design-object-storage-keys-and-lifecycles, secure-and-optimize-s3-buckets
  version: '1.0'
  provenance: original
---

# Implement resumable file uploads

End state: after any interruption the client asks the server what it holds and sends only the rest, and a file becomes visible once, after its size and checksum are confirmed.

## Decisions

| Option | Choose when |
|---|---|
| S3 multipart with presigned part URLs | Storage is S3-compatible and app servers should not carry the bytes |
| tus 1.0 with an existing server and client | You need one protocol across web and mobile, or storage is not S3 |
| IETF resumable uploads (104 responses, `Upload-Offset`) | Watching or prototyping: still an Internet-Draft in late 2026, with changes between drafts |

Under roughly 100 MB on decent networks, a single PUT with retry is simpler.

## Workflow

For S3 multipart:

1. **Create a session row first**: owner, expected size, content type, client checksum, state `uploading`, object key, upload ID. Authorise every later call against it, and generate the key yourself.
2. **Choose the part size** as `max(8 MiB, ceil(size / 10000))`, rounded up. Parts must be 5 MiB to 5 GiB except the last, with at most 10,000. A fixed 5 MiB part silently caps files at about 48 GiB.
3. **Presign parts in small batches** on demand. URLs signed with temporary role credentials die with those credentials, whatever expiry was requested.
4. **Upload three to five parts in parallel**, retrying each with backoff. Uploading the same part number again replaces it, so retries are safe.
5. **Resume from the server's truth.** Call `ListParts` and skip what is there. It returns up to 1,000 parts per page, so follow the marker. In the browser, keep the session ID keyed by name, size and `lastModified`, and re-check a completed part's checksum because the user may have edited the file.
6. **Complete, then confirm** with `HeadObject`: compare size and checksum before marking the session `ready`. Make completion idempotent for clients that retry it.
7. **Add the two bucket rules people forget**:

   ```json
   {
     "Rules": [{
       "ID": "abort-stale-uploads",
       "Status": "Enabled",
       "Filter": {},
       "AbortIncompleteMultipartUpload": {"DaysAfterInitiation": 7}
     }]
   }
   ```

   and `ExposeHeaders: ["ETag"]` in CORS, without which browser code sees a successful PUT with a null ETag and cannot complete.

### With tus instead

`POST` creates the upload, `HEAD` returns `Upload-Offset`, and `PATCH` appends from exactly that offset. A mismatch returns `409`; the client must issue `HEAD` again rather than guess. Lock each upload on the server, because a reconnecting client often overlaps its own half-dead request.

## Pitfalls

- **`CompleteMultipartUpload` can return HTTP 200 with an error in the body.** SDKs handle this; hand-written clients must parse it.
- **A multipart ETag is not the file's MD5.** For end-to-end checks request a full-object CRC such as CRC64NVME; SHA-256 is available for multipart only as a composite of part checksums.
- **Abandoned parts are billed and do not show in object listings.** Find them with `aws s3api list-multipart-uploads --bucket "$BUCKET"`.
- **Proxies defeat resumption.** nginx buffers the whole request by default, so progress reported to the client is progress to the proxy. Set `proxy_request_buffering off` on tus routes, and check `client_max_body_size`.
- **Finishing the upload is not approval.** Keep the object in a quarantine prefix until scanning and type checks pass.

## Verify

- Throttle the network, kill the tab at about 60%, reopen it and resume. Bytes re-sent stay within the parts that were in flight.
- Upload a file needing more than 1,000 parts and resume near the end; this exercises pagination.
- Compare the downloaded object's checksum with the original.
- Start and abandon an upload in staging, then confirm that the lifecycle rule removes it.

## References

- [S3 multipart upload limits](https://docs.aws.amazon.com/AmazonS3/latest/userguide/qfacts.html)
- [S3 object integrity on upload](https://docs.aws.amazon.com/AmazonS3/latest/userguide/checking-object-integrity-upload.html)
- [tus resumable upload protocol](https://tus.io/protocols/resumable-upload)
- [IETF resumable uploads draft](https://datatracker.ietf.org/doc/draft-ietf-httpbis-resumable-upload/)
