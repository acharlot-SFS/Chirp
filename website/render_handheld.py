"""Draws src/img/handheld.png, the closed handheld, from the case's CAD model.

    1. "C:\\Program Files\\FreeCAD 1.1\\bin\\freecadcmd.exe" website\\render_handheld.py
    2. python website\\render_handheld.py                          (needs numpy and Pillow)

Step 1 reads the FreeCAD model (without changing it) and leaves the meshes in a temporary file; step 2 draws them.
Only needed again if the case or its colours change.
"""
import math
import os
import pickle
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL = HERE.parent / "cad" / "v7" / "Chirp_handheld_v7.FCStd"
MESH = Path(tempfile.gettempdir()) / "chirp_handheld_mesh.pkl"
OUT = HERE / "src" / "img" / "handheld.png"

# the parts that can be seen once the case is closed, with the colours of the exploded view
COLOURS = {
    "shell_front": (0.55, 0.60, 0.68), "shell_back": (0.25, 0.30, 0.38),
    "cap_upper": (0.85, 0.15, 0.15), "cap_lower": (0.85, 0.15, 0.15),
    "ghost_slide_switch": (0.10, 0.10, 0.12), "ref_feather_usb_c": (0.72, 0.74, 0.76),
    "ref_mic_pcb": (0.06, 0.06, 0.07),
}


def export():
    import shutil

    import FreeCAD
    copy = Path(tempfile.gettempdir()) / "chirp_handheld_render.FCStd"
    shutil.copyfile(MODEL, copy)
    doc = FreeCAD.openDocument(str(copy))
    out = {}
    for name in COLOURS:
        faces = []
        for face in doc.getObject(name).Shape.Faces:
            points, triangles = face.tessellate(0.02)
            faces.append(([(p.x, p.y, p.z) for p in points], [tuple(t) for t in triangles]))
        out[name] = faces
    with open(MESH, "wb") as f:
        pickle.dump(out, f)
    print("meshes written to", MESH)


