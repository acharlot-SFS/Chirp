# -*- coding: utf-8 -*-
"""
Chirp handheld dictation mic -- ITERATION 7 (built from iteration 6.2), Option B.

Changes from v6.2 (../v6.2):
  * The Feather stand-in is rebuilt from Adafruit's 3D model (product 5323): it now has the
    STEMMA QT port (4.3 mm tall, the one that stopped the carrier sitting flat), the LiPo
    socket, the board's two buttons, and the real USB-C, module and shield heights.
  * The switch carrier has a 6.9 x 4.35 mm notch where the STEMMA QT port is.
  * The buttons are 14.5 mm long (were 16), so the lower switch moves 2.25 mm toward the mic
    and its whole body sits on the plate beyond the notch. The upper switch moves 0.75 mm.
  * The 8 small locating posts around the two switches are gone: the switches are glued flat.
    The big foam pedestals stay.
  * The mic funnel is now a straight cone, 5.4 mm at the face (was a 10 mm horn), so the lid
    prints face down without supports: no wall is steeper than 40 degrees from the vertical.
  * The carrier keeps its v6.2 length and position, so the back shell is unchanged.
Reprint: switch carrier, front shell (lid) and the two buttons. The back shell is the v6.2 part.

Run inside FreeCAD or FreeCADCmd (run this file, then call build()).
All dimensions are millimetres. Coordinates:
    X = width  (centred, -W/2 .. +W/2)
    Y = length (0 = USB-C end, L = mic end)
    Z = thickness (0 = back face, T = front face with buttons and mic port)

Printable parts : shell_back, shell_front, switch_carrier, cap_upper, cap_lower
                  (the two caps are the same part; "upper" is the mic end)
Ghost parts     : stand-ins for the bought components (fit checking only)

Values marked ASSUMED are not confirmed from a datasheet or a real board.
Re-measure them when the parts arrive and rebuild.
"""
import math
import os
import FreeCAD
import Part
from FreeCAD import Vector as V

DOC_NAME = "Chirp_v7"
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
HOLE_D = 2.5                      # USB-end screw holes (plated)
# Far-end holes: plain 2.2 mm, from Adafruit's PCB file. 9.525 mm on the header side (left in
# the case), 9.588 mm on the other side: not the +/-8.89 mm of the USB-end holes.
HOLE_FAR_X = (-9.525, 9.588)
HOLE_FAR_D = 2.2
PEG_D = 1.6                       # v6.2 (v6.1: 2.3 mm). 0.3 mm of slack all round in the hole
PEG_TIP_D, PEG_TIP_H = 1.0, 0.4   # tapered tip to guide it into the hole
OLD_PEG_D, OLD_PEG_X = 2.3, 8.89  # v6.1 values, kept only to show the check that failed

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
FUNNEL_D = 5.4                    # mouth diameter at the front face (v6.2: 10.0 horn)
FUNNEL_THROAT_LEN = 0.2           # short straight bore above the inner face
FUNNEL_OVERSHOOT = 0.4            # the cone runs 0.4 past the face so the cut is clean
FUNNEL_MAX_DEG = 40.0             # steepest wall allowed, from the vertical, to print face down without supports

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
FLANGE_T = 1.0                             # sets the front wall height (FRONT_IN); the cap flange itself is FLANGE_SHAVE thinner
FLANGE_SHAVE = 0.25                        # v7: the whole underside of each cap is this much higher, so it hangs clear of the plunger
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
CAP_PROUD = 1.2                            # each button stands proud by this much

# --------------------------------------------------- layout in plan
YF0 = 2.6                                  # USB-C face of the Feather
PCB_Y0 = YF0 + USBC_OVERHANG
PCB_L = FEATHER_L - USBC_OVERHANG
HOLE_LO_Y = PCB_Y0 + 2.54
HOLE_HI_Y = PCB_Y0 + PCB_L - 2.54

# Real parts of the Feather, from Adafruit's 3D model (product 5323, measured 2026-12-05).
# X is in case coordinates; Y is measured from the board's USB-C end edge (add PCB_Y0);
# heights are above the PCB top.
USBC_X, USBC_Y0, USBC_Y1, USBC_ABOVE = 4.47, -1.08, 6.82, 3.22
SLAB_X, SLAB_Y0, SLAB_Y1, SLAB_ABOVE = 7.7, 30.64, 51.14, 0.80         # module PCB with its antenna end
SHIELD_X, SHIELD_Y0, SHIELD_Y1, SHIELD_ABOVE = 7.0, 31.14, 44.69, 2.55  # module shield can
PORT_X0, PORT_X1, PORT_Y0, PORT_Y1, PORT_ABOVE = -2.96, 3.04, 20.90, 23.80, 4.30   # STEMMA QT port
SOCK_X0, SOCK_X1, SOCK_Y0, SOCK_Y1, SOCK_ABOVE = -11.14, -3.54, 6.97, 14.87, 4.80  # LiPo plug socket
TACT_X = ((4.67, 7.91), (4.60, 7.84))                                  # the board's own two buttons
TACT_Y = ((8.55, 13.04), (18.71, 23.20))
TACT_ABOVE = 2.51

# Notch in the switch carrier over the STEMMA QT port (v7)
NOTCH_CLR = 0.4                       # clear of the port at its end
NOTCH_X = 3.45                        # half-width: the port is -2.96..+3.04, so 0.49 / 0.41 each side
NOTCH_Y1 = PCB_Y0 + PORT_Y1 + NOTCH_CLR   # 28.3
TOP_SCREWS = [(-11.0, 71.5), (11.0, 71.5)]
SEAT_LO = 6.5                              # screw-head seat height, lower posts
SEAT_TOP = 8.0                             # screw-head seat height, top posts (6.0 in v4; +2 for the 14 mm split)

