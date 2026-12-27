#!/usr/bin/env python3
"""Report which modules change together, from git history on stdin.

    git log --since=12.months --no-merges --name-only --format=commit:%H | cochange.py --depth 2

Only reads text from stdin. "share" is the fraction of the less-changed module's commits
that also touched the other one: near 1.0 means it rarely changes alone. "lift" compares
that with chance: near 1.0 means the other module is simply touched by most commits.
"""
import argparse
import collections
import itertools
import sys


def commits(lines):
    files = []
    for line in lines:
        line = line.rstrip("\n")
        if line.startswith("commit:"):
            if files:
                yield files
            files = []
        elif line:
            files.append(line)
    if files:
        yield files


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--depth", type=int, default=1, help="path components that name a module (default 1)")
    ap.add_argument("--under", default="", help="only count files under this directory, e.g. src/")
    ap.add_argument("--max-modules", type=int, default=8, help="skip sweeping commits touching more modules (default 8)")
    ap.add_argument("--min-commits", type=int, default=5, help="hide pairs with fewer shared commits (default 5)")
    ap.add_argument("--min-lift", type=float, default=1.5, help="hide pairs explained by a busy module (default 1.5)")
    ap.add_argument("--top", type=int, default=20)
    args = ap.parse_args()
    under = args.under.strip("/") + "/" if args.under.strip("/") else ""

    single, pair, used, skipped = collections.Counter(), collections.Counter(), 0, 0
    for files in commits(sys.stdin):
        modules = set()
        for f in files:
            if not f.startswith(under):
                continue
            parts = f[len(under):].split("/")[:-1]
            if len(parts) >= args.depth:
                modules.add("/".join(parts[:args.depth]))
        if not modules:
            continue
        if len(modules) > args.max_modules:
            skipped += 1
            continue
        used += 1
        single.update(modules)
        pair.update(itertools.combinations(sorted(modules), 2))
    if not used:
        sys.exit("no usable commits on stdin; check --format=commit:%H, --name-only, --depth and --under")

    print(f"{used} commits counted, {skipped} sweeping commits skipped, {len(single)} modules")
    print(f"{'share':>6} {'lift':>6} {'together':>8}  modules (commits each)")
    rows = [(n / min(single[a], single[b]), n, a, b) for (a, b), n in pair.items() 
            if n >= args.min_commits and n * used / (single[a] * single[b]) >= args.min_lift]
    for share, n, a, b in sorted(rows, reverse=True)[:args.top]:
        lift = n * used / (single[a] * single[b])
        print(f"{share:>6.2f} {lift:>6.1f} {n:>8}  {a} ({single[a]})  {b} ({single[b]})")


if __name__ == "__main__":
    main()
