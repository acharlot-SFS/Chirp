"""Turns the Chirp mark (the shapes in app/chirp.svg) into the pieces the dongle's screen draws in 3D, and writes
firmware/chirp-dongle/main/logo_chirp.h.

    python tools/make_logo.py

The screen draws only small convex pieces, so the ring is cut into segments and each half of the beak into upright
strips. Each piece says which of its edges are on the outline: only those get a side wall.
"""
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AMBER = (255, 194, 71)
RING_SEGMENTS = 40
OUTSET = 0.6                    # half the width of the beak's rounded stroke in the drawing


def curve(p0, c, p1, steps=60):
    """Points along a quadratic Bezier curve."""
    return [tuple((1 - t) ** 2 * p0[i] + 2 * (1 - t) * t * c[i] + t ** 2 * p1[i] for i in range(2))
            for t in (k / steps for k in range(steps + 1))]


def height_at(points, x):
    """y of a curve that runs left to right, at x."""
    if x <= points[0][0]:
        return points[0][1]
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        if x0 <= x <= x1:
            return y0 if x1 == x0 else y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return points[-1][1]


def ring(cx=24.0, cy=24.0, outer=16.75, inner=13.25):
    pieces = []
    for i in range(RING_SEGMENTS):
        a, b = (2 * math.pi * k / RING_SEGMENTS for k in (i, i + 1))
        at = lambda r, angle: (cx + r * math.cos(angle), cy + r * math.sin(angle))
        pieces.append(([at(outer, a), at(outer, b), at(inner, b), at(inner, a)], 0b0101))
    return pieces


def strips(top, bottom, xs):
    pieces = []
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        quad = [(a, height_at(top, a) - OUTSET), (b, height_at(top, b) - OUTSET),
                (b, height_at(bottom, b) + OUTSET), (a, height_at(bottom, a) + OUTSET)]
        sides = 0b0101 | (0b0010 if i == len(xs) - 2 else 0) | (0b1000 if i == 0 else 0)
        pieces.append((quad, sides))
    return pieces


def spaced(first, middle, last, steps):
    """x positions from first to last, with one exactly on the middle point."""
    half = steps // 2
    return ([first + (middle - first) * k / half for k in range(half)]
            + [middle + (last - middle) * k / half for k in range(half + 1)])


def pieces():
    upper_top = curve((16, 22.5), (21, 15.5), (24, 15)) + curve((24, 15), (27, 15.5), (32, 22.5))
    upper_bottom = curve((16, 22.5), (24, 20), (32, 22.5))
    lower_top = curve((19, 26), (24, 28), (29, 26))
    lower_bottom = curve((19, 26), (22, 30.5), (24, 32)) + curve((24, 32), (26, 30.5), (29, 26))
    return (ring()
            + strips(upper_top, upper_bottom, spaced(16 - OUTSET, 24, 32 + OUTSET, 12))
            + strips(lower_top, lower_bottom, spaced(19 - OUTSET, 24, 29 + OUTSET, 10)))


def main():
    out = ROOT / "firmware" / "chirp-dongle" / "main" / "logo_chirp.h"
    lines = ["// The Chirp mark for the screen. Made by tools/make_logo.py from the shapes in app/chirp.svg; don't edit.",
             "// Corner points on the drawing's 48-unit grid, which edges are on the outline, and the colour.",
             "static const logo_poly_t k_chirp[] = {"]
    for points, sides in pieces():
        corners = ", ".join("{ %.2ff, %.2ff }" % p for p in points)
        lines.append("    { 4, 0x%X, { %s }, { %d, %d, %d } }," % (sides, corners, *AMBER))
    lines.append("};")
    out.write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")
    print(f"{out.relative_to(ROOT)}: {len(pieces())} pieces")


if __name__ == "__main__":
    main()
