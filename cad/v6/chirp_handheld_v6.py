# -*- coding: utf-8 -*-
"""
Chirp handheld dictation mic -- ITERATION 6 (iteration 5 with the button moved
toward the mic), Option B.

The one big button, its switch, the foam pads and the whole switch carrier sit
6.45 mm further up the case than in v5 (../v5): as far as they can go before the
button flange meets the lid's mic end stop (0.5 mm is left).
  * shell_back: the carrier ledges move up with the carrier.
  * shell_front (lid): the button opening and the carrier stoppers move up.
  * switch_carrier and cap_main are the same shapes as in v5, just placed higher,
    so printed v5 ones can be reused.
Mic, funnel, screws, USB-C slot, power switch and envelope are unchanged.

Run inside FreeCAD or FreeCADCmd (run this file, then call build()).
All dimensions are millimetres. Coordinates:
    X = width  (centred, -W/2 .. +W/2)
    Y = length (0 = USB-C end, L = mic end)
    Z = thickness (0 = back face, T = front face with button and mic port)

Printable parts : shell_back, shell_front, switch_carrier, cap_main
Ghost parts     : stand-ins for the bought components (fit checking only)

Values marked ASSUMED are not confirmed from a datasheet or a real board.
Re-measure them when the parts arrive and rebuild.
"""
import math
import os
import FreeCAD
import Part
from FreeCAD import Vector as V

DOC_NAME = "Chirp_v6"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))     # this script's own folder

# ----------------------------------------------------------------- case
W = 36.0              # outer width
L = 80.0              # outer length (hard limit 101.6)
WALL = 2.0
R_CORNER = 6.0        # vertical corner radius
R_EDGE = 2.5          # fillet on front/back perimeter
SPLIT_Z = 14.0        # parting plane between back and front shell = underside of the carrier
LIP_H = 1.5           # tongue-and-rebate height
LIP_GAP = 0.2         # print clearance on the tongue

# --------------------------------------------------- component data
# Adafruit ESP32-S3 Feather (listing: 52.3 x 22.7 x 7.2)
PCB_T = 1.6                       # ASSUMED standard
FEATHER_W = 22.7
FEATHER_L = 52.3                  # includes USB-C overhang
USBC_OVERHANG = 1.5               # ASSUMED (52.3 - 50.8 standard Feather)
FEATHER_H = 7.2                   # board bottom to tallest part
MODULE_H = 2.4                    # ESP32-S3-MINI-1 height, ASSUMED
USBC_H = 3.3                      # receptacle height, ASSUMED
HOLE_DX = 8.89                    # ASSUMED: holes 0.1in in from PCB corners
HOLE_D = 2.5

# LiPo 500 mAh (503035-class), ASSUMED
BATT_W, BATT_L, BATT_T = 30.5, 35.0, 5.0
BATT_Y0 = 14.0

# Adafruit SPH0645 mic breakout (listing: 16.7 x 12.7 x 1.8)
MIC_L, MIC_W, MIC_T = 16.7, 12.7, 1.8
# Real board layout, from Adafruit's published PCB file (Adafruit-I2S-Microphone-Breakout-PCB).
# The sound hole is NOT at the board centre: it sits PORT_OFF from the centre, on the side away
# from the 6-pin row. The board is mounted with its pin row on the -X edge, so the hole is at
# +PORT_OFF from the board centre and the pocket is shifted by MIC_XC to put the hole on the
# funnel axis (x = 0). (Revision of v4, 2026-11-25: before this the pocket was centred, which
# left only ~16% of the hole open to the funnel throat.)
BOARD_L, BOARD_W = 16.51, 12.7    # PCB outline (the product page rounds up to 16.7)
BOARD_R = 2.54                    # corner radius
BOARD_PCB_T = 0.8                 # ASSUMED split of the 1.8 mm listed height; MEMS can is the rest
PORT_D = 1.025                    # sound-hole drill
PORT_OFF = 1.472                  # hole offset from the board centre, away from the pin row
MIC_XC = -PORT_OFF                # board centre X so the sound hole lands on x = 0
GASKET_T = 1.0                    # adhesive foam ring between PCB and wall
MIC_PORT_D = 2.4                  # throat of the funnel, over the mic's sound hole
FUNNEL_D = 10.0                   # mouth diameter at the front face
FUNNEL_THROAT_LEN = 0.4           # short straight section above the inner face
FUNNEL_OVERSHOOT = 0.4            # curve runs 0.4 above the face so the cut is clean

# tactile switches (Adafruit 6 mm: 6 x 6 x 5 incl. plunger)
SW_BODY = 6.0
SW_H = 5.0
SW_PLUNGER_H = 0.7
SW_FORCE_N = 0.98                 # ASSUMED: Omron B3F-1000-class, 100 gf operating force
SW_TRAVEL = 0.25                  # ASSUMED: pre-travel in mm

# slide power switch (generic SS12D00-class), ASSUMED
SS_L, SS_W, SS_H = 9.0, 3.5, 3.6

# --------------------------------------------------- z stack (back -> front)
FOAM_BACK = 1.0
INSUL = 1.0
DECK_GAP = 1.0
CARR_T = 1.2
FLANGE_T = 1.0
BATT_Z0 = WALL + FOAM_BACK                 # 3.0
BATT_Z1 = BATT_Z0 + BATT_T                 # 8.0
PCB_Z0 = BATT_Z1 + INSUL                   # 9.0
PCB_Z1 = PCB_Z0 + PCB_T                    # 10.6
MODULE_Z1 = PCB_Z1 + MODULE_H              # 13.0
TALL_Z1 = PCB_Z0 + FEATHER_H               # 16.2
CARR_Z0 = MODULE_Z1 + DECK_GAP             # 14.0
CARR_Z1 = CARR_Z0 + CARR_T                 # 15.2
FRONT_IN = CARR_Z1 + SW_H + FLANGE_T       # 21.2 inner face of front wall
T = FRONT_IN + WALL                        # 23.2 overall thickness
CAP_PROUD = 1.2                            # big button stands proud by this much

# --------------------------------------------------- layout in plan
YF0 = 2.6                                  # USB-C face of the Feather
PCB_Y0 = YF0 + USBC_OVERHANG
PCB_L = FEATHER_L - USBC_OVERHANG
HOLE_LO_Y = PCB_Y0 + 2.54
HOLE_HI_Y = PCB_Y0 + PCB_L - 2.54
TOP_SCREWS = [(-11.0, 71.5), (11.0, 71.5)]
SEAT_LO = 6.5                              # screw-head seat height, lower posts
SEAT_TOP = 8.0                             # screw-head seat height, top posts (6.0 in v4; +2 for the 14 mm split)

