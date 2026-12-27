#!/usr/bin/env python3
"""Report files with identical content. Read-only: it never deletes, links or writes files.

Candidates are narrowed by size, then by a hash of the first and last 64 KiB, then by a
full SHA-256. Names that already share an inode (hard links) count as one physical file,
because removing one of them frees nothing.

    find_duplicates.py ~/Photos /Volumes/backup --min-size 1M
    find_duplicates.py DIR --json > report.json

Exit status: 0 = scan complete, 1 = some files were skipped or unreadable, 2 = bad usage.
"""
import argparse
import collections
import hashlib
import json
import os
import re
import stat
import sys

EDGE = 64 * 1024
BLOCK = 1024 * 1024
DEFAULT_EXCLUDES = [".git", ".hg", ".svn", ".Trash", "$RECYCLE.BIN", "System Volume Information"]
OPAQUE = (".photoslibrary", ".app", ".musiclibrary", ".sparsebundle", ".backupbundle")
SF_DATALESS = 0x40000000            # macOS: content lives in the cloud, reading downloads it
WIN_RECALL = 0x00001000 | 0x00400000  # Windows: OFFLINE | RECALL_ON_DATA_ACCESS


def parse_size(text):
    m = re.fullmatch(r"(\d+)([KMGT]?)i?B?", text.strip(), re.I)
    if not m:
        raise argparse.ArgumentTypeError(f"not a size: {text!r} (try 4096, 100K, 1M)")
    return int(m.group(1)) * 1024 ** " KMGT".index(m.group(2).upper() or " ")


def human(n):
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if n < 1024 or unit == "TiB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def is_placeholder(st):
    return bool(getattr(st, "st_flags", 0) & SF_DATALESS or getattr(st, "st_file_attributes", 0) & WIN_RECALL)


def signature(st):
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns


def scan(roots, min_size, excludes, one_fs, enter_packages, skipped):
    """Return {size: {(dev, inode): (stat, [paths])}} for regular files."""
    by_size = collections.defaultdict(dict)
    seen_dirs = set()
    for root in roots:
        root = os.path.realpath(root)
        root_dev = os.stat(root).st_dev
        for folder, dirs, files in os.walk(root, onerror=lambda e: skipped.append((e.filename, e.strerror))):
            try:
                st = os.stat(folder)
            except OSError as e:
                skipped.append((folder, e.strerror))
                dirs[:] = []
                continue
            if (st.st_dev, st.st_ino) in seen_dirs or (one_fs and st.st_dev != root_dev):
                dirs[:] = []
                continue
            seen_dirs.add((st.st_dev, st.st_ino))
            dirs[:] = sorted(d for d in dirs if d not in excludes
                             and (enter_packages or not d.lower().endswith(OPAQUE)))
            for name in sorted(files):
                path = os.path.join(folder, name)
                try:
                    st = os.stat(path, follow_symlinks=False)
                except OSError as e:
                    skipped.append((path, e.strerror))
                    continue
                if not stat.S_ISREG(st.st_mode) or st.st_size < min_size:
                    continue
                if is_placeholder(st):
                    skipped.append((path, "cloud placeholder, not downloaded"))
                    continue
                by_size[st.st_size].setdefault((st.st_dev, st.st_ino), (st, []))[1].append(path)
    return by_size


def digest(path, expected, whole):
    """Hash a file, refusing a result if the file is not the one that was scanned."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        if signature(os.fstat(f.fileno())) != signature(expected):
            raise OSError(0, "changed during the scan")
        if whole:
            while block := f.read(BLOCK):
                h.update(block)
        else:
            h.update(f.read(EDGE))
            if expected.st_size > EDGE:
                f.seek(max(EDGE, expected.st_size - EDGE))
                h.update(f.read(EDGE))
        if signature(os.fstat(f.fileno())) != signature(expected):
            raise OSError(0, "changed during the scan")
    return h.hexdigest()


def split(items, whole, skipped):
    groups = collections.defaultdict(list)
    for st, paths in items:
        try:
            groups[digest(paths[0], st, whole)].append((st, paths))
        except OSError as e:
            skipped.append((paths[0], e.strerror or str(e)))
    return {k: v for k, v in groups.items() if len(v) > 1}


def find(by_size, skipped):
    result = []
    for size, inodes in by_size.items():
        if len(inodes) < 2:
            continue
        for likely in split(inodes.values(), False, skipped).values():
            for sha, same in split(likely, True, skipped).items():
                result.append({
                    "sha256": sha, "size": size, "physical_copies": len(same),
                    "max_reclaimable": size * (len(same) - 1),
                    "files": [{"paths": paths, "mtime": st.st_mtime,
                               "links_outside_scan": st.st_nlink - len(paths)} for st, paths in same]})
    return sorted(result, key=lambda g: -g["max_reclaimable"])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("roots", nargs="+", help="directories to scan; symlinks inside them are not followed")
    ap.add_argument("--min-size", type=parse_size, default=1, help="ignore smaller files (default: 1 byte, so empty files are ignored)")
    ap.add_argument("--exclude", action="append", default=[], metavar="NAME", help="directory name to skip, repeatable")
    ap.add_argument("--one-file-system", action="store_true", help="do not cross into other mounts")
    ap.add_argument("--enter-packages", action="store_true", help="also scan inside .app, .photoslibrary and similar bundles")
    ap.add_argument("--json", action="store_true", help="machine-readable report on stdout")
    args = ap.parse_args()
    for root in args.roots:
        if not os.path.isdir(root):
            ap.error(f"not a directory: {root}")

    skipped = []
    by_size = scan(args.roots, args.min_size, set(DEFAULT_EXCLUDES + args.exclude),
                   args.one_file_system, args.enter_packages, skipped)
    groups = find(by_size, skipped)
    total = sum(g["max_reclaimable"] for g in groups)
    if args.json:
        json.dump({"groups": groups, "max_reclaimable": total,
                   "skipped": [{"path": p, "reason": r} for p, r in skipped]}, sys.stdout, indent=1)
        print()
    else:
        for g in groups:
            print(f"{human(g['size'])} x {g['physical_copies']}  sha256:{g['sha256'][:16]}")
            for f in g["files"]:
                for i, path in enumerate(f["paths"]):
                    print(f"  {'=' if i else ' '} {path!r}")
                if f["links_outside_scan"] > 0:
                    print(f"      ({f['links_outside_scan']} more hard link(s) outside the scan)")
        print(f"\n{len(groups)} duplicate groups, at most {human(total)} reclaimable (less if copies are reflinks or snapshotted)")
        for path, reason in skipped:
            print(f"skipped: {path!r}: {reason}", file=sys.stderr)
    sys.exit(1 if skipped else 0)


if __name__ == "__main__":
    main()
