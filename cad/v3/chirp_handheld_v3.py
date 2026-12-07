# -*- coding: utf-8 -*-
"""
Chirp handheld dictation mic -- ITERATION 3 (one big button, one switch,
funnel mic port), Option B.

Changes from iteration 2 (../v2):
  * ONE tactile switch, centred under the big button. The button works like a
    big plunger with the front-wall opening as its pivot, so a press anywhere
    registers, at roughly half the force of the two-switch layout.
  * The mic opening is one smooth horn-shaped funnel instead of a port with a
    recess around it.
Wispr Flow's own double-tap on push-to-talk starts hands-free, so one button
covers both functions.

Run inside FreeCAD (exec this file, then call build()).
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

DOC_NAME = "Chirp_v3"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))     # this script's own folder

# ----------------------------------------------------------------- case
W = 36.0              # outer width
L = 80.0              # outer length (hard limit 101.6)
WALL = 2.0
R_CORNER = 6.0        # vertical corner radius
R_EDGE = 2.5          # fillet on front/back perimeter
SPLIT_Z = 12.0        # parting plane between back and front shell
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
SEAT_TOP = 6.0                             # screw-head seat height, top posts

MIC_YC = L - WALL - 0.6 - MIC_L / 2.0      # 69.05
MIC_Z1 = FRONT_IN - GASKET_T
MIC_Z0 = MIC_Z1 - MIC_T

# ---- one big button over ONE switch (iteration 3)
SW_Y = [33.0]                              # the single tactile switch, under the button centre
BIG_W, BIG_L, BIG_R = 20.0, 36.0, 8.0      # button size and corner radius
BIG_YC = 33.0                              # button centre = switch position
BIG_HOLE_CLR = 0.4                         # clearance per side in the front wall
BIG_FLANGE_EXTRA = 1.5                     # flange overhang per side (retains the cap)
BIG_TOP_FILLET = 1.0

CARR_X = 15.8
CARR_Y0, CARR_Y1 = 22.0, 44.0              # one switch needs a shorter carrier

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

    # ledges that carry the switch carrier
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (W / 2 - WALL - 1.5), sx * (W / 2 - WALL + 0.5)))
        adds.append(box(x0, x1, CARR_Y0, CARR_Y1, CARR_Z0 - 1.2, CARR_Z0))

    # mic pocket ribs
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (MIC_W / 2 + 0.25), sx * (MIC_W / 2 + 1.3)))
        adds.append(box(x0, x1, MIC_YC - 5, MIC_YC + 5, MIC_Z0 - 0.3, FRONT_IN + 0.5))
    ystop = MIC_YC - MIC_L / 2 - 0.25
    adds.append(box(-4, 4, ystop - 1.0, ystop, MIC_Z0 - 0.3, FRONT_IN + 0.5))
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
    c = fuse(c, *posts)
    slots = [box(sx * 12 - 1.5, sx * 12 + 1.5, BIG_YC - 4.0, BIG_YC + 4.0,
                 CARR_Z0 - 1, CARR_Z1 + 1) for sx in (-1, 1)]
    return cut(c, *slots)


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
    g["ghost_mic"] = box(-MIC_W / 2, MIC_W / 2, MIC_YC - MIC_L / 2, MIC_YC + MIC_L / 2,
                         MIC_Z0, MIC_Z1)
    sw = []
    for y in SW_Y:
        body = box(-SW_BODY / 2, SW_BODY / 2, y - SW_BODY / 2, y + SW_BODY / 2,
                   CARR_Z1, CARR_Z1 + SW_H - SW_PLUNGER_H)
        plunger = cyl(0, y, CARR_Z1 + SW_H - SW_PLUNGER_H, CARR_Z1 + SW_H, 3.5)
        sw += [body, plunger]
    g["ghost_tact_switches"] = fuse(sw[0], *sw[1:])
    g["ghost_slide_switch"] = box(12.1, 12.1 + SS_W, SS_YC - SS_L / 2, SS_YC + SS_L / 2,
                                  SS_Z0, SS_Z0 + SS_H)
    return g


# ===================================================================== build
COLORS = {
    "shell_back": (0.25, 0.30, 0.38), "shell_front": (0.55, 0.60, 0.68),
    "switch_carrier": (0.9, 0.7, 0.2), "cap_main": (0.85, 0.15, 0.15),
}
GHOST_COLORS = {
    "ghost_feather": (0.1, 0.55, 0.25), "ghost_battery": (0.9, 0.9, 0.9),
    "ghost_mic": (0.2, 0.2, 0.2), "ghost_tact_switches": (0.1, 0.1, 0.1),
    "ghost_slide_switch": (0.5, 0.2, 0.7),
}


def make_parts():
    back, front = make_shells()
    return {
        "shell_back": build_back(back),
        "shell_front": build_front(front),
        "switch_carrier": make_carrier(),
        "cap_main": make_big_cap(),
    }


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
        add(doc, n, s, GHOST_COLORS[n], 60)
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
    press_model()
    verify_positions(doc)
    if save:
        os.makedirs(OUT_DIR, exist_ok=True)
        p = os.path.join(OUT_DIR, "Chirp_handheld_v3.FCStd")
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
        path = os.path.join(d, "chirp_v3_%s.stl" % n)
        m.write(path)
        print("wrote", path, "facets:", m.CountFacets)


# ============================================================ view helpers
EXPLODE_DZ = {"shell_back": -34, "ghost_slide_switch": -34, "ghost_battery": -20,
              "ghost_feather": -8, "switch_carrier": 8, "ghost_tact_switches": 14,
              "ghost_mic": 22, "shell_front": 34, "cap_main": 48}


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