MIC_YC = L - WALL - 0.6 - MIC_L / 2.0      # 69.05
MIC_Z1 = FRONT_IN - GASKET_T
MIC_Z0 = MIC_Z1 - MIC_T

# ---- two buttons (v5.1): the v5 button outline split across its length
BIG_W, BIG_R = 20.0, 8.0      # outline of the pair (= the v5 button) and its corner radius
BTN_GAP = 4.0                              # between the two bodies: 3.2 mm front-wall bridge, 1 mm between flanges
BTN_L = 14.5                               # length of each button (v5.1 to v6.2: 16)
BIG_L = 2 * BTN_L + BTN_GAP                # outline of the pair: 33 mm (was 36)
BTN_R_IN = 2.5                             # corner radius on the two ends that face each other
BIG_FLANGE_EXTRA = 1.5                     # flange overhang per side (retains the cap)
# ---- iteration 6: the button assembly sits as far toward the mic as the mic board allows.
# The first thing in the way is the lid's mic end stop (the rib just below the board).
MIC_STOP_Y0 = MIC_YC - MIC_L / 2.0 - 0.25 - 1.0      # lower face of that rib (59.45)
BTN_MIC_CLR = 0.5                                    # gap from the button flange to the rib
BIG_YC = (MIC_STOP_Y0 - BTN_MIC_CLR - BIG_FLANGE_EXTRA - BIG_L / 2.0)     # 39.45 (33.0 in v5.1)
SHIFT = BIG_YC - 33.0                                # how far everything moved from v5.1
BUTTON_NAMES = ("lower", "upper")          # lower = USB-C end, upper = mic end
BUTTON_YC = {"lower": BIG_YC - (BTN_GAP + BTN_L) / 2.0,       # 29.45
             "upper": BIG_YC + (BTN_GAP + BTN_L) / 2.0}       # 49.45
SW_Y = [BUTTON_YC[n] for n in BUTTON_NAMES]  # one tactile switch under each button centre
BIG_HOLE_CLR = 0.4                         # clearance per side in the front wall
BIG_TOP_FILLET = 1.0

# ---- foam pads on pedestals, now left and right of each switch (two per button)
PAD_X = 8.2                 # pads sit at x = +/-PAD_X, level with their switch
PAD_T = 1.0                 # foam thickness, uncompressed (the foam bought is 1.0 mm; v7 first built for 2.0)
PAD_SIZE = 3.0              # foam square; 3 to 4 mm fits the pocket, trim to tune
PED_DROP = 0.5              # later v7 change: pedestal tops AND pocket floors sit this much lower; pocket depth unchanged (0.25)
PAD_PRELOAD = 0.1 - PED_DROP    # foam squeeze at rest. Negative = the foam top sits that far BELOW the cap (air gap, no preload)
STOP_GAP = 0.65 + PED_DROP      # cap travel until the flange meets the pedestal rim (0.65 before the lowering, 0.6 before the 0.25 shave)
PED_X, PED_Y = 6.6, 5.0     # pedestal footprint (x 4.9 to 11.5). v7: 5.0 long (was 8.0), just the 4.2 pocket plus a 0.4 wall,
                            # so its end is nearer the plunger and an end-of-button press can still reach the click
POCKET = 4.2                # foam pocket
PAD_K = 0.5                 # ASSUMED stiffness per pad, N/mm: 0.25 for 2 mm of this foam, doubled for 1 mm
Z_FLANGE_UNDER = FRONT_IN - FLANGE_T + FLANGE_SHAVE      # 20.45 (20.20 before the shave)
FREE_GAP = Z_FLANGE_UNDER - (CARR_Z1 + SW_H)             # air between the plunger tip and the cap at rest: 0.25
Z_RIM = Z_FLANGE_UNDER - STOP_GAP
Z_FLOOR = Z_FLANGE_UNDER + PAD_PRELOAD - PAD_T


def pad_positions():
    return [(sx * PAD_X, y) for y in SW_Y for sx in (-1, 1)]


CARR_X = 15.8
CARR_Y0, CARR_Y1 = 23.95, 54.95            # v7: fixed at the v6.2 values (they used to follow the buttons), so the back shell ledges stay the same
CARR_END_GAP = 0.3                         # lengthways play each end, between carrier and lid stop
CARR_TOP_GAP = 0.2                         # lift play, between carrier top face and lid stopper
STOP_X0 = 12.4                             # stoppers sit at |x| 12.4 .. wall (foam pedestals end at 11.5)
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