MIC_YC = L - WALL - 0.6 - MIC_L / 2.0      # 69.05
MIC_Z1 = FRONT_IN - GASKET_T
MIC_Z0 = MIC_Z1 - MIC_T

# ---- one big button over ONE switch (iteration 3)
BIG_W, BIG_L, BIG_R = 20.0, 36.0, 8.0      # button size and corner radius
BIG_HOLE_CLR = 0.4                         # clearance per side in the front wall
BIG_FLANGE_EXTRA = 1.5                     # flange overhang per side (retains the cap)
BIG_TOP_FILLET = 1.0

# ---- iteration 6: the button assembly sits as far toward the mic as the mic board allows.
# The first thing in the way is the lid's mic end stop (the rib just below the board).
MIC_STOP_Y0 = MIC_YC - MIC_L / 2.0 - 0.25 - 1.0      # lower face of that rib (59.45)
BTN_MIC_CLR = 0.5                                    # gap from the button flange to the rib
BIG_YC = (MIC_STOP_Y0 - BTN_MIC_CLR - BIG_FLANGE_EXTRA - BIG_L / 2.0)     # 39.45 (33.0 in v5)
SHIFT = BIG_YC - 33.0                                # how far everything moved from v5 (6.45)
SW_Y = [BIG_YC]                                      # the single switch, under the button centre

# ---- soft end supports (iteration 4): foam pads on pedestals under the button
PAD_X = 6.0                 # pads sit at x = +/-PAD_X
PAD_DY = 11.0               # and at BIG_YC +/- PAD_DY
PAD_T = 2.0                 # foam thickness, uncompressed
PAD_SIZE = 3.0              # foam square; 3 to 4 mm fits the pocket, trim to tune
PAD_PRELOAD = 0.1           # foam is squeezed this much at rest
STOP_GAP = 0.6              # hard stop: flange meets the pedestal rim after this travel
PED = 8.0                   # pedestal footprint
POCKET = 4.2                # foam pocket
PAD_K = 0.25                # ASSUMED stiffness per pad, N/mm (a 3 mm square of very soft foam)
Z_FLANGE_UNDER = FRONT_IN - FLANGE_T
Z_RIM = Z_FLANGE_UNDER - STOP_GAP
Z_FLOOR = Z_FLANGE_UNDER + PAD_PRELOAD - PAD_T


def pad_positions():
    return [(sx * PAD_X, BIG_YC + dy) for dy in (-PAD_DY, PAD_DY) for sx in (-1, 1)]


CARR_X = 15.8
CARR_Y0, CARR_Y1 = BIG_YC - 15.5, BIG_YC + 15.5   # moves with the button; carries the switch and the four foam pedestals
CARR_END_GAP = 0.3                         # lengthways play each end, between carrier and lid stop
CARR_TOP_GAP = 0.2                         # lift play, between carrier top face and lid stopper
STOP_X0 = 12.4                             # stoppers sit at |x| 12.4 .. wall (switch parts end at 10.5)
STOP_END_T = 1.0                           # thickness of each end face
STOP_TOP_LEN = 3.7                         # how far each lift stop reaches over the carrier

SS_YC = 62.0                               # slide switch on the right wall
SS_Z0 = 3.6


# ===================================================================== helpers
def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl(x, y, z0, z1, d):
    return Part.makeCylinder(d / 2.0, z1 - z0, V(x, y, z0), V(0, 0, 1))


def rrect(x0, x1, y0, y1, z0, z1, r):
    """Box with vertical edges filleted."""
    b = box(x0, x1, y0, y1, z0, z1)
    if r > 0.01:
        ed = [e for e in b.Edges if abs(e.Vertexes[0].Z - e.Vertexes[1].Z) > 1e-6]
        b = b.makeFillet(r, ed)
    return b


def slot_y(x0, x1, z0, z1, y0, y1, r):
    """Box through the end wall with edges parallel to Y filleted."""
    b = box(x0, x1, y0, y1, z0, z1)
    ed = [e for e in b.Edges if abs(e.Vertexes[0].Y - e.Vertexes[1].Y) > 1e-6]
    return b.makeFillet(r, ed)


def fuse(a, *others):
    for o in others:
        a = a.fuse(o)
    return a.removeSplitter()


def cut(a, *others):
    for o in others:
        a = a.cut(o)
    return a


# ===================================================================== shells
def make_shells():
    outer = rrect(-W / 2, W / 2, 0, L, 0, T, R_CORNER)
    edges = [e for e in outer.Edges
             if all(abs(v.Z) < 1e-6 for v in e.Vertexes)
             or all(abs(v.Z - T) < 1e-6 for v in e.Vertexes)]
    outer = outer.makeFillet(R_EDGE, edges)
    cav = rrect(-W / 2 + WALL, W / 2 - WALL, WALL, L - WALL, WALL, T - WALL,
                R_CORNER - WALL)
    shell = outer.cut(cav)

    back = shell.common(box(-W, W, -1, L + 1, -1, SPLIT_Z))
    front = shell.common(box(-W, W, -1, L + 1, SPLIT_Z, T + 5))

    # tongue-and-rebate joint
    h = WALL / 2.0
    rebate = rrect(-W / 2 + h, W / 2 - h, h, L - h, SPLIT_Z - LIP_H, SPLIT_Z + 1,
                   R_CORNER - h)
    back = back.cut(rebate)
    t_in = LIP_GAP + h
    tongue_out = rrect(-W / 2 + t_in, W / 2 - t_in, t_in, L - t_in,
                       SPLIT_Z - LIP_H, SPLIT_Z, R_CORNER - t_in)
    tongue_cut = rrect(-W / 2 + WALL, W / 2 - WALL, WALL, L - WALL,
                       SPLIT_Z - LIP_H - 0.1, SPLIT_Z + 0.1, R_CORNER - WALL)
    front = fuse(front, tongue_out.cut(tongue_cut))
    return back, front


def usb_slot():
    # centred on the receptacle: PCB top + half the connector height
    zc = PCB_Z1 + USBC_H / 2.0
    return slot_y(-6.9, 6.9, zc - 3.8, zc + 3.8, -1, WALL + 0.3, 1.8)


LEDGE_IN = 14.3        # inner edge of the ledge top: the carrier (x +/-15.8) bears on 1.5 mm
LEDGE_OUT = 15.8       # outer edge of the ledge top (0.2 mm short of the lid tongue at x = 16.0)


