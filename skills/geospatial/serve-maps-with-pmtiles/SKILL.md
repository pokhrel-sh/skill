---
name: serve-maps-with-pmtiles
description: Host vector or raster basemaps as one PMTiles archive on object storage, with working range requests, CORS and caching. Use when you want maps without a tile server, or see "Wrong magic number for PMTiles archive", missing ETag errors, a 200 instead of 206, or surprising request bills. Not for creating tiles; see build-vector-tiles-with-tippecanoe.
license: MIT
metadata:
  subcategory: maps
  technologies: pmtiles, maplibre, s3, cloudflare
  stage: release
  level: mid
  environment: browser, object storage
  tools: pmtiles cli, curl
  outputs: hosted archive, CORS policy, versioned release procedure
  related: build-vector-tiles-with-tippecanoe, build-maplibre-applications, configure-cloudflare-cdn-and-waf, extract-data-from-openstreetmap
  version: '1.0'
  provenance: original
---

# Serve maps with PMTiles

End state: browsers fetch only the byte ranges they need, a new map version cannot mix with an old one, and attribution is visible.

## Decisions

| Situation | Serve |
|---|---|
| Public web map, low to medium traffic | Browser reads the archive directly with the `pmtiles` library |
| High traffic, latency matters, or HTTP/1.1-only storage | A ZXY endpoint at the CDN edge (Worker or Lambda) in front of private storage |
| Native apps or clients without PMTiles support | `pmtiles serve`, which exposes ZXY and TileJSON |
| Data that changes every few minutes | A tile server on the database; an archive is rebuilt as a whole |

## Workflow

1. **Get the archive.** For an OpenStreetMap basemap, cut a region from a remote build without downloading the planet, then host the copy yourself:

   ```bash
   pmtiles extract "$SOURCE_URL" region.pmtiles --bbox=-71.2,42.2,-70.9,42.5 --maxzoom=14
   pmtiles verify region.pmtiles
   pmtiles show region.pmtiles
   ```

2. **Upload under a versioned name**, such as `basemap-2026-05-01.pmtiles`, and point the style at it.
3. **Configure CORS**: allow `GET` and `HEAD`, allow request headers `range` and `if-match`, and expose `etag`.
4. **Register the protocol once** at application start:

   ```javascript
   import {addProtocol} from 'maplibre-gl';
   import {Protocol} from 'pmtiles';
   const protocol = new Protocol();
   addProtocol('pmtiles', protocol.tile);
   // source: {type: 'vector', url: 'pmtiles://https://cdn.example.com/basemap-2026-05-01.pmtiles'}
   ```

5. **Host glyphs and sprites too.** The archive has tiles only, so a style still pointing at another provider breaks when that provider does.

## Pitfalls

- **Overwriting an archive in place corrupts open sessions.** The client caches directory offsets from the old file and then reads wrong bytes from the new one. The library compares ETags to detect this, which works only if CORS exposes the header.
- **A 200 response is the main failure.** Some development servers and proxies ignore `Range` and send the whole file. Python's `http.server` has long been one of them.
- **Compression at the CDN breaks offsets.** Tiles are already compressed; exclude `.pmtiles` from automatic gzip or brotli.
- **CDNs have a maximum cacheable object size.** Archives above it pass through uncached with no error. Check the cache status header on a range request, not on a small file.
- **Every tile is a billed GET.** Storage without egress fees still charges per request, and S3 serves only HTTP/1.1, so a viewport queues behind the browser's six connections per host.
- **`pmtiles extract` needs a clustered source.** Archives from tippecanoe and Planetiler are; for others run `pmtiles cluster` first.
- **Each extra maximum zoom roughly doubles the file**, while MapLibre overzooms vector tiles well. Zoom 14 or 15 is normally the end.
- **Do not hotlink the public Protomaps builds.** URLs rotate, and the data needs OpenStreetMap attribution on the map.

## Verify

```bash
curl -s -D - -o /dev/null -H "Origin: https://www.example.com" -H "Range: bytes=0-6" "$ARCHIVE_URL"
```

Expect `206`, `Content-Range`, `Access-Control-Allow-Origin` and `Access-Control-Expose-Headers` with `ETag`; the seven bytes themselves spell `PMTiles`. Then load the map with an empty cache, count requests for one viewport and multiply by expected sessions for the monthly cost. Finally deploy a second version while a tab is open and pan in it.

## References

- [PMTiles: cloud storage and CORS](https://docs.protomaps.com/pmtiles/cloud-storage)
- [PMTiles: command line](https://docs.protomaps.com/pmtiles/cli)
- [PMTiles version 3 specification](https://github.com/protomaps/PMTiles/blob/main/spec/v3/spec.md)