def button_outline(name, grow, z0, z1):
    """Plan outline of one of the two buttons, grown by `grow` on every side, as a prism
    from z0 to z1. The outer end keeps the v5 corner radius; the end that faces the other
    button has the small radius."""
    yc = BUTTON_YC[name]
    y0, y1 = yc - BTN_L / 2.0 - grow, yc + BTN_L / 2.0 + grow
    y_end, y_mid = (y0, y1) if name == "lower" else (y1, y0)
    s = box(-(BIG_W / 2.0 + grow), BIG_W / 2.0 + grow, y0, y1, z0, z1)

    def corner_edges(shape, y):
        return [e for e in shape.Edges
                if abs(e.Vertexes[0].Z - e.Vertexes[-1].Z) > 1e-6
                and all(abs(v.Y - y) < 1e-6 for v in e.Vertexes)]

    s = s.makeFillet(BIG_R + grow, corner_edges(s, y_end))
    return s.makeFillet(BTN_R_IN + grow, corner_edges(s, y_mid))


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
    switch posts and pedestals (x within +/-11.5) and of the cap flanges (x within +/-11.5)."""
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
    upper = [(x, HOLE_HI_Y) for x in HOLE_FAR_X]

    adds = []
    for x, y in lower:
        adds.append(cyl(x, y, WALL - 0.5, PCB_Z0, 6.0))           # screw post
    for x, y in upper:
        adds.append(cyl(x, y, WALL - 0.5, PCB_Z0, 5.0))           # locating pin base
        adds.append(cyl(x, y, PCB_Z0 - 0.1, PCB_Z1, PEG_D))        # peg through the PCB hole
        adds.append(Part.makeCone(PEG_D / 2.0, PEG_TIP_D / 2.0, PEG_TIP_H, V(x, y, PCB_Z1), V(0, 0, 1)))   # tapered tip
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
    # the two button openings; the wall left between them is the bridge
    cuts += [button_outline(n, BIG_HOLE_CLR, FRONT_IN - 0.5, T + 1) for n in BUTTON_NAMES]
    cuts.append(funnel_cutter())
    cuts.append(usb_slot())
    return cut(front, *cuts)


def make_carrier():
    c = box(-CARR_X, CARR_X, CARR_Y0, CARR_Y1, CARR_Z0, CARR_Z1)
    peds = [box(x - PED_X / 2, x + PED_X / 2, y - PED_Y / 2, y + PED_Y / 2,
                CARR_Z1 - 0.01, Z_RIM) for x, y in pad_positions()]
    c = fuse(c, *peds)                                  # v7: no small switch posts, the switches are glued
    slots = [box(sx * 12 - 1.5, sx * 12 + 1.5, BIG_YC - 4.0, BIG_YC + 4.0,
                 CARR_Z0 - 1, CARR_Z1 + 1) for sx in (-1, 1)]
    pockets = [box(x - POCKET / 2, x + POCKET / 2, y - POCKET / 2, y + POCKET / 2,
                   Z_FLOOR, Z_RIM + 1) for x, y in pad_positions()]
    notch = box(-NOTCH_X, NOTCH_X, CARR_Y0 - 1.0, NOTCH_Y1, CARR_Z0 - 1.0, CARR_Z1 + 1.0)
    return cut(c, notch, *slots, *pockets)


def funnel_dims():
    """Straight cone (v7): a short bore above the inner face, then a cone out to the face.
    Returns throat r, mouth r, throat-end z, depth of the cone, slope (radius gained per mm)."""
    r_t, r_f = MIC_PORT_D / 2.0, FUNNEL_D / 2.0
    z_c = FRONT_IN + FUNNEL_THROAT_LEN
    depth = T - z_c
    return r_t, r_f, z_c, depth, (r_f - r_t) / depth


def funnel_cutter():
    """Cone-shaped mic opening, revolved about the port axis at (0, MIC_YC)."""
    r_t, r_f, z_c, depth, slope = funnel_dims()
    z_top = T + FUNNEL_OVERSHOOT
    r_top = r_t + slope * (z_top - z_c)
    z_bot = FRONT_IN - 0.5
    pts = [V(0, MIC_YC, z_bot), V(r_t, MIC_YC, z_bot), V(r_t, MIC_YC, z_c),
           V(r_top, MIC_YC, z_top), V(0, MIC_YC, z_top), V(0, MIC_YC, z_bot)]
    return Part.Face(Part.makePolygon(pts)).revolve(V(0, MIC_YC, 0), V(0, 0, 1), 360)


def make_cap(name):
    """One of the two buttons. Its flat underside rests on its switch plunger; the
    flange keeps it from falling out of the front."""
    top = T + CAP_PROUD
    flange = button_outline(name, BIG_FLANGE_EXTRA, Z_FLANGE_UNDER, FRONT_IN)
    body = button_outline(name, 0.0, FRONT_IN - 0.01, top)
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


def stemma_port():
    """The Feather's STEMMA QT connector: the one tall part that sits under the switch carrier."""
    return box(PORT_X0, PORT_X1, PCB_Y0 + PORT_Y0, PCB_Y0 + PORT_Y1, PCB_Z1, PCB_Z1 + PORT_ABOVE)


def make_ghosts():
    g = {}
    # Feather: PCB with mounting holes, USB-C receptacle, module block
    pcb = box(-FEATHER_W / 2, FEATHER_W / 2, PCB_Y0, PCB_Y0 + PCB_L, PCB_Z0, PCB_Z1)
    for sx in (-1, 1):
        pcb = pcb.cut(cyl(sx * HOLE_DX, HOLE_LO_Y, PCB_Z0 - 1, PCB_Z1 + 1, HOLE_D))
    for x in HOLE_FAR_X:
        pcb = pcb.cut(cyl(x, HOLE_HI_Y, PCB_Z0 - 1, PCB_Z1 + 1, HOLE_FAR_D))
    # v7: the real parts, from Adafruit's 3D model (see the constants after HOLE_HI_Y)
    usbc = box(-USBC_X, USBC_X, PCB_Y0 + USBC_Y0, PCB_Y0 + USBC_Y1, PCB_Z1, PCB_Z1 + USBC_ABOVE)
    slab = box(-SLAB_X, SLAB_X, PCB_Y0 + SLAB_Y0, PCB_Y0 + SLAB_Y1, PCB_Z1, PCB_Z1 + SLAB_ABOVE)
    shield = box(-SHIELD_X, SHIELD_X, PCB_Y0 + SHIELD_Y0, PCB_Y0 + SHIELD_Y1, PCB_Z1, PCB_Z1 + SHIELD_ABOVE)
    sock = box(SOCK_X0, SOCK_X1, PCB_Y0 + SOCK_Y0, PCB_Y0 + SOCK_Y1, PCB_Z1, PCB_Z1 + SOCK_ABOVE)
    tacts = [box(x0, x1, PCB_Y0 + y0, PCB_Y0 + y1, PCB_Z1, PCB_Z1 + TACT_ABOVE)
             for (x0, x1), (y0, y1) in zip(TACT_X, TACT_Y)]
    g["ghost_feather"] = fuse(pcb, usbc, slab, shield, sock, stemma_port(), *tacts)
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
    # foam pads: squeezed to the flange underside when there is preload, full thickness when there is an air gap
    foam_top = Z_FLOOR + PAD_T - max(PAD_PRELOAD, 0.0)
    foam = [box(x - PAD_SIZE / 2, x + PAD_SIZE / 2, y - PAD_SIZE / 2, y + PAD_SIZE / 2,
                Z_FLOOR, foam_top) for x, y in pad_positions()]
    g["ghost_foam_pads"] = fuse(foam[0], *foam[1:])
    return g


