#!/usr/bin/env python3
"""Compute LoRa time on air and the uplinks per day it allows.

Uses the time-on-air formula from the Semtech SX127x datasheet: explicit header,
8-symbol preamble and CRC on, as LoRaWAN uplinks use. --payload is application
bytes; --overhead adds the LoRaWAN header, port and MIC (13 bytes without options).

Example: lora_airtime.py --payload 10 --sf 7 12 --bw 125
"""
import argparse
import math


def airtime_ms(phy_bytes, sf, bw_khz, cr, preamble=8):
    t_sym = 2 ** sf / bw_khz
    low_rate = 1 if t_sym >= 16 else 0  # low data rate optimisation, mandatory from 16 ms symbols
    bits = 8 * phy_bytes - 4 * sf + 28 + 16
    symbols = 8 + max(math.ceil(bits / (4 * (sf - 2 * low_rate))) * (cr + 4), 0)
    return (preamble + 4.25 + symbols) * t_sym


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--payload", type=int, required=True, help="application payload in bytes")
    ap.add_argument("--overhead", type=int, default=13, help="protocol bytes added (default 13)")
    ap.add_argument("--sf", type=int, nargs="+", choices=range(7, 13), default=list(range(7, 13)),
                    metavar="SF", help="spreading factors, 7 to 12 (default all)")
    ap.add_argument("--bw", type=int, choices=(125, 250, 500), default=125, help="bandwidth in kHz")
    ap.add_argument("--cr", type=int, choices=(1, 2, 3, 4), default=1, help="coding rate 4/(4+CR), default 1")
    ap.add_argument("--duty", type=float, default=1.0, help="duty cycle limit in percent (default 1)")
    ap.add_argument("--daily-seconds", type=float, default=30.0, help="daily airtime allowance (default 30)")
    a = ap.parse_args()
    if a.payload < 0 or a.overhead < 0 or a.payload + a.overhead > 255:
        ap.error("payload plus overhead must be between 0 and 255 bytes")
    print(f"{'SF':>3} {'airtime ms':>11} {f'per day at {a.duty:g}%':>17} {f'per day in {a.daily_seconds:g} s':>17}")
    for sf in a.sf:
        ms = airtime_ms(a.payload + a.overhead, sf, a.bw, a.cr)
        print(f"{sf:>3} {ms:>11.1f} {int(864000 * a.duty / ms):>17} {int(a.daily_seconds * 1000 / ms):>17}")
    print("Regional payload limits and dwell-time rules are not checked here.")


if __name__ == "__main__":
    main()
