---
name: deliver-hls-and-dash-streams
description: Package encoded renditions as CMAF segments with HLS and DASH manifests and serve them correctly through a CDN. Use when hls.js reports manifestLoadError or bufferStalledError, when Safari plays a stream but Chrome does not, when live playlists look frozen behind a CDN, or when seeking fails across segments. Not for choosing bitrates (encode-adaptive-bitrate-ladders) or sub-3-second latency (build-low-latency-live-streaming).
license: MIT
metadata:
  subcategory: video
  technologies: hls, dash, cmaf, ffmpeg, cdn
  stage: release
  level: senior
  environment: web, cdn
  tools: ffmpeg, curl, hls.js, mediastreamvalidator
  outputs: segments and manifests, cache rules, playback checks
  related: encode-adaptive-bitrate-ladders, build-low-latency-live-streaming, use-webcodecs-and-media-source, configure-cloudflare-cdn-and-waf, choose-video-codecs-and-containers
  version: '1.0'
  provenance: original
---

# Deliver HLS and DASH streams

End state: one set of fragmented MP4 segments serves both protocols, every manifest attribute matches the media, and the CDN caches segments for a long time and live playlists hardly at all.

## Workflow

1. **Start from aligned renditions.** Packaging uses `-c copy`, so it can only cut where keyframes already exist.
2. **Package once.** The DASH muxer can write both manifests over the same segments:

   ```bash
   ffmpeg -i ladder.mkv -map 0:v -map 0:a -c copy -f dash \
     -seg_duration 4 -use_template 1 -use_timeline 1 -hls_playlist 1 \
     -adaptation_sets "id=0,streams=v id=1,streams=a" out/manifest.mpd
   ```

   For HLS only, with a directory per rendition:

   ```bash
   ffmpeg -i ladder.mkv -map 0:v -map 0:a -c copy -f hls \
     -hls_time 4 -hls_playlist_type vod -hls_segment_type fmp4 \
     -hls_flags independent_segments -master_pl_name master.m3u8 \
     -hls_segment_filename 'out/%v/seg_%03d.m4s' \
     -var_stream_map "v:0,agroup:aud,name:720p v:1,agroup:aud,name:480p a:0,agroup:aud,default:yes,language:en,name:audio" \
     'out/%v/index.m3u8'
   ```

3. **Correct the multivariant playlist.** ffmpeg's output is a starting point. `BANDWIDTH` must be the peak segment rate of video plus the largest audio rendition; add `AVERAGE-BANDWIDTH`, `FRAME-RATE` and a readable audio `NAME`. The DASH muxer's `master.m3u8` omits the average.
4. **Set headers at the origin**: `application/vnd.apple.mpegurl` for `.m3u8`, `application/dash+xml` for `.mpd`, `video/mp4` for `.m4s`. Allow cross-origin `GET`, and expose `Content-Length` and `Content-Range` if you use byte ranges.
5. **Split the cache policy.** Segments are immutable under unique names and can be cached for a year. VOD playlists can be cached for minutes. A live playlist must expire in less than half the target duration, and so must its cached 404s.
6. **Upload in dependency order**: init segment, media segments, media playlists, multivariant playlist. Remove old segments only after they have been out of the live window for longer than a playlist plus one segment.

## Pitfalls

- **Only Safari plays an `.m3u8` in a video element on every version you will meet.** Others need hls.js or similar over Media Source Extensions, which makes CORS mandatory. "Works in Safari, not Chrome" is usually a missing CORS header.
- **`EXT-X-TARGETDURATION` is a ceiling.** Any segment that rounds to more than it can stall players.
- **Codec strings copied between rungs.** A 1080p High stream is level 4.0 (`avc1.640028`); advertising the 360p string gives a decoder error only on the switch up.
- **Timeline jumps** (advert insertion, encoder restart) need `EXT-X-DISCONTINUITY` or a new DASH period. Without it the symptom is a stall at the splice or audio drift.
- **Signed URLs on the playlist only** leave segments returning 403. Use signed cookies or sign a path prefix.
- **Encryption** for both ecosystems from one file set requires the `cbcs` scheme. `cenc` segments do not work with FairPlay.

## Verify

- `curl -sI` a playlist and a segment through the CDN. Check content type, `Cache-Control`, `Age` and `Access-Control-Allow-Origin` with an `Origin` header sent.
- For live, fetch the playlist every second: `EXT-X-MEDIA-SEQUENCE` advances once per segment.
- Apple's `mediastreamvalidator` reports no MUST violations.
- Seek to a random point 50 times in hls.js and Safari with an empty cache, and once in a throttled profile that forces every rung.

## References

- [RFC 8216: HTTP Live Streaming](https://www.rfc-editor.org/rfc/rfc8216.html)
- [Apple HLS authoring specification](https://developer.apple.com/documentation/http-live-streaming/hls-authoring-specification-for-apple-devices)
- [FFmpeg formats: hls and dash muxers](https://ffmpeg.org/ffmpeg-formats.html#hls-2)
- [hls.js API documentation](https://github.com/video-dev/hls.js/blob/master/docs/API.md)