# ===================================================================== build
COLORS = {
    "shell_back": (0.25, 0.30, 0.38), "shell_front": (0.55, 0.60, 0.68),
    "switch_carrier": (0.9, 0.7, 0.2), "cap_upper": (0.85, 0.15, 0.15),
    "cap_lower": (0.85, 0.15, 0.15),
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
        "cap_upper": make_cap("upper"),
        "cap_lower": make_cap("lower"),
    }


def make_dummy_block(features=True):
    """Solid stand-in with the exact outer shape of the finished case: same
    36 x 80 x 23.2 mm body, rounded corners and edges, and the two raised buttons.
    No interior. With features=True the visible openings are kept as blind
    recesses (mic funnel, USB-C pocket, power-switch slot, back screw wells).
    Print it back face down, as modelled."""
    outer = rrect(-W / 2, W / 2, 0, L, 0, T, R_CORNER)
    edges = [e for e in outer.Edges
             if all(abs(v.Z) < 1e-6 for v in e.Vertexes)
             or all(abs(v.Z - T) < 1e-6 for v in e.Vertexes)]
    block = outer.makeFillet(R_EDGE, edges)

    top = T + CAP_PROUD
    for name in BUTTON_NAMES:
        pad = button_outline(name, 0.0, T - 0.5, top)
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
    print("finished case : %.1f x %.1f x %.1f mm (with the buttons standing proud)"
          % (env.XLength, env.YLength, env.ZLength))
    stray = sum(parts[n].cut(dummy).Volume
                for n in ("shell_back", "shell_front", "cap_upper", "cap_lower"))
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
    """Geometry of each button against its switch, and of the two against each other."""
    plunger_tip = CARR_Z1 + SW_H
    flange_under = Z_FLANGE_UNDER
    print("buttons: plunger tip Z=%.2f, flange underside Z=%.2f (gap %.2f mm; flange %.2f mm thick, shaved %.2f)"
          % (plunger_tip, flange_under, flange_under - plunger_tip, FRONT_IN - flange_under, FLANGE_SHAVE))
    for name in BUTTON_NAMES:
        cb = parts["cap_" + name].optimalBoundingBox(False)     # exact, not from the mesh
        print("   %-5s button: centre Y=%.2f (switch at Y=%.2f), %.1f x %.1f mm, stands proud %.1f mm"
              % (name, BUTTON_YC[name] if abs((cb.YMin + cb.YMax) / 2 - BUTTON_YC[name]) < 0.05
                 else (cb.YMin + cb.YMax) / 2, BUTTON_YC[name], BIG_W, BTN_L, cb.ZMax - T))
    # the two caps must be the same part, one turned 180 degrees
    turned = parts["cap_lower"].copy()
    turned.rotate(V(0, BIG_YC, 0), V(0, 0, 1), 180)
    diff = turned.cut(parts["cap_upper"]).Volume + parts["cap_upper"].cut(turned).Volume
    gap = parts["cap_lower"].distToShape(parts["cap_upper"])[0]
    bridge = BTN_GAP - 2 * BIG_HOLE_CLR
    front = parts["shell_front"]
    solid = all(front.isInside(V(x, BIG_YC, FRONT_IN + WALL / 2), 1e-6, True) for x in (-9.0, 0.0, 9.0))
    print("   caps identical when turned 180 deg: %s (difference %.4f mm3)" % (diff < 0.01, diff))
    print("   gap between the two caps %.2f mm; front-wall bridge %.1f mm wide, solid: %s"
          % (gap, bridge, solid))
    return diff < 0.01 and solid


def check_press_motion(parts):
    """Move each real cap as a press would and look for collisions (the switch is excluded,
    since its plunger is meant to give way)."""
    def overlap(a, b):
        return a.common(b).Volume > 0.01

    ok_all = True
    info = []
    print("press motion (moves the real caps, tests for overlap):")
    for name in BUTTON_NAMES:
        other = [n for n in BUTTON_NAMES if n != name][0]
        cap = parts["cap_" + name]
        front, carr, ocap = parts["shell_front"], parts["switch_carrier"], parts["cap_" + other]
        tests = []
        down = cap.copy()
        down.translate(V(0, 0, -(STOP_GAP - 0.02)))
        tests.append(("straight press clear to %.2f mm" % (STOP_GAP - 0.02),
                      not any(overlap(down, s) for s in (front, carr, ocap))))
        deeper = cap.copy()
        deeper.translate(V(0, 0, -(STOP_GAP + 0.05)))
        tests.append(("hard stop on the pedestals after %.2f mm" % STOP_GAP, overlap(deeper, carr)))
        # press at the very end: the flange edge at the other end is the pivot. The near pedestal rim
        # (farther from the pivot than the plunger) stops the tilt first, so find how far it can tilt.
        yc = BUTTON_YC[name]
        arm = BTN_L / 2.0 + BIG_FLANGE_EXTRA
        need = FREE_GAP + SW_TRAVEL            # cap travel over the plunger that the click needs
        for label, p in (("pressed at the +Y end", yc - arm), ("pressed at the -Y end", yc + arm)):
            def clear(deg):
                t = cap.copy()
                t.rotate(V(0, p, FRONT_IN), V(1, 0, 0), -deg if yc > p else deg)
                return not any(overlap(t, s) for s in (front, carr, ocap))
            lo, hi = 0.0, 12.0
            for _ in range(14):
                mid = (lo + hi) / 2.0
                if clear(mid):
                    lo = mid
                else:
                    hi = mid
            drop = arm * math.tan(math.radians(lo))
            reached = drop >= need
            tests.append(("tilts freely to 1 degree, %s" % label, clear(1.0)))
            info.append("%-5s %s: tilts %.1f deg before the rim stops it, so the plunger drops %.2f mm; the click needs %.2f mm: %s"
                        % (name, label, lo, drop, need, "reached" if reached else "SHORT by %.2f mm" % (need - drop)))
        for label, ok in tests:
            print("   %-5s %-45s %s" % (name, label, "OK" if ok else "WRONG"))
            ok_all = ok_all and ok
    for line in info:
        print("   end press: " + line)
    return ok_all


