"""Import a realistic cow model for the farmer check and the cow guide (assets/3d/cow-exam.glb).

Source model (not in Git, download it yourself, free Sketchfab account):
    "Cow" by Stephengury, https://sketchfab.com/3d-models/cow-cd0d161476d64a9ca80f059bff3ccddd
    licence CC BY 4.0 (http://creativecommons.org/licenses/by/4.0/): the author must be credited
    wherever the model is shown (done on the pages and in assets/3d/README.md).

What this script does, so the page can use the model:
  1. puts the cow in the site's frame: metres, x forward to the head, y up, z to her left,
     hooves on y = 0, height at the withers about 1.45 m;
  2. turns the texture into vertex colours (sRGB -> linear) and simplifies the body
     (about 247 000 -> FACES triangles) so it loads fast, also on a phone;
  3. splits the surface into named materials, one per exam zone, so a zone can be highlighted:
        Mouth (muzzle, lips)  Eyes  Feet (hooves, coronary band)  Udder (udder, teats)  Body
  4. writes assets/3d/cow-exam.glb and assets/3d/cow-exam.zones.json (label positions).

Usage (PowerShell, from the repository root, same tools as build_cow.py):
    .venv3d\\Scripts\\python assets\\3d\\tools\\import_cow.py <folder with scene.gltf>
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import fast_simplification
import numpy as np
import trimesh
from scipy.spatial import cKDTree

OUT = Path(__file__).resolve().parents[1]
HEIGHT = 1.45            # m, ground to the top of the back
FACES = 80_000           # triangles kept for the body
CREDIT = ('"Cow" by Stephengury (https://sketchfab.com/3d-models/cow-cd0d161476d64a9ca80f059bff3ccddd), '
          "CC BY 4.0. Simplified, vertex-coloured and split into exam zones for Livestock Monitor.")

ROUGH = {"Eyes": 0.25, "Mouth": 0.55, "Feet": 0.6, "Udder": 0.6, "Body": 0.85}


def srgb_to_linear(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def face_colours(m):
    """Colour of each face, read at the middle of its texture triangle (linear RGB 0-1).
    Reading at the corners instead picks up the edges of the texture islands (seams), which
    shows as white specks in the black patches."""
    uv = m.visual.uv[m.faces].mean(1)
    img = m.visual.material.baseColorTexture
    rgba = trimesh.visual.color.uv_to_interpolated_color(uv, img)
    return srgb_to_linear(rgba[:, :3] / 255.0)


def vertex_colours(nv, f, fcol, areas):
    """Area-weighted mean of the colours of the faces around each vertex."""
    col = np.zeros((nv, 3)); w = np.zeros(nv)
    for k in range(3):
        np.add.at(col, f[:, k], fcol * areas[:, None])
        np.add.at(w, f[:, k], areas)
    return col / np.maximum(w, 1e-12)[:, None]


def load_parts(folder: Path):
    """World-space meshes of the source, with the colour of each face (linear RGB 0-1)."""
    sc = trimesh.load(folder / "scene.gltf", force="scene")
    parts = []
    for node in sc.graph.nodes_geometry:
        T, gname = sc.graph[node]
        m = sc.geometry[gname].copy()
        fcol = face_colours(m)
        m.apply_transform(T)
        parts.append((node, m, fcol))
    return parts


def to_site_frame(parts):
    """Scale and turn: the source has y up and the head towards -x."""
    allv = np.vstack([m.vertices for _, m, _ in parts])
    lo, hi = allv.min(0), allv.max(0)
    s = HEIGHT / (hi[1] - lo[1])
    centre = (lo + hi) / 2
    R = np.diag([-1.0, 1.0, -1.0])          # half turn about y: head to +x, left side to +z
    for _, m, _ in parts:
        v = (m.vertices - [centre[0], lo[1], centre[2]]) * s
        m.vertices = v @ R.T
    return parts


def weld(v, f, fcol):
    """Merge vertices at the same place (texture seams split them); colour per vertex from the
    faces around it."""
    key = np.round(v / 1e-5).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    v2, f2 = v[first], inv[f]
    keep = (f2[:, 0] != f2[:, 1]) & (f2[:, 1] != f2[:, 2]) & (f2[:, 2] != f2[:, 0])   # no collapsed faces
    f2, fcol = f2[keep], fcol[keep]
    _, uniq = np.unique(np.sort(f2, axis=1), axis=0, return_index=True)               # no duplicates
    uniq.sort()
    f2, fcol = f2[uniq], fcol[uniq]
    areas = trimesh.triangles.area(v2[f2])
    return v2, f2, vertex_colours(len(v2), f2, fcol, areas)


def simplify(v, f, colour, target):
    """Fewer triangles; each new vertex takes the colour of the nearby original vertices that
    face the same way (the nearest ones can belong to a surface just behind, e.g. the inside of
    the mouth, which shows as white specks)."""
    if target >= len(f):
        return v, f, colour
    v2, f2 = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32),
                                          target_reduction=1 - target / len(f))
    v2 = v2.astype(float)
    n1 = trimesh.Trimesh(v, f, process=False).vertex_normals
    n2 = trimesh.Trimesh(v2, f2, process=False).vertex_normals
    d, idx = cKDTree(v).query(v2, k=16)
    agree = np.einsum("ikj,ij->ik", n1[idx], n2) > 0.5
    w = np.where(agree, 1 / np.maximum(d, 1e-6), 0.0)
    w[~agree.any(1), 0] = 1.0                      # nothing faces the same way: nearest one
    col = (colour[idx] * w[..., None]).sum(1) / w.sum(1)[:, None]
    return v2, f2, col


def zone_of_faces(name, v, f, col, tip):
    """Material name for each face of one source part."""
    n = len(f)
    if "eye" in name.lower():
        return np.full(n, "Eyes", dtype=object)
    if "cas" in name.lower():                      # "casco": the hooves
        return np.full(n, "Feet", dtype=object)
    if "cuer" in name.lower():                     # "cuerno": the horns
        return np.full(n, "Body", dtype=object)
    c = v[f].mean(1)                               # face centres
    fc = col[f].mean(1)
    pink = (fc[:, 0] > 0.25) & (fc[:, 0] > fc[:, 2] * 1.35) & (fc[:, 0] > fc[:, 1] * 1.2)
    out = np.full(n, "Body", dtype=object)
    out[c[:, 1] < 0.11] = "Feet"                                    # coronary band, just above the hoof
    out[(c[:, 0] > tip - 0.20) & (c[:, 1] < 1.25)] = "Mouth"        # front of the head: muzzle, lips
    belly = (c[:, 1] > 0.30) & (c[:, 1] < 0.85) & (c[:, 0] < -0.15) & (c[:, 0] > -0.95) & (np.abs(c[:, 2]) < 0.30)
    out[belly & pink] = "Udder"
    return out


def build(folder: Path):
    parts = to_site_frame(load_parts(folder))
    tip = max(m.vertices[:, 0].max() for _, m, _ in parts)     # front of the muzzle
    # The body comes in three pieces that meet along seams. They are joined (and welded) BEFORE
    # simplifying: simplified one by one, their edges pull apart and the white inside shows
    # through as cracks.
    body = [(m, c) for n, m, c in parts if "body" in n.lower()]
    off = np.cumsum([0] + [len(m.vertices) for m, _ in body])
    joined = ("body", np.vstack([m.vertices for m, _ in body]),
              np.vstack([m.faces + off[i] for i, (m, _) in enumerate(body)]), np.vstack([c for _, c in body]))
    rest = [(n, np.asarray(m.vertices), np.asarray(m.faces), c) for n, m, c in parts if "body" not in n.lower()]
    pieces = {k: [] for k in ROUGH}
    for name, v, f, c in [joined] + rest:
        v, f, c = weld(v, f, c)
        if name == "body":
            v, f, c = simplify(v, f, c, FACES)
        zones = zone_of_faces(name, v, f, c, tip)
        for z in ROUGH:
            sel = f[zones == z]
            if len(sel):
                used, inv = np.unique(sel, return_inverse=True)
                pieces[z].append((v[used], inv.reshape(-1, 3), c[used]))
    return pieces


def scene_of(pieces):
    scene = trimesh.Scene()
    for z, items in pieces.items():
        if not items:
            continue
        vs, fs, cs, off = [], [], [], 0
        for v, f, c in items:
            vs.append(v); fs.append(f + off); cs.append(c); off += len(v)
        mesh = trimesh.Trimesh(np.vstack(vs), np.vstack(fs), process=False)
        rgba = np.c_[np.round(np.vstack(cs).clip(0, 1) * 255), np.full(off, 255)].astype(np.uint8)
        mesh.visual = trimesh.visual.ColorVisuals(mesh, vertex_colors=rgba)
        scene.add_geometry(mesh, geom_name=z, node_name=z)
    return scene


def write_glb(scene, path: Path):
    glb = trimesh.exchange.gltf.export_glb(scene, include_normals=True)
    json_len = struct.unpack_from("<I", glb, 12)[0]
    doc = json.loads(glb[20:20 + json_len])
    rest = glb[20 + json_len:]
    names = [m.get("name", f"part{i}") for i, m in enumerate(doc["meshes"])]
    doc["materials"] = [{"name": n, "doubleSided": True, "pbrMetallicRoughness": {
        "baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0, "roughnessFactor": ROUGH.get(n, 0.85)}}
        for n in names]
    for i, m in enumerate(doc["meshes"]):
        for prim in m["primitives"]:
            prim["material"] = i
    doc.setdefault("asset", {})["copyright"] = CREDIT
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + len(rest)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + rest)


# Zone labels: (zone id, label, material whose surface holds the label, point to aim at, fixed normal)
LABELS = [
    ("mouth", "Mouth, tongue, gums", "Mouth", "front-low", None),
    ("muzzle", "Muzzle, nostrils", "Mouth", "front-high", None),
    ("eyes", "Eyes", "Eyes", "left", None),
    ("feet", "Feet: claws, coronary band", "Feet", "front-left", None),
    ("udder", "Udder, teats", "Udder", "udder", None),
    ("rear", "Rear: tail, vulva, hindquarters", "Body", "rear", (-0.5, 0.0, 0.866)),
    ("general", "General state", "Body", "top", None),
]


def label_points(scene):
    meshes = {n: g for n, g in scene.geometry.items()}
    out = []
    for zid, label, mat, where, normal in LABELS:
        m = meshes[mat]
        v, n = m.vertices, m.vertex_normals
        if where == "front-low":       # lower lip, front of the mouth
            score = v[:, 0] - 1.5 * v[:, 1] + 0.3 * v[:, 2]
        elif where == "front-high":    # nose: the most forward point, a little up
            score = 3.0 * v[:, 0] + 0.5 * v[:, 1] + 0.3 * v[:, 2]
        elif where == "udder":         # side of the udder, half-way down
            score = v[:, 2] - 3.0 * np.abs(v[:, 1] - 0.5)
        elif where == "left":
            score = v[:, 2]
        elif where == "front-left":
            score = v[:, 0] + v[:, 2] + 3 * v[:, 1]
        elif where == "rear":
            mid = (v[:, 1] > 0.85) & (v[:, 1] < 1.15)
            score = np.where(mid, -v[:, 0] + 0.3 * v[:, 2], -np.inf)
        else:  # top of the back, middle of the body
            score = v[:, 1] - 2.0 * np.abs(v[:, 0] - 0.0)
        i = int(np.argmax(score))
        nrm = n[i] if normal is None else np.asarray(normal)
        out.append({"id": zid, "label": label,
                    "position": [round(float(x), 3) for x in v[i]],
                    "normal": [round(float(x), 3) for x in nrm]})
    return out


def main():
    folder = Path(sys.argv[1])
    pieces = build(folder)
    scene = scene_of(pieces)
    for name, g in scene.geometry.items():
        print(f"{name:6s} {len(g.faces):7d} faces  x {g.bounds[0][0]:+.2f}..{g.bounds[1][0]:+.2f}"
              f"  y {g.bounds[0][1]:.2f}..{g.bounds[1][1]:.2f}  z {g.bounds[0][2]:+.2f}..{g.bounds[1][2]:+.2f}")
    write_glb(scene, OUT / "cow-exam.glb")
    zones = label_points(scene)
    (OUT / "cow-exam.zones.json").write_text(json.dumps({"zones": zones, "credit": CREDIT}, indent=1),
                                             encoding="utf-8")
    print(f"wrote {OUT / 'cow-exam.glb'} ({(OUT / 'cow-exam.glb').stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
