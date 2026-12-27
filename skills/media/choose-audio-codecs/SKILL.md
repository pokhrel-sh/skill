---
name: choose-audio-codecs
description: Pick an audio codec, bitrate, sample rate and container for speech, music, archival, low-latency or transcription use, and handle encoder delay correctly. Use when loops have a gap or click, when joined segments drift, when a file plays in Chrome but not on older Apple devices, or when deciding between Opus, AAC, MP3, FLAC and WAV.
license: MIT
metadata:
  subcategory: audio
  technologies: opus, aac, mp3, flac, ffmpeg
  stage: design
  level: mid
  environment: any
  tools: ffmpeg, ffprobe
  outputs: codec decision, encode settings, gapless check
  related: choose-video-codecs-and-containers, normalize-audio-loudness, build-realtime-audio-processing, establish-webrtc-connections
  version: '1.0'
  provenance: original
---

# Choose audio codecs

Keep one lossless master, and derive every delivery file from it. The decision below is about the derived files.

## Decisions

| Need | Choose | Start at |
|---|---|---|
| Interactive voice | Opus | 24 to 32 kbps mono, 20 ms frames, in-band FEC on |
| Spoken-word download, any device | AAC-LC in M4A, or MP3 for old feeds | 64 to 96 kbps mono |
| Music streaming | Opus or AAC-LC | 128 to 160 kbps Opus, 192 to 256 kbps AAC |
| Speech recognition input | FLAC or PCM, 16 kHz mono | Lossless |
| Archive and editing | FLAC, or WAV for tools that need it | 24-bit |
| Game effects, seamless loops | PCM or an engine codec | |

Rules that settle close calls:

- **Opus runs at 48 kHz internally.** Feed it 44.1 kHz and the encoder's output is 48 kHz. Plan the resampling, and do not compare sample counts with the source.
- **AAC through ffmpeg's native `aac`** is adequate from about 128 kbps stereo. Below that, use a better encoder (`aac_at` on macOS, or `libfdk_aac` where its licence permits), or change to Opus.
- **In ffmpeg pick `libopus`, not `opus`.** The native one is marked experimental and refuses to run without `-strict -2`.
- **Telephony** is 8 kHz G.711 at the edge. Transcoding it to a wideband codec keeps the quality but cannot add the missing band.

## Workflow

1. List the oldest clients to support and test a real file on each. Container matters as much as codec: Opus in WebM, Ogg and MP4 have different support histories on Apple platforms.
2. Encode three difficult samples (applause, solo speech with sibilants, castanets or hi-hat) at two bitrates and run a blind ABX, not a spectrum comparison. A spectrum cut at 16 kHz is expected and not evidence of audible damage.
3. Fix channel layout first. Mono speech stored as stereo wastes bits, and a stereo pair with one inverted channel vanishes when summed.
4. Record encoder name, version and settings beside the master, so a re-encode is possible.

## Encoder delay

Lossy encoders prepend samples: ffmpeg reports `initial_padding` of 1024 for native AAC, 2112 for Apple's AAC and 312 for Opus. MP4, Ogg and WebM carry metadata to trim it. Raw ADTS `.aac` has nowhere to put it, so the priming and tail padding play as silence.

- Loops and gapless albums: use a container with trim metadata, and check the player honours it. Web Audio's `loopStart` and `loopEnd` are the fallback.
- Splitting for streaming: cut the encoded stream, never encode each segment separately. Per-segment encoding inserts priming at every join, heard as a periodic tick.

## Pitfalls

- **Transcoding lossy to lossy** accumulates damage even at a higher bitrate. If only an MP3 exists, copy the stream instead of converting.
- **VBR files with wrong durations**: an MP3 without a Xing header makes players guess from the first frames, so seeking lands in the wrong place.
- **Lossy files for ASR training or forensic use** alter the features. Capture lossless there.

## Verify

- Lossless copies: `ffmpeg -i "$F" -map 0:a -c:a pcm_s24le -f md5 -` gives the same hash for the master and the FLAC.
- Decode the delivery file and count samples. They equal the source count, or differ only by the resampling ratio.
- Loop the file for a minute and look for a dip at the seam in a waveform view.
- Total storage and egress at the chosen rate match your estimate for real durations.

## References

- [RFC 6716: Opus codec](https://www.rfc-editor.org/rfc/rfc6716.html)
- [MDN: web audio codec guide](https://developer.mozilla.org/en-US/docs/Web/Media/Guides/Formats/Audio_codecs)
- [FFmpeg wiki: AAC encoding](https://trac.ffmpeg.org/wiki/Encode/AAC)
