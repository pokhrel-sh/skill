#!/usr/bin/env python3
"""WCAG contrast for every foreground/background pair in a palette.

    contrast_matrix.py --fg text=#1b1d21 muted=#9ca3af --bg page=#ffffff raised=#f3f4f6
    contrast_matrix.py --fg border=#d1d5db --bg page=#ffffff --min 3 --suggest

Colours are #rgb, #rrggbb or #rrggbbaa. A translucent foreground is composited over each
background before measuring. Ratios are compared unrounded, as WCAG requires, so 4.499
fails 4.5. --suggest prints the nearest OKLCH lightness that passes with hue kept.
Exit status is 1 if any pair fails.
"""
import argparse
import math
import re
import sys


def parse(text):
    name, _, value = text.rpartition("=")
    h = value.lstrip("#")
    if len(h) in (3, 4):
        h = "".join(c * 2 for c in h)
    if not re.fullmatch(r"[0-9a-fA-F]{6}([0-9a-fA-F]{2})?", h):
        raise argparse.ArgumentTypeError(f"not a hex colour: {text}")
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return name or value, rgb, int(h[6:8], 16) / 255 if len(h) == 8 else 1.0


def linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def encode(c):
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def contrast(a, b):
    la, lb = (sum(w * linear(c) for w, c in zip((0.2126, 0.7152, 0.0722), rgb)) for rgb in (a, b))
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def over(fg, alpha, bg):
    return [f * alpha + b * (1 - alpha) for f, b in zip(fg, bg)]


def cbrt(x):
    return math.copysign(abs(x) ** (1 / 3), x)


def to_oklab(rgb):
    r, g, b = map(linear, rgb)
    l = cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m = cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s = cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def from_oklab(L, a, b):
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s]


def at_lightness(L, a, b):
    """sRGB (rounded to 8 bits) at this lightness, reducing chroma only until it fits the gamut."""
    for step in range(101):
        k = 1 - step / 100
        lin = from_oklab(L, a * k, b * k)
        if all(-1e-4 <= c <= 1.0001 for c in lin):
            break
    return [round(255 * encode(min(1, max(0, c)))) / 255 for c in lin]


def suggest(fg, bg, minimum):
    L, a, b = to_oklab(fg)
    for i in range(1, 1001):
        for candidate in (L - i / 1000, L + i / 1000):
            if 0 <= candidate <= 1:
                rgb = at_lightness(candidate, a, b)
                if contrast(rgb, bg) >= minimum:
                    return "#" + "".join(f"{round(c * 255):02x}" for c in rgb)
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fg", nargs="+", type=parse, required=True, metavar="NAME=HEX")
    ap.add_argument("--bg", nargs="+", type=parse, required=True, metavar="NAME=HEX")
    ap.add_argument("--min", type=float, default=4.5, help="required ratio: 4.5 text, 3 large text and UI parts (default 4.5)")
    ap.add_argument("--suggest", action="store_true", help="print a passing replacement for each failure")
    args = ap.parse_args()
    if any(alpha < 1 for _, _, alpha in args.bg):
        ap.error("backgrounds must be opaque; composite them first")
    failed = False
    for fname, frgb, alpha in args.fg:
        for bname, brgb, _ in args.bg:
            ratio = contrast(over(frgb, alpha, brgb), brgb)
            ok = ratio >= args.min
            failed |= not ok
            # Truncate, never round up, so a printed 4.50 always means a pass.
            line = f"{'pass' if ok else 'FAIL'}  {math.floor(ratio * 100) / 100:5.2f}  {fname} on {bname}"
            if not ok and args.suggest:
                line += f"  -> {suggest(over(frgb, alpha, brgb), brgb, args.min) or 'no passing lightness'}"
            print(line)
    sys.exit(failed)


if __name__ == "__main__":
    main()