def check_pads():
    print("foam pads: %d at x=+/-%.1f, Y=%s; foam %.1f mm thick in a %.1f mm pocket"
          % (len(pad_positions()), PAD_X, " and ".join("%.1f" % y for y in SW_Y), PAD_T, POCKET))
    print("hard stop: flange meets the pedestal rim after %.2f mm of cap travel; the cap hangs %.2f mm above the plunger, "
          "so the plunger would be pushed %.2f mm; switch trips at %.2f mm"
          % (STOP_GAP, FREE_GAP, STOP_GAP - FREE_GAP, SW_TRAVEL))
    body_stop = Z_FLANGE_UNDER - (CARR_Z1 + SW_H - SW_PLUNGER_H)     # cap travel at which the flange meets the switch body
    if body_stop < STOP_GAP:
        print("   NOTE: the flange meets the switch BODY (plunger fully down) after %.2f mm of cap travel, before the rim does "
              "(%.2f mm). The plunger only protrudes %.1f mm, so the switch's own bottom-out is the real hard stop, not the "
              "pedestals: a hard press goes through the switch." % (body_stop, STOP_GAP, SW_PLUNGER_H))
    depth = Z_RIM - Z_FLOOR
    squeeze = (STOP_GAP + PAD_PRELOAD) / PAD_T
    if PAD_PRELOAD >= 0:
        where = "%.1f mm above the rest position of the flange underside (preloaded)" % PAD_PRELOAD
    else:
        where = ("%.2f mm BELOW the flange underside at rest (air gap: the foam only touches after %.2f mm of cap travel)"
                 % (-PAD_PRELOAD, -PAD_PRELOAD))
    print("foam pockets: floor z=%.2f, rim z=%.2f, so %.2f mm deep; foam top sits %s, squeezed %.0f%% at the hard stop"
          % (Z_FLOOR, Z_RIM, depth, where, 100 * squeeze))
    ok = abs((Z_FLOOR + PAD_T) - (Z_FLANGE_UNDER + PAD_PRELOAD)) < 1e-6 and depth >= 0.24
    print("   foam top vs flange underside at rest: %+.2f mm (negative = air gap), and the pocket is deep enough to locate the pad: %s"
          % (PAD_PRELOAD, "OK" if ok else "WRONG"))


def press_model_pads(kpad=PAD_K, fa=SW_FORCE_N, travel=SW_TRAVEL + FREE_GAP):
    """Trip force for one button (the two are mirror images). Its two foam pads are level
    with the switch, so a press away from the centre pivots on the far edge of the wall
    opening. Same simple rigid-button model as v4/v5."""
    ysw = BUTTON_YC["lower"]
    p_near = ysw - (BTN_L / 2 + BIG_HOLE_CLR)
    p_far = ysw + (BTN_L / 2 + BIG_HOLE_CLR)
    pad_force = 2 * kpad * max(0.0, travel + PAD_PRELOAD)      # both pads, when the switch has travelled (nothing until the foam touches)
    print("press model, one button: %.2f N / %.2f mm switch, %.2f N/mm per pad (assumed)"
          % (fa, travel, kpad))
    out = []
    for dy in (-BTN_L / 2, -4, 0, 4, BTN_L / 2):
        pivot = p_far if dy <= 0 else p_near
        f = (fa + pad_force) * abs(pivot - ysw) / abs(pivot - (ysw + dy))
        out.append(f)
        print("   press %+5.1f mm from the button centre : %.2f N" % (dy, f))
    tilt = math.degrees(travel / (BTN_L / 2 + BIG_HOLE_CLR))
    print("   force range %.2f to %.2f N; tilt at trip when pressed off centre %.2f deg"
          % (min(out), max(out), tilt))
    return out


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
    """Probe the front shell around the cone: shape, and the steepest wall for a face-down print."""
    r_t, r_f, z_c, depth, slope = funnel_dims()
    front = parts["shell_front"]

    def solid_at(r, z):
        return front.isInside(V(r, MIC_YC, z), 1e-6, True)

    def hole_r(z):
        lo, hi = 0.0, 8.0
        for _ in range(30):
            mid = (lo + hi) / 2.0
            if solid_at(mid, z):
                hi = mid
            else:
                lo = mid
        return (lo + hi) / 2.0

    # radius of the real hole at every 0.2 mm layer, from the inner face to the front face
    zs = [FRONT_IN + 0.05 + 0.2 * i for i in range(int((T - FRONT_IN - 0.1) / 0.2) + 1)]
    rs = [hole_r(z) for z in zs]
    steps = [(rs[i + 1] - rs[i]) / (zs[i + 1] - zs[i]) for i in range(len(zs) - 1)]
    steepest = math.degrees(math.atan(max(steps)))
    monotone = all(st > -0.01 for st in steps)
    tests = [
        ("throat is open", not solid_at(0.5, FRONT_IN + 0.1)),
        ("mouth is open just under the face", not solid_at(r_f - 0.3, T - 0.05)),
        ("face is solid just outside the mouth", solid_at(r_f + 0.3, T - 0.05)),
        ("wall beside the throat is solid", solid_at(r_t + 0.5, FRONT_IN + 0.1)),
        ("hole only widens toward the face (nothing hangs over it)", monotone),
        ("steepest wall %.1f deg from vertical (limit %.0f)" % (steepest, FUNNEL_MAX_DEG),
         steepest <= FUNNEL_MAX_DEG + 0.3),
    ]
    print("funnel: straight cone, mouth %.1f mm, throat %.1f mm, cone depth %.1f mm; printed face down the wall "
          "is %.1f deg from the vertical (%.1f deg from the bed); hole radius %.2f at the inner face, %.2f at the face"
          % (2 * r_f, 2 * r_t, depth, steepest, 90.0 - steepest, rs[0], rs[-1]))
    for label, ok in tests:
        print("   %-56s %s" % (label, "OK" if ok else "WRONG"))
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