def carrier_ledge(sx):
    """Ledge on the inside of the back shell wall, top at the split plane (= carrier underside).
    Profile in X-Z, extruded along Y over the carrier's length. Its underside slopes at 45
    degrees from the wall so it prints without support; it stays below the rebate floor
    (z = SPLIT_Z - LIP_H) where it meets the wall, clear of the lid's tongue."""
    z_floor = SPLIT_Z - LIP_H                        # 12.5: rebate floor, wall is full thickness below
    pts = [(16.1, 9.8), (LEDGE_IN, 9.8 + (16.1 - LEDGE_IN)), (LEDGE_IN, SPLIT_Z),
           (LEDGE_OUT, SPLIT_Z), (LEDGE_OUT, z_floor), (16.1, z_floor), (16.1, 9.8)]
    wire = Part.makePolygon([V(sx * x, CARR_Y0, z) for x, z in pts])
    return Part.Face(wire).extrude(V(0, CARR_Y1 - CARR_Y0, 0))


def carrier_stoppers():
    """Lid features at the four corners of the carrier: an end face CARR_END_GAP beyond each end
    (lengthways stop) and a block CARR_TOP_GAP above the top face (lift stop). Kept clear of the
    switch posts and pedestals (x within +/-10.5) and of the cap flange (x within +/-11.5)."""
    out = []
    for sx in (-1, 1):
        xa, xb = sorted((sx * STOP_X0, sx * (W / 2 - WALL + 0.2)))
        for y_end, d in ((CARR_Y0, -1), (CARR_Y1, 1)):
            e0 = y_end + d * CARR_END_GAP
            ya, yb = sorted((e0, e0 + d * STOP_END_T))
            out.append(box(xa, xb, ya, yb, SPLIT_Z, FRONT_IN + 0.5))               # end face
            ya, yb = sorted((e0, y_end - d * STOP_TOP_LEN))
            out.append(box(xa, xb, ya, yb, CARR_Z1 + CARR_TOP_GAP, FRONT_IN + 0.5))   # lift stop
    return out


def build_back(back):
    lower = [(sx * HOLE_DX, HOLE_LO_Y) for sx in (-1, 1)]
    upper = [(sx * HOLE_DX, HOLE_HI_Y) for sx in (-1, 1)]

    adds = []
    for x, y in lower:
        adds.append(cyl(x, y, WALL - 0.5, PCB_Z0, 6.0))           # screw post
    for x, y in upper:
        adds.append(cyl(x, y, WALL - 0.5, PCB_Z0, 5.0))           # locating pin base
        adds.append(cyl(x, y, PCB_Z0 - 0.1, PCB_Z1 + 0.4, 2.3))   # pin through PCB hole
    for x, y in TOP_SCREWS:
        adds.append(cyl(x, y, WALL - 0.5, SPLIT_Z, 6.0))          # case screw post

    # battery end stops (right side only at the wire end)
    yb1 = BATT_Y0 + BATT_L
    adds.append(box(3.0, 15.6, BATT_Y0 - 1.5, BATT_Y0 - 0.3, WALL - 0.5, 6.0))
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 9.0, sx * 15.6))
        adds.append(box(x0, x1, yb1 + 0.3, yb1 + 1.5, WALL - 0.5, 6.0))

    # slide-switch cradle on the right wall
    adds.append(box(11.5, 16.5, SS_YC - SS_L / 2 - 0.2, SS_YC + SS_L / 2 + 0.2,
                    WALL - 0.5, SS_Z0))
    adds.append(box(11.5, 16.5, SS_YC - SS_L / 2 - 1.2, SS_YC - SS_L / 2 - 0.2,
                    WALL - 0.5, SS_Z0 + SS_H + 0.8))
    adds.append(box(11.5, 16.5, SS_YC + SS_L / 2 + 0.2, SS_YC + SS_L / 2 + 1.2,
                    WALL - 0.5, SS_Z0 + SS_H + 0.8))
    # ledges that carry the switch carrier (they hold it down; the lid holds it from above)
    adds += [carrier_ledge(sx) for sx in (-1, 1)]
    back = fuse(back, *adds)

    cuts = []
    for x, y in lower:
        cuts += [cyl(x, y, -1, PCB_Z0 + 0.1, 2.4), cyl(x, y, -1, SEAT_LO, 4.6)]
    for x, y in TOP_SCREWS:
        cuts += [cyl(x, y, -1, SPLIT_Z + 0.1, 2.4), cyl(x, y, -1, SEAT_TOP, 4.6)]
    # slide-switch lever slot through the right wall
    zc = SS_Z0 + SS_H / 2.0
    cuts.append(box(15.0, W, SS_YC - 2.75, SS_YC + 2.75, zc - 1.0, zc + 1.0))
    cuts.append(usb_slot())
    return cut(back, *cuts)


def build_front(front):
    adds = []
    for sx in (-1, 1):
        adds.append(cyl(sx * HOLE_DX, HOLE_LO_Y, PCB_Z1, FRONT_IN + 0.5, 4.0))
    for x, y in TOP_SCREWS:
        adds.append(cyl(x, y, SPLIT_Z, FRONT_IN + 0.5, 5.6))

    # stoppers that keep the carrier from sliding lengthways or lifting (ledges are in the back shell)
    adds += carrier_stoppers()

    # mic pocket ribs (pocket centred on MIC_XC, not on the case centreline)
    for sx in (-1, 1):
        x0, x1 = sorted((MIC_XC + sx * (MIC_W / 2 + 0.25), MIC_XC + sx * (MIC_W / 2 + 1.3)))
        adds.append(box(x0, x1, MIC_YC - 5, MIC_YC + 5, MIC_Z0 - 0.3, FRONT_IN + 0.5))
    # end stop on the +X half only, so the wires from the pin row (on the -X edge) pass clear
    ystop = MIC_STOP_Y0 + 1.0
    adds.append(box(MIC_XC - 1.5, MIC_XC + 3.8, ystop - 1.0, ystop,
                    MIC_Z0 - 0.3, FRONT_IN + 0.5))
    front = fuse(front, *adds)

    cuts = []
    for sx in (-1, 1):
        cuts.append(cyl(sx * HOLE_DX, HOLE_LO_Y, PCB_Z1 - 0.1, PCB_Z1 + 6.2, 1.7))
    for x, y in TOP_SCREWS:
        cuts.append(cyl(x, y, SPLIT_Z - 0.1, SPLIT_Z + 4.5, 1.7))
    # the one big button opening
    c = BIG_HOLE_CLR
    cuts.append(rrect(-(BIG_W / 2 + c), BIG_W / 2 + c,
                      BIG_YC - (BIG_L / 2 + c), BIG_YC + (BIG_L / 2 + c),
                      FRONT_IN - 0.5, T + 1, BIG_R + c))
    cuts.append(funnel_cutter())
    cuts.append(usb_slot())
    return cut(front, *cuts)


