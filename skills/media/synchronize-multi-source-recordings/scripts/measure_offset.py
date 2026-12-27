#!/usr/bin/env python3
"""Measure the offset and clock drift between two recordings of the same event.

Correlates several windows of the reference against the other file, then fits
offset = intercept + slope * time. Needs ffmpeg on PATH. Reads only; writes nothing
but its report to stdout.

    python3 measure_offset.py CAMERA.mp4 RECORDER.wav --max-offset 120

A positive offset means the event happens later in OTHER than in REF, so OTHER must
be trimmed by that much. "residual_ms" is how far each window sits from the fitted line.
Large residuals mean dropped samples or a false match, not drift.
"""
import argparse
import array
import cmath
import json
import operator
import subprocess
import sys

RATE = 8000
HOP = 80  # 10 ms envelope


def decode(path, start, seconds):
    cmd = ["ffmpeg", "-v", "error", "-nostdin", "-ss", str(start), "-t", str(seconds), "-i", path,
           "-map", "0:a:0", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"]
    run = subprocess.run(cmd, capture_output=True)
    if run.returncode:
        sys.exit(f"ffmpeg failed on {path}: {run.stderr.decode(errors='replace').strip()}")
    pcm = array.array("h")
    pcm.frombytes(run.stdout[: len(run.stdout) // 2 * 2])
    if sys.byteorder == "big":
        pcm.byteswap()
    return pcm


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                          "stream=duration:format=duration", "-of", "json", path], capture_output=True, text=True)
    if out.returncode:
        sys.exit(f"ffprobe failed on {path}: {out.stderr.strip()}")
    info = json.loads(out.stdout)
    if not info.get("streams"):
        sys.exit(f"no audio stream in {path}")
    return float(info["streams"][0].get("duration") or info["format"]["duration"])


def onsets(pcm):
    """Rises in log energy per 10 ms hop: insensitive to gain and microphone distance."""
    energy = []
    for i in range(0, len(pcm) - HOP + 1, HOP):
        block = pcm[i:i + HOP]
        energy.append(cmath.log(1 + sum(map(operator.mul, block, block)) / HOP).real)
    return [max(0.0, b - a) for a, b in zip(energy, energy[1:])]


def fft(x, sign):
    n = len(x)
    j = 0
    x = list(x)
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j |= bit
        if i < j:
            x[i], x[j] = x[j], x[i]
    size = 2
    while size <= n:
        half = size // 2
        tw = [cmath.exp(sign * 2j * cmath.pi * k / size) for k in range(half)]
        for s in range(0, n, size):
            for k in range(half):
                a, b = x[s + k], x[s + k + half] * tw[k]
                x[s + k], x[s + k + half] = a + b, a - b
        size *= 2
    return x


def coarse(ref, other):
    """Best lag of ref inside other, in hops, and the ratio of best to runner-up peak."""
    n = 1
    while n < len(ref) + len(other):
        n *= 2
    mr, mo = sum(ref) / len(ref), sum(other) / len(other)
    a = fft([v - mr for v in ref] + [0] * (n - len(ref)), -1)
    b = fft([v - mo for v in other] + [0] * (n - len(other)), -1)
    corr = [v.real for v in fft([p.conjugate() * q for p, q in zip(a, b)], 1)]
    span = max(1, len(other) - len(ref) + 1)
    best = max(range(span), key=corr.__getitem__)
    rest = max((corr[i] for i in range(span) if abs(i - best) > 20), default=0)
    return best, (corr[best] / rest if rest > 0 else float("inf"))


def refine(ref, other, guess):
    """Sample-accurate lag near guess, and where in ref it was measured. Absolute value tolerates an inverted microphone."""
    size = min(len(ref), 4 * RATE)
    start = max(range(0, len(ref) - size + 1, RATE), key=lambda s: sum(map(abs, ref[s:s + size])))
    piece = ref[start:start + size]
    best = (-1, guess)
    for lag in range(guess - 2 * HOP, guess + 2 * HOP + 1):
        lo = start + lag
        if lo < 0 or lo + size > len(other):
            continue
        best = max(best, (abs(sum(map(operator.mul, piece, other[lo:lo + size]))), lag))
    return best[1], start + size // 2


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ref")
    ap.add_argument("other")
    ap.add_argument("--max-offset", type=float, default=60, help="search range in seconds, each way (default 60)")
    ap.add_argument("--window", type=float, default=20, help="seconds of REF per measurement (default 20)")
    ap.add_argument("--points", type=int, default=5, help="windows spread over the overlap (default 5)")
    ap.add_argument("--min-confidence", type=float, default=1.3, help="ignore windows whose best peak is below this multiple of the next (default 1.3)")
    args = ap.parse_args()

    length = duration(args.ref)
    if length < args.window:
        sys.exit("REF is shorter than --window")
    step = (length - args.window) / max(1, args.points - 1)
    points = []
    for i in range(args.points):
        t = i * step
        begin = max(0.0, t - args.max_offset)
        ref = decode(args.ref, t, args.window)
        other = decode(args.other, begin, t - begin + args.window + args.max_offset)
        if len(other) < len(ref) or not any(ref):
            continue
        lag, confidence = coarse(onsets(ref), onsets(other))
        lag, centre = refine(ref, other, lag * HOP)
        points.append({"ref_time_s": round(t + centre / RATE, 3), "offset_s": round(begin + lag / RATE - t, 5),
                       "confidence": round(min(confidence, 999), 2)})
    good = [p for p in points if p["confidence"] >= args.min_confidence]
    if not good:
        print(json.dumps({"points": points}, indent=2))
        sys.exit("no confident match: widen --max-offset or --window, or the files share no audio")
    n = len(good)
    mt = sum(p["ref_time_s"] for p in good) / n
    mo = sum(p["offset_s"] for p in good) / n
    var = sum((p["ref_time_s"] - mt) ** 2 for p in good)
    slope = sum((p["ref_time_s"] - mt) * (p["offset_s"] - mo) for p in good) / var if var else 0.0
    start = mo - slope * mt
    for p in good:
        p["residual_ms"] = round((p["offset_s"] - start - slope * p["ref_time_s"]) * 1000, 2)
    print(json.dumps({"offset_at_start_s": round(start, 5), "drift_ppm": round(slope * 1e6, 1),
                      "tempo_to_match_ref": round(1 + slope, 8), "windows_used": n, "points": points}, indent=2))


if __name__ == "__main__":
    main()