def check_pegs(parts, ghosts):
    """The far-end pegs must sit inside the board's real holes with room to spare, and the stand-in
    board must be able to drop straight down onto the pegs and posts."""
    back, board = parts["shell_back"], ghosts["ghost_feather"]
    zm = PCB_Z0 + PCB_T / 2.0
    print("far-end pegs: %.1f mm (v6.1: %.1f mm) into %.1f mm holes at x = %s mm"
          % (PEG_D, OLD_PEG_D, HOLE_FAR_D, ", ".join("%+.3f" % x for x in HOLE_FAR_X)))
    tests = [("slack all round: %.2f mm" % ((HOLE_FAR_D - PEG_D) / 2.0), (HOLE_FAR_D - PEG_D) / 2.0 >= 0.25)]
    for x in HOLE_FAR_X:
        e = PEG_D / 2.0
        tests.append(("peg at %+.3f is solid, %.2f mm wide" % (x, PEG_D),
                      back.isInside(V(x, HOLE_HI_Y, zm), 1e-6, True)
                      and back.isInside(V(x + e - 0.05, HOLE_HI_Y, zm), 1e-6, True)
                      and not back.isInside(V(x + e + 0.05, HOLE_HI_Y, zm), 1e-6, True)
                      and not back.isInside(V(x - e - 0.05, HOLE_HI_Y, zm), 1e-6, True)))
        tests.append(("peg at %+.3f has a tapered tip" % x,
                      back.isInside(V(x, HOLE_HI_Y, PCB_Z1 + 0.3), 1e-6, True)
                      and not back.isInside(V(x + 0.7, HOLE_HI_Y, PCB_Z1 + 0.3), 1e-6, True)
                      and not back.isInside(V(x, HOLE_HI_Y, PCB_Z1 + PEG_TIP_H + 0.1), 1e-6, True)))
    # the v6.1 pegs against the real holes: this is the clash that stopped the board going on
    old = [cyl(sx * OLD_PEG_X, HOLE_HI_Y, PCB_Z0, PCB_Z1, OLD_PEG_D) for sx in (-1, 1)]
    clash = sum(o.common(board).Volume for o in old)
    print("   v6.1 pegs against the real holes: %.2f mm3 of peg inside the board (must be > 0 to show the bug)" % clash)
    tests.append(("v6.1 pegs really did clash with the board", clash > 0.5))
    drops = [5, 3, 2, 1, 0.5, 0.2, 0.0]
    free = True
    for dz in drops:
        b = board.copy()
        b.translate(V(0, 0, dz))
        free = free and back.common(b).Volume < 0.01
    tests.append(("board drops straight onto the pegs and posts", free))
    for label, ok in tests:
        print("   %-52s %s" % (label, "OK" if ok else "WRONG"))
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


def check_notch(parts, ghosts):
    """The carrier clears the STEMMA QT port, both switch bodies sit fully on plate, the small
    posts are gone and the foam pedestals are still there."""
    carr = parts["switch_carrier"]
    port = stemma_port()
    port_top = PCB_Z1 + PORT_ABOVE
    gap = port.distToShape(carr)[0]
    zm = (CARR_Z0 + CARR_Z1) / 2.0
    tests = [
        ("port top z=%.2f is %.2f mm above the carrier underside, so the notch is needed"
         % (port_top, port_top - CARR_Z0), port_top > CARR_Z0),
        ("port and carrier do not touch", port.common(carr).Volume < 0.001),
        ("nearest carrier surface is %.2f mm from the port" % gap, gap >= NOTCH_CLR - 0.02),
        ("notch is open at x=0, y=%.1f" % (CARR_Y0 + 1.0), not carr.isInside(V(0, CARR_Y0 + 1.0, zm), 1e-6, True)),
        ("plate is solid just past the notch end", carr.isInside(V(0, NOTCH_Y1 + 0.2, zm), 1e-6, True)),
        ("plate is solid beside the notch", carr.isInside(V(NOTCH_X + 0.3, CARR_Y0 + 1.0, zm), 1e-6, True)),
    ]
    for y in SW_Y:
        foot = box(-SW_BODY / 2, SW_BODY / 2, y - SW_BODY / 2, y + SW_BODY / 2, CARR_Z0 + 0.05, CARR_Z1 - 0.05)
        cover = carr.common(foot).Volume / foot.Volume
        tests.append(("switch at Y=%.2f: %.1f%% of its footprint is on plate" % (y, 100.0 * cover), cover > 0.999))
    margin = min(SW_Y) - SW_BODY / 2.0 - NOTCH_Y1
    tests.append(("lower switch body starts %.2f mm past the notch end" % margin, margin >= 0.3))
    no_posts = True
    for y in SW_Y:
        for sx in (-1, 1):
            for sy in (-1, 1):
                for xx in (3.7, 4.1):
                    if carr.isInside(V(sx * xx, y + sy * 3.7, CARR_Z1 + 0.5), 1e-6, True):
                        no_posts = False
    tests.append(("no small posts left around the switches", no_posts))
    peds = sum(1 for x, y in pad_positions() if carr.isInside(V(x + 2.7, y, CARR_Z1 + 1.0), 1e-6, True))
    tests.append(("foam pedestals still there (%d of 4)" % peds, peds == 4))
    # the other Feather parts under the carrier (module and its shield, the board's own buttons)
    tall = max(PCB_Z1 + a for a in (SLAB_ABOVE, SHIELD_ABOVE, TACT_ABOVE))
    tests.append(("other Feather parts under the carrier stay below it (tallest %.2f, underside %.1f)"
                  % (tall, CARR_Z0), tall < CARR_Z0 - 0.5))
    print("carrier notch: %.1f wide x %.2f deep, ends %.2f mm past the port; buttons %.1f mm long"
          % (2 * NOTCH_X, NOTCH_Y1 - CARR_Y0, NOTCH_CLR, BTN_L))
    for label, ok in tests:
        print("   %-70s %s" % (label, "OK" if ok else "WRONG"))
    return all(ok for _, ok in tests)