def make_carrier():
    c = box(-CARR_X, CARR_X, CARR_Y0, CARR_Y1, CARR_Z0, CARR_Z1)
    posts = []
    for y in SW_Y:
        for sx in (-1, 1):
            for sy in (-1, 1):
                px, py = sx * 3.7, y + sy * 3.7
                posts.append(box(px - 0.5, px + 0.5, py - 0.5, py + 0.5,
                                 CARR_Z1 - 0.01, CARR_Z1 + 2.0))
    peds = [box(x - PED / 2, x + PED / 2, y - PED / 2, y + PED / 2,
                CARR_Z1 - 0.01, Z_RIM) for x, y in pad_positions()]
    c = fuse(c, *posts, *peds)
    slots = [box(sx * 12 - 1.5, sx * 12 + 1.5, BIG_YC - 4.0, BIG_YC + 4.0,
                 CARR_Z0 - 1, CARR_Z1 + 1) for sx in (-1, 1)]
    pockets = [box(x - POCKET / 2, x + POCKET / 2, y - POCKET / 2, y + POCKET / 2,
                   Z_FLOOR, Z_RIM + 1) for x, y in pad_positions()]
    return cut(c, *slots, *pockets)


def funnel_dims():
    """Quarter-ellipse horn: vertical at the throat, flattening toward the face.
    Returns throat r, mouth r, throat-end z, depth, ellipse b and a."""
    r_t, r_f = MIC_PORT_D / 2.0, FUNNEL_D / 2.0
    z_c = FRONT_IN + FUNNEL_THROAT_LEN
    depth = T - z_c
    b = depth + FUNNEL_OVERSHOOT
    k = math.sqrt(1.0 - (depth / b) ** 2)
    a = (r_f - r_t) / (1.0 - k)
    return r_t, r_f, z_c, depth, b, a


def funnel_cutter():
    """Horn-shaped mic opening, revolved about the port axis at (0, MIC_YC)."""
    r_t, r_f, z_c, depth, b, a = funnel_dims()
    r_c = r_t + a
    n = 32
    pts = []
    for i in range(n + 1):
        t = (math.pi / 2.0) * i / n
        pts.append(V(r_c - a * math.cos(t), MIC_YC, z_c + b * math.sin(t)))
    spline = Part.BSplineCurve()
    spline.interpolate(pts)
    z_top = z_c + b
    z_bot = FRONT_IN - 0.5
    edges = [
        Part.makeLine(V(0, MIC_YC, z_bot), V(r_t, MIC_YC, z_bot)),
        Part.makeLine(V(r_t, MIC_YC, z_bot), V(r_t, MIC_YC, z_c)),
        spline.toShape(),
        Part.makeLine(V(r_c, MIC_YC, z_top), V(0, MIC_YC, z_top)),
        Part.makeLine(V(0, MIC_YC, z_top), V(0, MIC_YC, z_bot)),
    ]
    wire = Part.Wire(Part.__sortEdges__(edges))
    return Part.Face(wire).revolve(V(0, MIC_YC, 0), V(0, 0, 1), 360)


def make_big_cap():
    """One rounded-rectangle button. Its flat underside rests on both switch
    plungers; the flange keeps it from falling out of the front."""
    fx = BIG_W / 2 + BIG_FLANGE_EXTRA
    fy = BIG_L / 2 + BIG_FLANGE_EXTRA
    top = T + CAP_PROUD
    flange = rrect(-fx, fx, BIG_YC - fy, BIG_YC + fy,
                   FRONT_IN - FLANGE_T, FRONT_IN, BIG_R + BIG_FLANGE_EXTRA)
    body = rrect(-BIG_W / 2, BIG_W / 2, BIG_YC - BIG_L / 2, BIG_YC + BIG_L / 2,
                 FRONT_IN - 0.01, top, BIG_R)
    cap = fuse(flange, body)
    ed = [e for e in cap.Edges if all(abs(v.Z - top) < 1e-6 for v in e.Vertexes)]
    try:
        cap = cap.makeFillet(BIG_TOP_FILLET, ed)
    except Exception as exc:                       # cosmetic only
        print("cap top fillet skipped:", exc)
    return cap


# ===================================================================== ghosts
def make_mic_board():
    """Adafruit SPH0645 breakout as it sits in the case: port side up against the funnel,
    MEMS package underneath, pin row on the -X edge, sound hole on the funnel axis.
    Plan view seen from the front (+Z): the product photo turned 90 degrees clockwise, so
    board (u right, v up) maps to case (x = v, y = -u) about the board centre."""
    xc, yc = MIC_XC, MIC_YC
    z1 = MIC_Z1 - BOARD_PCB_T
    pcb = rrect(xc - BOARD_W / 2, xc + BOARD_W / 2, yc - BOARD_L / 2, yc + BOARD_L / 2,
                z1, MIC_Z1, BOARD_R)
    holes = [cyl(xc + PORT_OFF, yc, z1 - 1, MIC_Z1 + 1, PORT_D)]                 # sound hole
    for sy in (-1, 1):                                                           # mounting holes
        holes.append(cyl(xc + 3.81, yc + sy * 5.715, z1 - 1, MIC_Z1 + 1, 2.5))
    for u in (-6.35, -3.81, -1.27, 1.27, 3.81, 6.35):                            # pin row
        holes.append(cyl(xc - 3.81, yc - u, z1 - 1, MIC_Z1 + 1, 1.0))
    pcb = cut(pcb, *holes)
    # MEMS package 3.5 x 2.65 mm under the PCB, centred 0.762 from the board centre
    pkg = box(xc + 0.762 - 1.75, xc + 0.762 + 1.75, yc - 1.325, yc + 1.325, MIC_Z0, z1)
    return fuse(pcb, pkg)