def draw(width=1500, height=1100, samples=3, yaw=33.0, pitch=40.0, roll=-24.0):
    import numpy as np
    from PIL import Image, ImageFilter

    with open(MESH, "rb") as f:
        parts = pickle.load(f)
    W, H = width * samples, height * samples

    # camera: looking down at the handheld lying on its back, USB end toward the viewer
    y, p = math.radians(yaw), math.radians(pitch)
    to_eye = np.array([math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p)])
    right = np.cross([0, 0, 1], to_eye)
    right /= np.linalg.norm(right)
    up = np.cross(to_eye, right)
    r = math.radians(roll)
    right, up = right * math.cos(r) + up * math.sin(r), up * math.cos(r) - right * math.sin(r)
    centre = np.array([0.0, 40.0, 12.0])
    distance = 420.0

    meshes = []
    for name, faces in parts.items():
        for points, triangles in faces:
            if triangles:
                meshes.append((np.array(points), np.array(triangles), np.array(COLOURS[name])))

    def project(points):
        rel = points - centre
        depth = distance - rel @ to_eye
        return np.stack([rel @ right, -(rel @ up)], axis=1) / depth[:, None] * distance, depth

    flat = np.concatenate([project(v)[0] for v, _, _ in meshes])
    low, high = flat.min(axis=0), flat.max(axis=0)
    scale = 0.86 * min(W / (high[0] - low[0]), H / (high[1] - low[1]))
    shift = np.array([W, H]) / 2 - (low + high) / 2 * scale

    def screen(points):
        xy, depth = project(points)
        return xy * scale + shift, depth

    def pixels_of(a, b, c):
        """The pixels inside a triangle and their weights."""
        x0, y0 = max(int(min(a[0], b[0], c[0])), 0), max(int(min(a[1], b[1], c[1])), 0)
        x1, y1 = min(int(max(a[0], b[0], c[0])) + 1, W - 1), min(int(max(a[1], b[1], c[1])) + 1, H - 1)
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if x1 < x0 or y1 < y0 or abs(area) < 1e-9:
            return None
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        wa = ((b[0] - gx) * (c[1] - gy) - (b[1] - gy) * (c[0] - gx)) / area
        wb = ((c[0] - gx) * (a[1] - gy) - (c[1] - gy) * (a[0] - gx)) / area
        wc = 1 - wa - wb
        inside = (wa >= -1e-6) & (wb >= -1e-6) & (wc >= -1e-6)
        if not inside.any():
            return None
        return ((gy[inside] - 0.5).astype(int), (gx[inside] - 0.5).astype(int),
                np.stack([wa[inside], wb[inside], wc[inside]], axis=1))

    depth_buffer = np.full((H, W), np.inf)
    colour = np.zeros((H, W, 3))

    def unit(v):
        return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)

    key = unit(np.array([-0.45, -0.25, 0.86]))
    fill = unit(np.array([0.8, -0.5, 0.25]))
    half = unit(key + to_eye)

    for vertices, triangles, base in meshes:
        xy, depth = screen(vertices)
        # smooth normals within one CAD face, sharp between faces
        a, b, c = (vertices[triangles[:, i]] for i in range(3))
        face_normals = np.cross(b - a, c - a)
        normals = np.zeros_like(vertices)
        for i in range(3):
            np.add.at(normals, triangles[:, i], face_normals)
        normals = unit(normals)
        normals[(normals @ to_eye) < 0] *= -1
        linear = base ** 2.2
        for tri in triangles:
            found = pixels_of(*xy[tri])
            if found is None:
                continue
            rows, cols, weights = found
            z = 1 / (weights @ (1 / depth[tri]))
            nearer = z < depth_buffer[rows, cols]
            if not nearer.any():
                continue
            rows, cols, weights, z = rows[nearer], cols[nearer], weights[nearer], z[nearer]
            n = unit(weights @ normals[tri])
            sky = 0.30 + 0.22 * n[:, 2]
            light = sky + 0.78 * np.clip(n @ key, 0, None) + 0.22 * np.clip(n @ fill, 0, None)
            shine = 0.10 * np.clip(n @ half, 0, None) ** 40
            depth_buffer[rows, cols] = z
            colour[rows, cols] = linear * light[:, None] + shine[:, None]

    covered = np.isfinite(depth_buffer)

    # a little shade where something nearer stands close by: seams, button wells, the microphone hole
    z = np.where(covered, depth_buffer, depth_buffer[covered].max() + 50)
    shade = np.zeros_like(z)
    reach = [3, 7, 13]
    for radius in reach:
        for k in range(8):
            angle = k * math.pi / 4
            dx, dy = round(radius * samples * math.cos(angle)), round(radius * samples * math.sin(angle))
            across = (np.roll(z, (dy, dx), (0, 1)) + np.roll(z, (-dy, -dx), (0, 1))) / 2
            shade += np.clip((z - across) / 2.5, 0, 1)
    shade = np.clip(1 - 1.6 * shade / (8 * len(reach)), 0.45, 1)
    colour *= shade[:, :, None]

    rgb = np.clip(colour, 0, 1) ** (1 / 2.2)
    body = Image.fromarray(np.dstack([rgb * 255, covered * 255]).astype(np.uint8), "RGBA")

    # the shadow on the table: the case's outline flattened onto it, blurred twice
    mask = np.zeros((H, W), np.uint8)
    for vertices, triangles, _ in meshes:
        flattened = vertices.copy()
        flattened[:, 0] += flattened[:, 2] * 0.25
        flattened[:, 1] += flattened[:, 2] * 0.14
        flattened[:, 2] = 0
        xy, _d = screen(flattened)
        for tri in triangles:
            found = pixels_of(*xy[tri])
            if found is not None:
                mask[found[0], found[1]] = 255
    base_mask = Image.fromarray(mask, "L")
    soft = np.array(base_mask.filter(ImageFilter.GaussianBlur(16 * samples)), float)
    tight = np.array(base_mask.filter(ImageFilter.GaussianBlur(4 * samples)), float)
    alpha = np.clip(soft * 0.24 + tight * 0.16, 0, 255).astype(np.uint8)
    shadow = Image.fromarray(np.dstack([np.zeros((H, W, 3), np.uint8), alpha]), "RGBA")

    picture = Image.alpha_composite(shadow, body).resize((width, height), Image.LANCZOS)
    box = picture.getchannel("A").point(lambda v: 255 if v > 2 else 0).getbbox()
    pad = 16
    picture = picture.crop((max(box[0] - pad, 0), max(box[1] - pad, 0),
                            min(box[2] + pad, width), min(box[3] + pad, height)))
    OUT.parent.mkdir(exist_ok=True)
    picture.save(OUT, optimize=True)
    print(OUT, picture.size)


try:
    import FreeCAD  # noqa: F401
    inside_freecad = True
except ImportError:
    inside_freecad = False

if inside_freecad:
    export()
elif __name__ == "__main__":
    if not MESH.exists():
        sys.exit(__doc__)
    draw()
