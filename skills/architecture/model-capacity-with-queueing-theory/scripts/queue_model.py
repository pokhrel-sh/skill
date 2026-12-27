#!/usr/bin/env python3
"""Estimate queueing delay for a pool of identical workers.

Exact Erlang C for Poisson arrivals and exponential service (M/M/c). Other variability is
scaled with the Allen-Cunneen factor (Ca2 + Cs2) / 2, which is an approximation.

    queue_model.py --rate 180 --service-ms 40 --servers 8,9,10,12
    queue_model.py --rate 180 --service-ms 40 --cs2 4 --p99-wait-ms 50
"""
import argparse
import math


def erlang_c(servers, load):
    """Probability an arrival waits. Built from the Erlang B recursion, so it cannot overflow."""
    b = 1.0
    for k in range(1, servers + 1):
        b = load * b / (k + load * b)
    return b / (1 - (load / servers) * (1 - b))


def model(rate, service_s, servers, ca2, cs2):
    load = rate * service_s
    if load >= servers:
        return None
    p_wait = erlang_c(servers, load)
    scale = (ca2 + cs2) / 2
    drain = servers / service_s - rate

    def quantile(q):
        return 0.0 if p_wait <= 1 - q else math.log(p_wait / (1 - q)) / drain * scale

    return load / servers, p_wait, p_wait / drain * scale, quantile(0.95), quantile(0.99)


def positive(text):
    value = float(text)
    if not value > 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return value


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rate", type=positive, required=True, help="arrivals per second, all workers together")
    ap.add_argument("--service-ms", type=positive, required=True, help="mean time a request holds a worker, excluding queueing")
    ap.add_argument("--servers", help="comma-separated worker counts to compare")
    ap.add_argument("--p99-wait-ms", type=positive, help="find the fewest workers whose p99 wait is at most this")
    ap.add_argument("--ca2", type=float, default=1.0, help="squared coefficient of variation of inter-arrival times (default 1)")
    ap.add_argument("--cs2", type=float, default=1.0, help="squared coefficient of variation of service time (default 1)")
    args = ap.parse_args()
    if not args.servers and not args.p99_wait_ms:
        ap.error("give --servers, --p99-wait-ms, or both")
    service = args.service_ms / 1000
    load = args.rate * service
    counts = [int(s) for s in args.servers.split(",")] if args.servers else []
    if any(c < 1 for c in counts):
        ap.error("--servers values must be at least 1")
    if args.p99_wait_ms:
        c = math.floor(load) + 1
        while model(args.rate, service, c, args.ca2, args.cs2)[4] * 1000 > args.p99_wait_ms:
            c += 1
        counts = sorted(set(counts) | {c})
        print(f"fewest workers for p99 wait <= {args.p99_wait_ms:g} ms: {c}")
    print(f"offered load {load:.2f} busy workers on average")
    print(f"{'workers':>7} {'util':>6} {'P(wait)':>8} {'mean wait':>10} {'p95 wait':>10} {'p99 wait':>10}")
    for c in counts:
        r = model(args.rate, service, c, args.ca2, args.cs2)
        if r is None:
            print(f"{c:>7} {load / c:>6.0%}  unstable: the queue grows without bound")
        else:
            util, p, mean, p95, p99 = r
            print(f"{c:>7} {util:>6.0%} {p:>8.1%} {mean * 1000:>8.1f}ms {p95 * 1000:>8.1f}ms {p99 * 1000:>8.1f}ms")


if __name__ == "__main__":
    main()