def make_ghosts():
    g = {}
    # Feather: PCB with mounting holes, USB-C receptacle, module block
    pcb = box(-FEATHER_W / 2, FEATHER_W / 2, PCB_Y0, PCB_Y0 + PCB_L, PCB_Z0, PCB_Z1)
    for sx in (-1, 1):
        for y in (HOLE_LO_Y, HOLE_HI_Y):
            pcb = pcb.cut(cyl(sx * HOLE_DX, y, PCB_Z0 - 1, PCB_Z1 + 1, HOLE_D))
    usbc = box(-4.5, 4.5, YF0, YF0 + 9.0, PCB_Z1, PCB_Z1 + USBC_H)
    mod_y1 = PCB_Y0 + PCB_L - 1.0
    module = box(-7.7, 7.7, mod_y1 - 20.5, mod_y1, PCB_Z1, MODULE_Z1)
    g["ghost_feather"] = fuse(pcb, usbc, module)
    g["ghost_battery"] = box(-BATT_W / 2, BATT_W / 2, BATT_Y0, BATT_Y0 + BATT_L,
                             BATT_Z0, BATT_Z1)
    g["ghost_mic"] = make_mic_board()
    sw = []
    for y in SW_Y:
        body = box(-SW_BODY / 2, SW_BODY / 2, y - SW_BODY / 2, y + SW_BODY / 2,
                   CARR_Z1, CARR_Z1 + SW_H - SW_PLUNGER_H)
        plunger = cyl(0, y, CARR_Z1 + SW_H - SW_PLUNGER_H, CARR_Z1 + SW_H, 3.5)
        sw += [body, plunger]
    g["ghost_tact_switches"] = fuse(sw[0], *sw[1:])
    g["ghost_slide_switch"] = box(12.1, 12.1 + SS_W, SS_YC - SS_L / 2, SS_YC + SS_L / 2,
                                  SS_Z0, SS_Z0 + SS_H)
    # foam pads, shown squeezed to the flange underside
    foam = [box(x - PAD_SIZE / 2, x + PAD_SIZE / 2, y - PAD_SIZE / 2, y + PAD_SIZE / 2,
                Z_FLOOR, Z_FLANGE_UNDER) for x, y in pad_positions()]
    g["ghost_foam_pads"] = fuse(foam[0], *foam[1:])
    return g


# ===================================================================== build
COLORS = {
    "shell_back": (0.25, 0.30, 0.38), "shell_front": (0.55, 0.60, 0.68),
    "switch_carrier": (0.9, 0.7, 0.2), "cap_main": (0.85, 0.15, 0.15),
}
GHOST_COLORS = {
    "ghost_feather": (0.1, 0.55, 0.25), "ghost_battery": (0.9, 0.9, 0.9),
    "ghost_mic": (0.10, 0.35, 0.85), "ghost_tact_switches": (0.1, 0.1, 0.1),
    "ghost_slide_switch": (0.62, 0.30, 0.85), "ghost_foam_pads": (0.96, 0.94, 0.86),
}
GHOST_COLORS["ghost_tact_switches"] = (0.10, 0.78, 0.88)
# small parts are drawn opaque so they stay visible in exploded views; Feather and battery stay clear
OPAQUE_GHOSTS = {"ghost_mic", "ghost_tact_switches", "ghost_foam_pads", "ghost_slide_switch"}


def make_parts():
    back, front = make_shells()
    return {
        "shell_back": build_back(back),
        "shell_front": build_front(front),
        "switch_carrier": make_carrier(),
        "cap_main": make_big_cap(),
    }


def make_dummy_block(features=True):
    """Solid stand-in with the exact outer shape of the finished case: same
    36 x 80 x 23.2 mm body, rounded corners and edges, and the raised button.
    No interior. With features=True the visible openings are kept as blind
    recesses (mic funnel, USB-C pocket, power-switch slot, back screw wells).
    Print it back face down, as modelled."""
    outer = rrect(-W / 2, W / 2, 0, L, 0, T, R_CORNER)
    edges = [e for e in outer.Edges
             if all(abs(v.Z) < 1e-6 for v in e.Vertexes)
             or all(abs(v.Z - T) < 1e-6 for v in e.Vertexes)]
    block = outer.makeFillet(R_EDGE, edges)

    top = T + CAP_PROUD
    pad = rrect(-BIG_W / 2, BIG_W / 2, BIG_YC - BIG_L / 2, BIG_YC + BIG_L / 2,
                T - 0.5, top, BIG_R)
    ed = [e for e in pad.Edges if all(abs(v.Z - top) < 1e-6 for v in e.Vertexes)]
    try:
        pad = pad.makeFillet(BIG_TOP_FILLET, ed)
    except Exception as exc:
        print("dummy button fillet skipped:", exc)
    block = fuse(block, pad)
    if not features:
        return block

    cuts = [funnel_cutter()]
    zc = PCB_Z1 + USBC_H / 2.0
    cuts.append(slot_y(-6.9, 6.9, zc - 3.8, zc + 3.8, -1, 8.0, 1.8))      # USB-C pocket
    zs = SS_Z0 + SS_H / 2.0
    cuts.append(box(W / 2 - 4.0, W, SS_YC - 2.75, SS_YC + 2.75, zs - 1.0, zs + 1.0))
    for sx in (-1, 1):
        x, y = sx * HOLE_DX, HOLE_LO_Y
        cuts += [cyl(x, y, -1, SEAT_LO, 4.6), cyl(x, y, -1, SEAT_LO + 2, 2.4)]
    for x, y in TOP_SCREWS:
        cuts += [cyl(x, y, -1, SEAT_TOP, 4.6), cyl(x, y, -1, SEAT_TOP + 2, 2.4)]
    return cut(block, *cuts)


def export_dummy(doc=None):
    """Build the dummy block, add it to the document (hidden) and write its STL."""
    shape = make_dummy_block()
    if doc is not None:
        o = doc.getObject("dummy_block") or doc.addObject("Part::Feature", "dummy_block")
        o.Shape = shape
        if FreeCAD.GuiUp:
            o.ViewObject.ShapeColor = (0.78, 0.78, 0.8)
            o.ViewObject.Visibility = False
        doc.recompute()
    export_stl({"dummy_block": shape})
    return shape


def dummy_report(parts, dummy):
    """Compare the dummy with the finished case."""
    comp = Part.makeCompound(list(parts.values()))
    env = comp.optimalBoundingBox()       # tight box; plain BoundBox is loose on curves
    db = dummy.optimalBoundingBox()
    print("dummy block   : %.1f x %.1f x %.1f mm   valid=%s solids=%d volume %.1f cm3"
          % (db.XLength, db.YLength, db.ZLength, dummy.isValid(), len(dummy.Solids),
             dummy.Volume / 1000.0))
    print("finished case : %.1f x %.1f x %.1f mm (with the button standing proud)"
          % (env.XLength, env.YLength, env.ZLength))
    stray = sum(parts[n].cut(dummy).Volume for n in ("shell_back", "shell_front", "cap_main"))
    print("finished-case material outside the dummy: %.2f mm3 (recess overlaps only)" % stray)


