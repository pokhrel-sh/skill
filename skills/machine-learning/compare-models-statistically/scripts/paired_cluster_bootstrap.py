#!/usr/bin/env python3
"""Compare two models on the same test rows with a paired bootstrap over clusters.

Input is a CSV with one row per test example: a score for model A, a score for model B
(any per-example number: 0/1 correctness, absolute error, log loss, judge score) and,
optionally, the unit of independence such as a user or document.

    python3 paired_cluster_bootstrap.py scores.csv --a base --b new --cluster user_id

Prints the mean difference B - A, a percentile interval, a sign-flip p-value and the
smallest difference this test set could reliably detect. Reads one file, writes nothing.
"""
import argparse
import collections
import csv
import random
import statistics
import sys


def load(path, col_a, col_b, col_cluster):
    groups = collections.defaultdict(lambda: [0.0, 0])
    total_a = total_b = 0.0
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = [c for c in (col_a, col_b, col_cluster) if c and c not in (reader.fieldnames or [])]
        if missing:
            sys.exit(f"columns not in file: {', '.join(missing)}")
        for i, row in enumerate(reader):
            try:
                a, b = float(row[col_a]), float(row[col_b])
            except ValueError:
                sys.exit(f"non-numeric score on data row {i + 1}; both models need a score for every row")
            if a != a or b != b:
                sys.exit(f"NaN score on data row {i + 1}")
            group = groups[row[col_cluster] if col_cluster else i]
            group[0] += b - a
            group[1] += 1
            total_a += a
            total_b += b
    return list(groups.values()), total_a, total_b


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("--a", required=True, help="column with model A's per-example score")
    ap.add_argument("--b", required=True, help="column with model B's per-example score")
    ap.add_argument("--cluster", help="column naming the unit of independence; default: each row")
    ap.add_argument("--resamples", type=int, default=5000)
    ap.add_argument("--confidence", type=float, default=0.95)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    if args.resamples < 100 or not 0 < args.confidence < 1:
        ap.error("need --resamples >= 100 and 0 < --confidence < 1")

    groups, total_a, total_b = load(args.csv, args.a, args.b, args.cluster)
    k, n = len(groups), sum(g[1] for g in groups)
    if k < 2:
        sys.exit("need at least two clusters")
    observed = sum(g[0] for g in groups) / n
    rng = random.Random(args.seed)

    boot = []
    for _ in range(args.resamples):
        pick = rng.choices(groups, k=k)
        boot.append(sum(g[0] for g in pick) / sum(g[1] for g in pick))
    boot.sort()
    tail = (1 - args.confidence) / 2
    low = boot[int(tail * args.resamples)]
    high = boot[min(args.resamples - 1, int((1 - tail) * args.resamples))]

    # Under the null the two models are exchangeable within a cluster, so its sign is random.
    extreme = sum(
        abs(sum(d if rng.random() < 0.5 else -d for d, _ in groups) / n) >= abs(observed) - 1e-12
        for _ in range(args.resamples)
    )
    norm = statistics.NormalDist()
    detectable = (norm.inv_cdf(1 - tail) + norm.inv_cdf(0.8)) * statistics.stdev(boot)

    print(f"rows {n}  clusters {k}")
    print(f"mean A {total_a / n:.5f}  mean B {total_b / n:.5f}")
    print(f"difference B-A {observed:+.5f}  {args.confidence:.0%} interval [{low:+.5f}, {high:+.5f}]")
    print(f"sign-flip p-value {(extreme + 1) / (args.resamples + 1):.4f}")
    print(f"detectable difference at 80% power {detectable:.5f}")
    if k < 30:
        print("warning: fewer than 30 clusters, so the interval is probably too narrow")


if __name__ == "__main__":
    main()
