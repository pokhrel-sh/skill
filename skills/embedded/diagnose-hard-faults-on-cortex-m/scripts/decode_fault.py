#!/usr/bin/env python3
"""Decode Cortex-M fault registers (Armv7-M and Armv8-M Mainline) into plain language.

Example:
  decode_fault.py --cfsr 0x00008200 --hfsr 0x40000000 --bfar 0x14 --exc-return 0xFFFFFFFD

Reads values only from the command line. Armv6-M (Cortex-M0/M0+) has no CFSR.
"""
import argparse

CFSR = {
    0: ("IACCVIOL", "MemManage: instruction fetch from a no-execute or MPU-protected address"),
    1: ("DACCVIOL", "MemManage: data access violation; the stacked PC is the faulting instruction"),
    3: ("MUNSTKERR", "MemManage: fault while popping the exception frame"),
    4: ("MSTKERR", "MemManage: fault while pushing the frame; suspect stack overflow"),
    5: ("MLSPERR", "MemManage: fault during lazy floating-point state save"),
    7: ("MMARVALID", "MMFAR holds the faulting address"),
    8: ("IBUSERR", "BusFault: instruction prefetch failed; bad function pointer or return address"),
    9: ("PRECISERR", "BusFault: precise data error; the stacked PC is the faulting instruction"),
    10: ("IMPRECISERR", "BusFault: imprecise data error; the stacked PC is later than the culprit"),
    11: ("UNSTKERR", "BusFault: fault while popping the exception frame"),
    12: ("STKERR", "BusFault: fault while pushing the frame; suspect stack overflow"),
    13: ("LSPERR", "BusFault: fault during lazy floating-point state save"),
    15: ("BFARVALID", "BFAR holds the faulting address"),
    16: ("UNDEFINSTR", "UsageFault: undefined instruction; possibly executing data"),
    17: ("INVSTATE", "UsageFault: Thumb bit clear; branch to an even address"),
    18: ("INVPC", "UsageFault: invalid EXC_RETURN; the stacked return state is corrupt"),
    19: ("NOCP", "UsageFault: coprocessor or FPU access while disabled in CPACR"),
    20: ("STKOF", "UsageFault: stack limit exceeded (Armv8-M only)"),
    24: ("UNALIGNED", "UsageFault: unaligned access"),
    25: ("DIVBYZERO", "UsageFault: integer division by zero with DIV_0_TRP set"),
}
HFSR = {
    1: ("VECTTBL", "bus fault reading the vector table; check VTOR"),
    30: ("FORCED", "a configurable fault escalated; the cause is in CFSR"),
    31: ("DEBUGEVT", "debug event with no debugger attached, such as a BKPT instruction"),
}


def show(name, value, table):
    print(f"{name} = 0x{value:08X}")
    known = 0
    for bit, (label, meaning) in table.items():
        if value >> bit & 1:
            known |= 1 << bit
            print(f"  [{bit:2}] {label}: {meaning}")
    if value & ~known:
        print(f"  reserved bits set: 0x{value & ~known:08X}; check the value was read as a 32-bit word")
    if not value:
        print("  no bits set")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    number = lambda s: int(s, 0)
    ap.add_argument("--cfsr", type=number, required=True, help="value at 0xE000ED28")
    ap.add_argument("--hfsr", type=number, help="value at 0xE000ED2C")
    ap.add_argument("--bfar", type=number, help="value at 0xE000ED38")
    ap.add_argument("--mmfar", type=number, help="value at 0xE000ED34")
    ap.add_argument("--exc-return", type=number, help="LR on entry to the handler")
    a = ap.parse_args()

    show("CFSR", a.cfsr, CFSR)
    if a.hfsr is not None:
        show("HFSR", a.hfsr, HFSR)
    for name, value, bit in (("BFAR", a.bfar, 15), ("MMFAR", a.mmfar, 7)):
        if value is None:
            continue
        if not a.cfsr >> bit & 1:
            print(f"{name} = 0x{value:08X}: ignore it, the valid bit is clear")
        else:
            hint = "; near zero, so likely a null pointer plus an offset" if value < 0x400 else ""
            print(f"{name} = 0x{value:08X}: faulting address{hint}")
    if a.exc_return is not None:
        r = a.exc_return
        if r >> 24 != 0xFF:
            print(f"EXC_RETURN = 0x{r:08X}: not an EXC_RETURN value; LR was overwritten before you read it")
        else:
            print(f"EXC_RETURN = 0x{r:08X}: frame on {'PSP' if r >> 2 & 1 else 'MSP'}, "
                  f"came from {'thread' if r >> 3 & 1 else 'handler'} mode, "
                  f"{'8-word basic' if r >> 4 & 1 else '26-word floating-point'} frame")


if __name__ == "__main__":
    main()