def verify_stls():
    """Reload every exported STL and check it is a closed solid."""
    import Mesh
    d = os.path.join(OUT_DIR, "stl")
    for fn in sorted(os.listdir(d)):
        if fn.endswith(".stl"):
            m = Mesh.Mesh(os.path.join(d, fn))
            bb = m.BoundBox
            print("%-30s %6d facets  %5.1f x %5.1f x %5.1f mm  solid=%s  non-manifold=%s"
                  % (fn, m.CountFacets, bb.XLength, bb.YLength, bb.ZLength,
                     m.isSolid(), m.hasNonManifolds()))


def get_doc():
    if DOC_NAME in FreeCAD.listDocuments():
        doc = FreeCAD.getDocument(DOC_NAME)
        for o in list(doc.Objects):
            doc.removeObject(o.Name)
    else:
        doc = FreeCAD.newDocument(DOC_NAME)
    return doc


def add(doc, name, shape, color, transparency=0):
    o = doc.addObject("Part::Feature", name)
    o.Shape = shape
    if FreeCAD.GuiUp:
        o.ViewObject.ShapeColor = color
        o.ViewObject.Transparency = transparency
    return o


def check_fit(parts, ghosts, tol=0.05):
    """Boolean overlap between every ghost component and every printable part."""
    rows = []
    for gn, gs in ghosts.items():
        for pn, ps in parts.items():
            v = gs.common(ps).Volume
            if v > tol:
                rows.append((gn, pn, round(v, 3)))
    return rows


def check_parts(parts, tol=0.05):
    """Boolean overlap between every pair of printable parts."""
    names = sorted(parts)
    rows = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            v = parts[a].common(parts[b]).Volume
            if v > tol:
                rows.append((a, b, round(v, 3)))
    return rows


def check_button(parts):
    """Geometry of the big button against the switches beneath it."""
    cap = parts["cap_main"]
    plunger_tip = CARR_Z1 + SW_H
    flange_under = FRONT_IN - FLANGE_T
    fx = BIG_W / 2 + BIG_FLANGE_EXTRA
    fy = BIG_L / 2 + BIG_FLANGE_EXTRA
    cov = all(BIG_YC - fy < y < BIG_YC + fy for y in SW_Y)
    cb = cap.BoundBox
    print("button: plunger tip Z=%.2f, flange underside Z=%.2f (gap %.2f mm)"
          % (plunger_tip, flange_under, flange_under - plunger_tip))
    print("button: switch under the flange: %s; button %.1f x %.1f mm, stands proud %.1f mm"
          % (cov, BIG_W, BIG_L, cb.ZMax - T))
    print("button: centre Y=%.2f (switch at Y=%.2f)" % ((cb.YMin + cb.YMax) / 2,
                                                       sum(SW_Y) / len(SW_Y)))


def press_model(fa=SW_FORCE_N, travel=SW_TRAVEL):
    """Force needed to trip the single switch for a press at different points.
    Rigid button; the front-wall opening edges act as the pivot."""
    ysw = SW_Y[0]
    y_near = BIG_YC - (BIG_L / 2 + BIG_HOLE_CLR)
    y_far = BIG_YC + (BIG_L / 2 + BIG_HOLE_CLR)
    print("press model: one switch, %.2f N / %.2f mm assumed" % (fa, travel))
    forces = []
    for dy in (-BIG_L / 2, -12, -6, 0, 6, 12, BIG_L / 2):
        yp = BIG_YC + dy
        if abs(yp - ysw) < 1e-6:
            f = fa
        elif yp < ysw:
            f = fa * (y_far - ysw) / (y_far - yp)
        else:
            f = fa * (ysw - y_near) / (yp - y_near)
        forces.append(f)
        print("   press at Y=%5.1f : %.2f N" % (yp, f))
    tilt = math.degrees(travel / max(y_far - ysw, ysw - y_near))
    print("   force range %.2f to %.2f N; worst-case tilt at trip %.2f deg"
          % (min(forces), max(forces), tilt))
    return forces


def check_pads():
    print("foam pads: %d at x=+/-%.1f, Y=%.1f and %.1f; foam %.1f mm thick in a %.1f mm pocket"
          % (len(pad_positions()), PAD_X, BIG_YC - PAD_DY, BIG_YC + PAD_DY, PAD_T, POCKET))
    print("hard stop: flange meets the pedestal rim after %.2f mm; switch trips at %.2f mm "
          "(margin %.2f mm)" % (STOP_GAP, SW_TRAVEL, STOP_GAP - SW_TRAVEL))


def press_model_pads(kpad=PAD_K, fa=SW_FORCE_N, travel=SW_TRAVEL):
    """Trip force with the four foam pads (kpad N/mm each, touching at rest).
    The real motion is whichever of three cases is consistent: free tilt, or a
    pivot about the far or near edge of the wall opening (an edge cannot lift
    and a pad cannot pull)."""
    ysw = SW_Y[0]
    p_near = BIG_YC - (BIG_L / 2 + BIG_HOLE_CLR)
    p_far = BIG_YC + (BIG_L / 2 + BIG_HOLE_CLR)
    pads = [y for _, y in pad_positions()]
    K = kpad * len(pads)
    S1 = sum(kpad * (y - ysw) for y in pads)
    S2 = sum(kpad * (y - ysw) ** 2 for y in pads)

    def free(yp):
        d = yp - ysw
        if S2 < 1e-9:
            return (fa, True) if abs(d) < 1e-9 else (None, False)
        tp = travel + PAD_PRELOAD            # pad squeeze when the switch has travelled
        th = (tp * S1 - (fa + K * tp) * d) / (S1 * d - S2)
        f = fa + K * tp + S1 * th
        ok = (all(tp + th * (y - ysw) >= -1e-9 for y in pads)
              and all(travel + th * (y - ysw) >= -1e-9 for y in (p_near, p_far)))
        return f, ok

    def pivot(yp, p):
        if (yp - p) * (ysw - p) <= 0:
            return None, False
        th = travel / abs(p - ysw)
        arm = lambda y: abs(p - y)
        pad_n = [kpad * (PAD_PRELOAD + th * arm(y)) for y in pads]
        f = (fa * arm(ysw) + sum(n * arm(y) for n, y in zip(pad_n, pads))) / arm(yp)
        return f, (fa + sum(pad_n) - f) >= -1e-9

    print("press model with pads: %.2f N / %.2f mm switch, %.2f N/mm per pad (assumed)"
          % (fa, travel, kpad))
    out = []
    for dy in (-BIG_L / 2, -12, -6, 0, 6, 12, BIG_L / 2):
        yp = BIG_YC + dy
        cands = [c for c in (free(yp), pivot(yp, p_far), pivot(yp, p_near))
                 if c[1] and c[0] is not None]
        f = min(c[0] for c in cands)
        out.append(f)
        print("   press at Y=%5.1f : %.2f N" % (yp, f))
    print("   force range %.2f to %.2f N" % (min(out), max(out)))
    return out