# ============================================================ detailed reference models
# Adafruit's own 3D models of the two boards (see ../reference/README.md). The box stand-ins above
# stay as the default so the script runs without them; when the STEP files are present they are
# added to the document in place of the boxes and checked against every printed part.
REF_DIR = os.path.join(os.path.dirname(OUT_DIR), "reference")
REF_FEATHER = os.path.join(REF_DIR, "adafruit_5323_feather_esp32_s3.step")
REF_MIC = os.path.join(REF_DIR, "adafruit_6049_i2s_mems_mic_breakout.step")
REF_FEATHER_HALF_W = 11.43            # half the real board width (22.86)
MIC_STEP_FACE = 0.053                 # the mic model's outer copper and mask layers lie this far below z = 0
MIC_STEP_CENTRE = (8.255, 6.35)       # board centre in the mic model (u, v) = half of 16.51 x 12.7
MIC_HOLE_D = 1.025                    # sound hole in the PCB
FEATHER_GROUPS = {                    # solid numbers in Adafruit's 5323 model
    "ref_feather_stemma_qt": (158, 152, 153, 154, 155, 156, 157),
    "ref_feather_lipo_socket": (14, 12, 13, 15, 16),
    "ref_feather_usb_c": (42,),
    "ref_feather_module": (44, 45, 46),
    "ref_feather_buttons": (39, 40),
}
REF_COLORS = {
    "ref_feather_stemma_qt": (0.95, 0.15, 0.15), "ref_feather_lipo_socket": (0.95, 0.55, 0.10),
    "ref_feather_usb_c": (0.75, 0.75, 0.78), "ref_feather_module": (0.35, 0.35, 0.40),
    "ref_feather_buttons": (0.10, 0.10, 0.10), "ref_feather_board": (0.10, 0.45, 0.22),
    "ref_mic_pcb": (0.08, 0.10, 0.18), "ref_mic_copper": (0.85, 0.68, 0.20),
    "ref_mic_can": (0.78, 0.78, 0.80), "ref_mic_parts": (0.30, 0.30, 0.30),
}


def reference_models_present():
    return os.path.exists(REF_FEATHER) and os.path.exists(REF_MIC)


def load_reference_feather():
    """Adafruit's model of the Feather, placed in the case: the model's x runs from the USB-C end,
    so case Y = PCB_Y0 + x, case X = 11.43 - y and case Z = PCB_Z0 + z. Returns the solids."""
    m = FreeCAD.Matrix()
    m.rotateZ(math.pi / 2.0)
    m.move(V(REF_FEATHER_HALF_W, PCB_Y0, PCB_Z0))
    out = []
    for s in Part.read(REF_FEATHER).Solids:
        c = s.copy()
        c.transformShape(m)
        out.append(c)
    return out


def load_reference_mic():
    """Adafruit's model of the mic breakout, placed as the stand-in is: the face with the sound hole
    on the gasket plane (MIC_Z1) looking at the funnel, the sound hole on the funnel axis, the pin
    row on the -X edge. The model has its parts on top (+z) and the hole's face at z = 0, so it is
    turned over (a 180 degree turn about the diagonal x = y) and its u, v become case Y, X.
    Returns (solid, tag) pairs, tag in pcb / copper / can / parts."""
    u0, v0 = MIC_STEP_CENTRE
    pl = FreeCAD.Placement(V(MIC_XC - v0, MIC_YC - u0, MIC_Z1 - MIC_STEP_FACE), FreeCAD.Rotation(V(1, 1, 0), 180))
    shape = Part.read(REF_MIC)
    biggest = max(range(len(shape.Solids)), key=lambda i: shape.Solids[i].Volume)
    out = []
    for i, s in enumerate(shape.Solids):
        b = s.BoundBox                                       # classify in the model's own frame
        if i == biggest:
            tag = "pcb"
        elif b.ZLength < 0.1:
            tag = "copper"
        elif (b.ZMin > 1.5 and abs((b.XMin + b.XMax) / 2 - u0) < 0.3 and abs((b.YMin + b.YMax) / 2 - 7.112) < 0.7
              and b.XLength > 2.4):
            tag = "can"
        else:
            tag = "parts"
        c = s.copy()
        c.transformShape(pl.toMatrix())
        out.append((c, tag))
    return out


def add_reference_models(doc):
    """Put the detailed Feather and mic board in the document and hide the box stand-ins they replace."""
    if not reference_models_present():
        print("reference STEP files not found in %s: keeping the box stand-ins" % REF_DIR)
        return False
    feather = load_reference_feather()
    grouped = set(i for v in FEATHER_GROUPS.values() for i in v)
    sets = {n: [feather[i] for i in idx] for n, idx in FEATHER_GROUPS.items()}
    sets["ref_feather_board"] = [s for i, s in enumerate(feather) if i not in grouped]
    for tag in ("pcb", "copper", "can", "parts"):
        sets["ref_mic_" + tag] = [s for s, t in load_reference_mic() if t == tag]
    for name, solids in sets.items():
        add(doc, name, Part.makeCompound(solids), REF_COLORS[name])
    for hidden in ("ghost_feather", "ghost_mic"):
        o = doc.getObject(hidden)
        if o is not None and FreeCAD.GuiUp:
            o.ViewObject.Visibility = False
    doc.recompute()
    return True


