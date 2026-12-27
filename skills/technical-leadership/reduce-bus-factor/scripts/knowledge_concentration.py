#!/usr/bin/env python3
"""Report how concentrated recent commit knowledge is, per directory of a git repository.

Read-only. Counts commits per author for files that still exist, so deleted code is
ignored. A high share is a prompt to ask people, not proof that nobody else knows the code.
"""
import argparse
import collections
import subprocess
import time


def git(repo, *args):
    cmd = ["git", "-C", repo, "-c", "core.quotepath=off", *args]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit(f"git failed: {r.stderr.strip()}")
    return r.stdout


def area(path, depth):
    parts = path.split("/")[:-1][:depth]
    return "/".join(parts) or "(root)"


def authors_for(counts, share):
    """Smallest number of authors who together made `share` of the commits."""
    total, running = sum(counts.values()), 0
    for n, (_, c) in enumerate(counts.most_common(), 1):
        running += c
        if running >= share * total:
            return n
    return len(counts)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", nargs="?", default=".", help="path inside the repository (default: .)")
    ap.add_argument("--months", type=int, default=12, help="history window (default: 12)")
    ap.add_argument("--depth", type=int, default=2, help="directory levels to group by (default: 2)")
    ap.add_argument("--max-files", type=int, default=50, help="ignore commits touching more files (default: 50)")
    ap.add_argument("--min-commits", type=int, default=5, help="hide quieter directories (default: 5)")
    ap.add_argument("--inactive-days", type=int, default=60, help="flag a top author silent this long (default: 60)")
    args = ap.parse_args()

    repo = git(args.repo, "rev-parse", "--show-toplevel").strip()
    alive = set(git(repo, "ls-files", "-z").split("\0"))
    log = git(repo, "log", f"--since={args.months} months ago", "--no-merges", "--no-renames",
              "--name-only", "--format=%x01%aN%x02%at")
    per_area, last_seen, skipped = collections.defaultdict(collections.Counter), {}, 0
    for record in log.split("\x01")[1:]:
        head, *files = record.split("\n")
        author, stamp = head.split("\x02")
        last_seen[author] = max(last_seen.get(author, 0), int(stamp))
        files = [f for f in files if f]
        if len(files) > args.max_files:
            skipped += 1
            continue
        for a in {area(f, args.depth) for f in files if f in alive}:
            per_area[a][author] += 1

    rows = []
    for a, counts in per_area.items():
        total = sum(counts.values())
        if total < args.min_commits:
            continue
        top, n = counts.most_common(1)[0]
        idle = int((time.time() - last_seen[top]) // 86400)
        flag = f"top author idle {idle}d" if idle >= args.inactive_days else ""
        rows.append((authors_for(counts, 0.8), -n / total, a, total, len(counts), top, flag))
    print(f"{'for80%':>6} {'top%':>5} {'commits':>7} {'authors':>7}  directory  [top author]  flag")
    for k, share, a, total, people, top, flag in sorted(rows):
        print(f"{k:>6} {-share:>5.0%} {total:>7} {people:>7}  {a}  [{top}]  {flag}".rstrip())
    print(f"{len(rows)} directories; {skipped} bulk commits ignored")


if __name__ == "__main__":
    main()