def check_press_motion(parts):
    """Move the real cap as a press would and look for collisions (the switch is excluded,
    since its plunger is meant to give way). The tilt tests go just past the switch trip
    point: on this long button the pedestal rim (the hard stop) is reached soon after."""
    cap, front, carr = parts["cap_main"], parts["shell_front"], parts["switch_carrier"]

    def overlap(a, b):
        return a.common(b).Volume > 0.01

    tests = []
    down = cap.copy()
    down.translate(V(0, 0, -(STOP_GAP - 0.02)))
    tests.append(("straight press clear to %.2f mm" % (STOP_GAP - 0.02),
                  not any(overlap(down, s) for s in (front, carr))))
    arm = BIG_L / 2.0 + BIG_FLANGE_EXTRA
    deg = math.degrees(math.atan((SW_TRAVEL + 0.05) / arm))
    for label, p, sign in (("pressed at the mic end", BIG_YC - arm, -1), ("pressed at the USB end", BIG_YC + arm, 1)):
        t = cap.copy()
        t.rotate(V(0, p, FRONT_IN), V(1, 0, 0), sign * deg)
        tests.append(("tilted to the trip point, %s (%.1f deg)" % (label, deg), not any(overlap(t, s) for s in (front, carr))))
    print("press motion:")
    for label, ok in tests:
        print("   %-58s %s" % (label, "OK" if ok else "WRONG"))
    return all(ok for _, ok in tests)


def check_mic_clearance(parts, ghosts):
    """How close the moved buttons come to the mic board and its end stop."""
    caps = [parts[n] for n in sorted(parts) if n.startswith("cap")]
    front, mic = parts["shell_front"], ghosts["ghost_mic"]
    top = max(c.optimalBoundingBox(False).YMax for c in caps)
    mic_y0 = mic.optimalBoundingBox(False).YMin
    nearest = min(c.distToShape(mic)[0] for c in caps)
    rib = box(MIC_XC - 1.5, MIC_XC + 3.8, MIC_STOP_Y0, MIC_STOP_Y0 + 1.0, MIC_Z0 - 0.3, FRONT_IN)
    print("mic clearance: flange ends at Y=%.2f; end stop starts at %.2f (gap %.2f); mic board "
          "starts at %.2f (gap %.2f)" % (top, MIC_STOP_Y0, MIC_STOP_Y0 - top, mic_y0, mic_y0 - top))
    tests = [("end stop is where the model expects it", front.common(rib).Volume > 0.9 * rib.Volume),
             ("no cap touches the mic board", nearest > 0.3)]
    # one more step toward the mic must hit the stop: shows this really is the limit
    pushed = caps[-1] if len(caps) == 1 else parts["cap_upper"]
    pushed = pushed.copy()
    pushed.translate(V(0, BTN_MIC_CLR + 0.05, 0))
    tests.append(("moving 0.55 mm further would hit the stop", pushed.common(rib).Volume > 0.001))
    funnel_y0 = MIC_YC - FUNNEL_D / 2.0
    body_end = top - BIG_FLANGE_EXTRA
    print("   button face ends %.1f mm short of the funnel mouth (before the move: %.1f mm)"
          % (funnel_y0 - body_end, funnel_y0 - body_end + SHIFT))
    for label, ok in tests:
        print("   %-48s %s" % (label, "OK" if ok else "WRONG"))
    return all(ok for _, ok in tests)


def check_funnel(parts):
    """Probe the front shell around the funnel to confirm the profile."""
    r_t, r_f, z_c, depth, b, a = funnel_dims()
    front = parts["shell_front"]
    s = depth / b
    face_deg = math.degrees(math.atan((b / a) * math.sqrt(1 - s * s) / s))

    def solid_at(r, z):
        return front.isInside(V(r, MIC_YC, z), 1e-6, True)

    tests = [
        ("throat is open", not solid_at(0.5, FRONT_IN + 0.1)),
        ("mouth is open just under the face", not solid_at(r_f - 0.5, T - 0.05)),
        ("face is solid just outside the mouth", solid_at(r_f + 0.5, T - 0.05)),
        ("wall beside the throat is solid", solid_at(r_t + 0.8, FRONT_IN + 0.1)),
    ]
    print("funnel: mouth %.1f mm, throat %.1f mm, depth %.1f mm, lip meets face at %.1f deg"
          % (2 * r_f, 2 * r_t, depth, face_deg))
    for label, ok in tests:
        print("   %-40s %s" % (label, "OK" if ok else "WRONG"))
    return all(ok for _, ok in tests)


def check_port_alignment(parts, ghosts):
    """The mic's sound hole must sit inside the funnel throat with a clear straight path."""
    r_t = MIC_PORT_D / 2.0
    hx = MIC_XC + PORT_OFF
    mic, front = ghosts["ghost_mic"], parts["shell_front"]
    zp = MIC_Z1 - BOARD_PCB_T / 2.0
    margin = r_t - (abs(hx) + PORT_D / 2.0)
    tests = [("hole is open in the stand-in PCB", not mic.isInside(V(hx, MIC_YC, zp), 1e-6, True)),
             ("PCB is solid just outside the hole",
              mic.isInside(V(hx + PORT_D / 2 + 0.3, MIC_YC, zp), 1e-6, True)),
             ("hole edge lies inside the funnel throat", margin > 0.3)]
    zs = [MIC_Z1 + 0.1 + i * 0.3 for i in range(int((T + 0.5 - MIC_Z1) / 0.3))]
    for dx in (-PORT_D / 2 + 0.02, 0.0, PORT_D / 2 - 0.02):
        clear = all(not front.isInside(V(hx + dx, MIC_YC, z), 1e-6, True) for z in zs)
        tests.append(("clear path above the hole at dx=%+.2f" % dx, clear))
    print("mic port: hole centre x=%.3f (funnel axis x=0), hole d=%.3f, throat d=%.1f, margin %.2f mm"
          % (hx, PORT_D, MIC_PORT_D, margin))
    for label, ok in tests:
        print("   %-44s %s" % (label, "OK" if ok else "WRONG"))
    return all(ok for _, ok in tests)