def check_reference_models(parts):
    """The detailed models against every printed part, and the real sound hole against the funnel."""
    if not reference_models_present():
        print("reference models: STEP files not found, skipped")
        return True
    feather = load_reference_feather()
    mic = load_reference_mic()
    tests = []
    for label, solids in (("Feather", feather), ("mic board", [s for s, _ in mic])):
        for pn in sorted(parts):
            ps = parts[pn]
            tot = sum(s.common(ps).Volume for s in solids if s.Volume > 0.002 and ps.BoundBox.intersect(s.BoundBox))
            tests.append(("detailed %-9s against %-15s overlap %.3f mm3" % (label, pn, tot), tot < 0.05))
    # the real sound hole: a cylindrical face of the right size in the mic PCB
    pcb = [s for s, t in mic if t == "pcb"][0]
    hole = None
    for f in pcb.Faces:
        if f.Surface.__class__.__name__ == "Cylinder" and abs(f.Surface.Radius - MIC_HOLE_D / 2.0) < 0.01:
            hole = f
    hx, hy = hole.CenterOfMass.x, hole.CenterOfMass.y
    off = math.hypot(hx - 0.0, hy - MIC_YC)
    margin = MIC_PORT_D / 2.0 - (off + MIC_HOLE_D / 2.0)
    slop = (MIC_W / 2.0 + 0.25) - MIC_W / 2.0
    front = parts["shell_front"]
    rod = cyl(hx, hy, MIC_Z1 - 1.5, T + 1.0, MIC_HOLE_D - 0.1)      # from the inner end of the 1.5 mm PCB hole out through the lid
    tests.append(("sound hole centre x=%+.3f y=%.3f; funnel axis x=0 y=%.2f; off by %.3f mm" % (hx, hy, MIC_YC, off), off < 0.05))
    tests.append(("hole edge is %.2f mm inside the %.1f mm throat; pocket lets the board shift %.2f mm sideways"
                  % (margin, MIC_PORT_D, slop), margin > slop + 0.3))
    tests.append(("straight sound path from the hole through the lid: blocked volume %.4f mm3" % rod.common(front).Volume,
                  rod.common(front).Volume < 0.001))
    tests.append(("the same path stays inside the PCB hole: blocked volume %.4f mm3" % rod.common(pcb).Volume,
                  rod.common(pcb).Volume < 0.001))
    print("detailed models (Adafruit 5323 Feather, 6049 mic breakout):")
    for label, ok in tests:
        print("   %-96s %s" % (label, "OK" if ok else "WRONG"))
    return all(ok for _, ok in tests)


def verify_positions(doc):
    """Each cap must be centred over its switch; every placement must be identity."""
    ok_all = True
    for name in BUTTON_NAMES:
        o = doc.getObject("cap_" + name)
        bb = o.Shape.optimalBoundingBox(False)
        cy, cx = (bb.YMin + bb.YMax) / 2.0, (bb.XMin + bb.XMax) / 2.0
        good = (abs(cy - BUTTON_YC[name]) < 0.1 and abs(cx) < 0.1
                and o.Placement.Base.Length < 1e-6)
        print("cap_%s centre X=%.2f Y=%.2f (want 0, %.1f)  %s"
              % (name, cx, cy, BUTTON_YC[name], "OK" if good else "WRONG"))
        ok_all = ok_all and good
    return ok_all


def build(save=True):
    parts = make_parts()
    ghosts = make_ghosts()
    doc = get_doc()
    for n, s in parts.items():
        add(doc, n, s, COLORS[n])
    for n, s in ghosts.items():
        add(doc, n, s, GHOST_COLORS[n], 0 if n in OPAQUE_GHOSTS else 60)
    add_reference_models(doc)         # Adafruit's detailed Feather and mic board, if the STEP files are there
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
    check_pegs(parts, ghosts)
    check_carrier(parts)
    check_notch(parts, ghosts)
    check_reference_models(parts)
    check_pads()
    print("--- without pads, for comparison ---")
    press_model_pads(kpad=0.0)
    print("--- with the foam pads ---")
    press_model_pads()
    verify_positions(doc)
    if save:
        os.makedirs(OUT_DIR, exist_ok=True)
        p = os.path.join(OUT_DIR, "Chirp_handheld_v7.FCStd")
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
    """Write one STL per printable part. The two caps are identical, so only one cap file
    is written: print it twice."""
    import MeshPart
    parts = dict(parts)
    if "cap_upper" in parts:
        parts.pop("cap_upper")
        parts["cap_print_2"] = parts.pop("cap_lower")
    d = os.path.join(OUT_DIR, "stl")
    os.makedirs(d, exist_ok=True)
    for n, s in parts.items():
        p = print_orientation(n, s)
        m = MeshPart.meshFromShape(Shape=p, LinearDeflection=lin_defl,
                                   AngularDeflection=0.3)
        path = os.path.join(d, "chirp_v7_%s.stl" % n)
        m.write(path)
        print("wrote", path, "facets:", m.CountFacets)


# ============================================================ view helpers
# Spaced so every component is visible from a camera 20 degrees lower than isometric.
EXPLODE_DZ = {"shell_back": -36, "ghost_slide_switch": -22, "ghost_battery": -24,
              "ghost_feather": -12, "ghost_mic": -16, "switch_carrier": 4,
              "ghost_tact_switches": 15, "ghost_foam_pads": 15, "shell_front": 38,
              "cap_upper": 54, "cap_lower": 54}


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
