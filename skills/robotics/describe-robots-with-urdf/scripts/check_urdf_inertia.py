#!/usr/bin/env python3
"""Flag physically impossible or suspicious inertial data in an expanded URDF.

Errors:   mass that is missing, not positive, or not a number; an inertia tensor that is not
          positive definite; principal moments that break the triangle inequality.
Warnings: a moving link without inertial data, an inertia-bearing root link, an equivalent
          box whose size is implausible, zero effort or velocity limits, and a large mass
          ratio across a moving joint.

Reads one URDF file and changes nothing. Expand xacro files first. Exit status: 0 clean or
warnings only, 1 errors found, 2 unreadable input.
"""
import argparse
import math
import sys
import xml.etree.ElementTree as ET

MOVING = {"revolute", "continuous", "prismatic", "floating", "planar"}


def principal_moments(ixx, ixy, ixz, iyy, iyz, izz):
    """Eigenvalues of a symmetric 3x3 matrix, ascending (closed form)."""
    off = ixy ** 2 + ixz ** 2 + iyz ** 2
    if off == 0:
        return sorted((ixx, iyy, izz))
    q = (ixx + iyy + izz) / 3
    p = math.sqrt(((ixx - q) ** 2 + (iyy - q) ** 2 + (izz - q) ** 2 + 2 * off) / 6)
    a, b, c = (ixx - q) / p, (iyy - q) / p, (izz - q) / p
    d, e, f = ixy / p, ixz / p, iyz / p
    det = a * (b * c - f * f) - d * (d * c - f * e) + e * (d * f - b * e)
    phi = math.acos(max(-1.0, min(1.0, det / 2))) / 3
    hi = q + 2 * p * math.cos(phi)
    lo = q + 2 * p * math.cos(phi + 2 * math.pi / 3)
    return [lo, 3 * q - hi - lo, hi]


def number(node, attribute):
    if node is None or node.get(attribute) is None:
        return None
    try:
        value = float(node.get(attribute))
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def check_link(link, args):
    """Return (mass or None, errors, warnings)."""
    inertial = link.find("inertial")
    if inertial is None:
        return None, [], []
    mass = number(inertial.find("mass"), "value")
    if mass is None or mass <= 0:
        return None, ["mass is missing, not a number, or not positive"], []
    tensor = [number(inertial.find("inertia"), k) for k in ("ixx", "ixy", "ixz", "iyy", "iyz", "izz")]
    if None in tensor:
        return mass, ["inertia tensor is incomplete or not numeric"], []
    lo, mid, hi = principal_moments(*tensor)
    if lo <= 0:
        return mass, [f"inertia is not positive definite (smallest principal moment {lo:.3g})"], []
    if lo + mid < hi * (1 - 1e-6):
        return mass, [f"principal moments {lo:.3g}, {mid:.3g}, {hi:.3g} break the triangle inequality"], []
    # Side lengths of the uniform box with the same mass and principal moments.
    sides = sorted(math.sqrt(max(0.0, 6 * (lo + mid + hi - 2 * i) / mass)) for i in (lo, mid, hi))
    warnings = []
    if sides[2] > args.max_size or sides[2] < args.min_size:
        warnings.append("equivalent box is " + " x ".join(f"{s:.4f}" for s in sides) + " m; check units and mesh scale")
    return mass, [], warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("urdf", help="expanded URDF file")
    ap.add_argument("--max-size", type=float, default=3.0, help="largest plausible link dimension in metres (default 3)")
    ap.add_argument("--min-size", type=float, default=0.01, help="smallest plausible largest dimension in metres (default 0.01)")
    ap.add_argument("--mass-ratio", type=float, default=100.0, help="warn above this mass ratio across a moving joint (default 100)")
    args = ap.parse_args()
    try:
        root = ET.parse(args.urdf).getroot()
    except (OSError, ET.ParseError) as e:
        print(f"cannot read {args.urdf}: {e}", file=sys.stderr)
        return 2
    if root.tag != "robot":
        print(f"{args.urdf}: root element is <{root.tag}>, expected <robot>", file=sys.stderr)
        return 2

    links = {l.get("name"): l for l in root.findall("link")}
    joints = [j for j in root.findall("joint") if j.find("parent") is not None and j.find("child") is not None]
    masses, errors = {}, 0

    def report(level, name, message):
        nonlocal errors
        errors += level == "ERROR"
        print(f"{level} {name}: {message}")

    for name, link in links.items():
        mass, bad, odd = check_link(link, args)
        masses[name] = mass
        for m in bad:
            report("ERROR", name, m)
        for m in odd:
            report("WARN", name, m)

    children = {j.find("child").get("link") for j in joints}
    for name in links:
        if name not in children and links[name].find("inertial") is not None:
            report("WARN", name, "root link carries inertia, which KDL ignores; add a massless parent link")

    for j in joints:
        kind, name = j.get("type"), j.get("name")
        parent, child = j.find("parent").get("link"), j.find("child").get("link")
        if kind not in MOVING:
            continue
        if child in links and links[child].find("inertial") is None:
            report("WARN", child, f"moves on joint {name} but has no inertial element")
        limit = j.find("limit")
        if kind in ("revolute", "prismatic") and limit is None:
            report("ERROR", name, "revolute and prismatic joints need a limit element")
        elif limit is not None:
            for key in ("effort", "velocity"):
                if (number(limit, key) or 0.0) <= 0:
                    report("WARN", name, f"{key} limit is missing or zero; an enforcing controller will not move it")
        a, b = masses.get(parent), masses.get(child)
        if a and b and max(a, b) / min(a, b) > args.mass_ratio:
            report("WARN", name, f"mass ratio across the joint is {max(a, b) / min(a, b):.0f} to 1")

    total = sum(m for m in masses.values() if m)
    print(f"{len(links)} links, {len(joints)} joints, total mass {total:.3f} kg, {errors} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