def check_carrier(parts):
    """Can the carrier be installed, and what stops it moving once the lid is on?
    Moves copies of the real parts and tests for any volume overlap."""
    back, front, carr = parts["shell_back"], parts["shell_front"], parts["switch_carrier"]

    def moved(shape, dx=0.0, dy=0.0, dz=0.0):
        s = shape.copy()
        s.translate(V(dx, dy, dz))
        return s

    def overlap(a, b):
        return a.common(b).Volume > 0.01

    tests = []
    tests.append(("seated: carrier clear of both shells",
                  not overlap(carr, back) and not overlap(carr, front)))
    # install: lower the carrier straight down onto the back shell (lid not yet fitted)
    drop = [40, 25, 15, 8, 4, 2, 1, 0.5, 0.2, 0.0]
    tests.append(("install: carrier drops onto the ledges from above",
                  all(not overlap(moved(carr, dz=dz), back) for dz in drop)))
    # close: lower the lid over the seated carrier and back shell
    tests.append(("close: lid lowers over the carrier and back shell",
                  all(not overlap(moved(front, dz=dz), carr) and not overlap(moved(front, dz=dz), back)
                      for dz in drop)))
    # play in each direction: moving by (play - 0.05) is free, by (play + 0.05) is blocked
    want = [("up", (0, 0, 1), CARR_TOP_GAP, front),
            ("down", (0, 0, -1), 0.0, back),
            ("along +Y", (0, 1, 0), CARR_END_GAP, front),
            ("along -Y", (0, -1, 0), CARR_END_GAP, front),
            ("sideways +X", (1, 0, 0), W / 2 - WALL - CARR_X, front),
            ("sideways -X", (-1, 0, 0), W / 2 - WALL - CARR_X, front)]
    print("carrier play (mm):")
    for name, (ux, uy, uz), play, other in want:
        free = play < 0.05 or not overlap(moved(carr, ux * (play - 0.05), uy * (play - 0.05),
                                                uz * (play - 0.05)), other)
        blocked = overlap(moved(carr, ux * (play + 0.05), uy * (play + 0.05), uz * (play + 0.05)),
                          other) or (name == "down" and overlap(moved(carr, 0, 0, -0.05), back))
        tests.append(("%-12s stops after %.2f mm" % (name, play), free and blocked))
    for label, ok in tests:
        print("   %-52s %s" % (label, "OK" if ok else "WRONG"))
    return all(ok for _, ok in tests)


def verify_positions(doc):
    """The cap must be centred over the switches; every placement must be identity."""
    o = doc.getObject("cap_main")
    bb = o.Shape.BoundBox
    cy, cx = (bb.YMin + bb.YMax) / 2.0, (bb.XMin + bb.XMax) / 2.0
    good = abs(cy - BIG_YC) < 0.1 and abs(cx) < 0.1 and o.Placement.Base.Length < 1e-6
    print("cap_main centre X=%.2f Y=%.2f (want 0, %.1f)  %s"
          % (cx, cy, BIG_YC, "OK" if good else "WRONG"))
    return good


def build(save=True):
    parts = make_parts()
    ghosts = make_ghosts()
    doc = get_doc()
    for n, s in parts.items():
        add(doc, n, s, COLORS[n])
    for n, s in ghosts.items():
        add(doc, n, s, GHOST_COLORS[n], 0 if n in OPAQUE_GHOSTS else 60)
    doc.recompute()

    print("--- printable parts ---")
    for n, s in parts.items():
        bb = s.BoundBox
        print("%-15s vol=%8.1f mm3  bbox %.1f x %.1f x %.1f  valid=%s solids=%d"
              % (n, s.Volume, bb.XLength, bb.YLength, bb.ZLength, s.isValid(), len(s.Solids)))
    allbb = Part.makeCompound(list(parts.values())).BoundBox
    print("assembled envelope: %.1f x %.1f x %.1f mm (incl. button protrusion)"
          % (allbb.XLength, allbb.YLength, allbb.ZLength))
    print("--- fit check: stand-ins vs printed parts (overlaps > 0.05 mm3) ---")
    rows = check_fit(parts, ghosts)
    print("none" if not rows else "\n".join(str(r) for r in rows))
    print("--- fit check: printed parts vs each other ---")
    rows2 = check_parts(parts)
    print("none" if not rows2 else "\n".join(str(r) for r in rows2))
    check_button(parts)
    check_funnel(parts)
    check_port_alignment(parts, ghosts)
    check_press_motion(parts)
    check_mic_clearance(parts, ghosts)
    check_carrier(parts)
    check_pads()
    print("--- without pads, for comparison ---")
    press_model()
    print("--- with the foam pads ---")
    press_model_pads()
    print("--- pads at zero stiffness (sanity check, must match the no-pad numbers) ---")
    press_model_pads(kpad=0.0)
    verify_positions(doc)
    if save:
        os.makedirs(OUT_DIR, exist_ok=True)
        p = os.path.join(OUT_DIR, "Chirp_handheld_v6.FCStd")
        doc.saveAs(p)
        print("saved", p)
    return doc, parts, ghosts, rows + rows2


def print_orientation(name, shape):
    """Orient a part for printing: shells face-down, others flat."""
    s = shape.copy()
    if name == "shell_front":
        s.rotate(V(0, 0, 0), V(1, 0, 0), 180)       # front face on the bed
    s.translate(V(0, 0, -s.BoundBox.ZMin))
    return s


def export_stl(parts, lin_defl=0.05):
    import MeshPart
    d = os.path.join(OUT_DIR, "stl")
    os.makedirs(d, exist_ok=True)
    for n, s in parts.items():
        p = print_orientation(n, s)
        m = MeshPart.meshFromShape(Shape=p, LinearDeflection=lin_defl,
                                   AngularDeflection=0.3)
        path = os.path.join(d, "chirp_v6_%s.stl" % n)
        m.write(path)
        print("wrote", path, "facets:", m.CountFacets)


# ============================================================ view helpers
# Spaced so every component is visible from a camera 20 degrees lower than isometric.
EXPLODE_DZ = {"shell_back": -36, "ghost_slide_switch": -22, "ghost_battery": -24,
              "ghost_feather": -12, "ghost_mic": -16, "switch_carrier": 4,
              "ghost_tact_switches": 15, "ghost_foam_pads": 15, "shell_front": 38,
              "cap_main": 54}


def explode(doc, dz=EXPLODE_DZ):
    """Offset parts along Z for an exploded view. Returns the saved placements."""
    saved = {o.Name: FreeCAD.Placement(o.Placement) for o in doc.Objects}
    for n, d in dz.items():
        o = doc.getObject(n)
        if o is not None:
            p = FreeCAD.Placement(saved[n])
            p.Base = p.Base + V(0, 0, d)
            o.Placement = p
    doc.recompute()
    return saved


def restore(doc, saved):
    """Put every object back exactly where it was before explode()."""
    for n, p in saved.items():
        o = doc.getObject(n)
        if o is not None:
            o.Placement = p
    doc.recompute()
