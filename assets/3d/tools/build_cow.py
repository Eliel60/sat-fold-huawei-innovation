"""Build a simple 3D cow (assets/3d/cow-exam.glb). Since 2026-12-30 the site uses the realistic
cow made by import_cow.py instead; this one stays as a fallback with no licence to credit.

The cow is modelled here from simple shapes (no downloaded model, so no licence question): body,
neck, head, muzzle, ears, eyes, legs, claws, udder, teats and tail are signed-distance shapes
joined with a smooth union, turned into a surface with marching cubes and smoothed. It is an
anatomical guide, not a portrait of a real animal.

Each examination zone is its own mesh with its own named material, so the page can highlight it:
  Mouth   lips, muzzle, inside of the mouth area   Eyes   both eyes
  Head    rest of the head, ears                    Feet   claws and coronary band
  Udder   udder and teats                           Body   body, neck, legs, tail
Holstein-like black patches come from a fixed 3D noise (seed below), so the model is reproducible.

Outputs: assets/3d/cow-exam.glb and assets/3d/cow-exam.zones.json (zone label positions).

Usage (PowerShell, from the repository root; same tools as build_fmdv_capsid.py):
    .venv3d\\Scripts\\python assets\\3d\\tools\\build_cow.py
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np
import trimesh
from skimage.measure import marching_cubes

OUT = Path(__file__).resolve().parents[1]
SPACING = 0.009          # m per voxel: teats (r 2.2 cm) need < 1 cm
SMOOTH_K = 0.05          # smooth-union radius (m): how softly shapes blend
FACES = 90_000
SEED = 7

# --- shapes (metres; x forward to the head, y up, z to the cow's left) --------------------------


def ellipsoid(c, r):
    c, r = np.asarray(c, float), np.asarray(r, float)

    def f(p):
        q = (p - c) / r
        k0 = np.linalg.norm(q, axis=-1)
        k1 = np.linalg.norm(q / r, axis=-1)
        return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)   # good approximation of the distance
    return f


def capsule(a, b, ra, rb=None):
    a, b = np.asarray(a, float), np.asarray(b, float)
    rb = ra if rb is None else rb

    def f(p):
        pa, ba = p - a, b - a
        h = np.clip((pa @ ba) / (ba @ ba), 0, 1)
        return np.linalg.norm(pa - h[..., None] * ba, axis=-1) - (ra + (rb - ra) * h)
    return f


def mirror(fn_builder, centre, *rest):
    """The same shape on the left (z) and right (-z) sides (the first argument is the centre)."""
    left = fn_builder(centre, *rest)
    right = fn_builder((centre[0], centre[1], -centre[2]), *rest)
    return lambda p: np.minimum(left(p), right(p))


LEG_X = {"front": 0.62, "rear": -0.66}
LEG_Z = 0.17
SHAPES = {   # name -> (zone, distance function)
    "barrel": ("Body", ellipsoid((0.0, 1.05, 0), (0.92, 0.40, 0.36))),
    "belly": ("Body", ellipsoid((0.02, 0.90, 0), (0.76, 0.34, 0.38))),
    "chest": ("Body", ellipsoid((0.58, 1.02, 0), (0.30, 0.38, 0.28))),
    "rump": ("Body", ellipsoid((-0.70, 1.13, 0), (0.34, 0.33, 0.31))),
    "hips": ("Body", mirror(ellipsoid, (-0.62, 1.30, 0.17), (0.12, 0.08, 0.08))),
    "neck": ("Body", capsule((0.72, 1.18, 0), (1.10, 1.30, 0), 0.22, 0.15)),
    "dewlap": ("Body", capsule((0.80, 0.98, 0), (1.05, 1.12, 0), 0.10, 0.06)),
    "head": ("Head", capsule((1.15, 1.36, 0), (1.42, 1.10, 0), 0.135, 0.105)),
    "poll": ("Head", ellipsoid((1.14, 1.42, 0), (0.09, 0.07, 0.13))),
    "ears": ("Head", mirror(ellipsoid, (1.12, 1.41, 0.21), (0.06, 0.028, 0.13))),
    "eyes": ("Eyes", mirror(ellipsoid, (1.25, 1.33, 0.118), (0.036, 0.032, 0.026))),
    "muzzle": ("Mouth", ellipsoid((1.50, 1.03, 0), (0.095, 0.085, 0.105))),
    "lower_jaw": ("Mouth", capsule((1.30, 1.04, 0), (1.47, 0.97, 0), 0.07, 0.06)),
    "udder": ("Udder", ellipsoid((-0.46, 0.68, 0), (0.20, 0.14, 0.17))),
    "teats": ("Udder", lambda p: np.min(np.stack([
        capsule((x, 0.58, z), (x, 0.47, z), 0.024, 0.02)(p)
        for x in (-0.54, -0.38) for z in (-0.075, 0.075)]), axis=0)),
    "tail": ("Body", capsule((-1.00, 1.32, 0), (-1.08, 0.62, 0), 0.035, 0.022)),
    "switch": ("Body", ellipsoid((-1.085, 0.55, 0), (0.035, 0.08, 0.035))),
}
for side, x in LEG_X.items():
    for z in (LEG_Z, -LEG_Z):
        top = 0.98 if side == "front" else 1.05
        knee = 0.48 if side == "front" else 0.52
        SHAPES[f"{side}_{z:+.2f}_upper"] = ("Body", capsule((x, top, z), (x + 0.02, knee, z), 0.125, 0.075))
        SHAPES[f"{side}_{z:+.2f}_lower"] = ("Body", capsule((x + 0.02, knee, z), (x + 0.03, 0.13, z), 0.068, 0.055))
        # two claws per foot, with the interdigital space between them
        for dz in (-0.028, 0.028):
            SHAPES[f"{side}_{z:+.2f}_claw{dz:+.3f}"] = (
                "Feet", ellipsoid((x + 0.06, 0.05, z + dz), (0.075, 0.05, 0.03)))

ZONES = ("Body", "Head", "Eyes", "Mouth", "Feet", "Udder")
COLOURS = {   # sRGB
    "white": (236, 234, 228), "black": (34, 34, 38), "Mouth": (192, 150, 150),
    "Eyes": (20, 18, 18), "Feet": (64, 60, 58), "Udder": (226, 176, 170),
}


def smooth_min(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def field(points):
    """Distance to the cow (smooth union) and, per point, the zone of the nearest shape."""
    names = list(SHAPES)
    d = np.stack([SHAPES[n][1](points) for n in names])
    nearest = np.argmin(d, axis=0)
    total = d[0]
    for row in d[1:]:
        total = smooth_min(total, row, SMOOTH_K)
    zone = np.array([ZONES.index(SHAPES[n][0]) for n in names])[nearest]
    return total, zone


def build_mesh():
    lo, hi = np.array([-1.2, -0.02, -0.45]), np.array([1.68, 1.62, 0.45])
    shape = np.ceil((hi - lo) / SPACING).astype(int) + 1
    axes = [lo[i] + np.arange(shape[i]) * SPACING for i in range(3)]
    grid = np.empty(shape, dtype=np.float32)
    for i, x in enumerate(axes[0]):   # one slice at a time keeps memory small
        yy, zz = np.meshgrid(axes[1], axes[2], indexing="ij")
        pts = np.stack([np.full_like(yy, x), yy, zz], axis=-1).reshape(-1, 3)
        grid[i] = field(pts)[0].reshape(yy.shape)
    verts, faces, _n, _v = marching_cubes(grid, level=0.0, spacing=(SPACING,) * 3)
    mesh = trimesh.Trimesh(verts + lo, faces, process=True)
    mesh = max(mesh.split(only_watertight=False), key=lambda m: m.area)
    trimesh.smoothing.filter_taubin(mesh, iterations=10)
    if len(mesh.faces) > FACES:
        mesh = mesh.simplify_quadric_decimation(face_count=FACES)
    trimesh.smoothing.filter_taubin(mesh, iterations=4)
    mesh.update_faces(mesh.nondegenerate_faces(height=1e-7))
    mesh.remove_unreferenced_vertices()
    mesh.fix_normals()
    return mesh


# Black patches placed as on a Holstein (centre, radius in m); edges made irregular by a
# fixed noise. Lower legs, belly and face stay white.
PATCHES = [
    ((0.38, 1.16, 0.36), 0.27), ((-0.22, 1.08, 0.40), 0.30), ((-0.78, 1.22, 0.27), 0.22),
    ((0.92, 1.26, 0.14), 0.17), ((0.10, 1.22, -0.38), 0.34), ((-0.62, 1.02, -0.33), 0.26),
    ((-0.25, 1.44, 0.0), 0.20), ((0.62, 1.32, -0.20), 0.18), ((1.16, 1.43, 0.0), 0.14),
]


def patches(points):
    """0 = white, 1 = black, with a soft edge so patch borders are not jagged."""
    rng = np.random.default_rng(SEED)
    wobble = np.zeros(len(points))
    for _ in range(5):
        k = rng.normal(size=3) * 9.0
        wobble += 0.025 * np.sin(points @ k + rng.uniform(0, 2 * np.pi))
    inside = np.full(len(points), -np.inf)
    for c, r in PATCHES:
        inside = np.maximum(inside, r - np.linalg.norm(points - np.asarray(c), axis=1) + wobble)
    t = np.clip(inside / 0.03 + 0.5, 0, 1)
    t = t * t * (3 - 2 * t)
    return np.where(points[:, 1] < 0.55, 0.0, t)   # white lower legs


def srgb_to_linear(c):
    c = np.asarray(c, dtype=float) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def zone_distances(points):
    """Per point and zone: distance to the nearest shape of that zone."""
    out = np.full((len(ZONES), len(points)), np.inf)
    for name, (zone, fn) in SHAPES.items():
        zi = ZONES.index(zone)
        out[zi] = np.minimum(out[zi], fn(points))
    return out


def scene_and_zones(mesh):
    v = mesh.vertices
    dz = zone_distances(v)
    vzone = np.argmin(dz, axis=0)
    fzone = np.array([np.bincount(z, minlength=len(ZONES)).argmax() for z in vzone[mesh.faces]])
    # Colour blends softly across zone borders (over about 1 cm), so the split between two
    # meshes does not show as a jagged colour edge.
    w = np.exp(-(dz - dz.min(axis=0)) / 0.006)
    w /= w.sum(axis=0)
    black = patches(v)[:, None]
    coat = (1 - black) * srgb_to_linear(COLOURS["white"]) + black * srgb_to_linear(COLOURS["black"])
    colour = np.zeros((len(v), 3))
    for zi, name in enumerate(ZONES):
        c = coat if name in ("Body", "Head") else srgb_to_linear(COLOURS[name])[None, :]
        colour += w[zi][:, None] * c
    # soft shading: lower parts slightly darker, so the shape reads under the studio light
    shade = 0.80 + 0.20 * np.clip(v[:, 1] / 1.5, 0, 1)
    lin = colour * shade[:, None]
    rgba_all = np.c_[np.round(lin.clip(0, 1) * 255), np.full(len(v), 255)].astype(np.uint8)
    scene = trimesh.Scene()
    for zi, name in enumerate(ZONES):
        sel = mesh.faces[fzone == zi]
        if not len(sel):
            continue
        used, inverse = np.unique(sel, return_inverse=True)
        part = trimesh.Trimesh(v[used], inverse.reshape(-1, 3),
                               vertex_normals=mesh.vertex_normals[used], process=False)
        part.visual = trimesh.visual.ColorVisuals(part, vertex_colors=rgba_all[used])
        scene.add_geometry(part, geom_name=name, node_name=name)
    return scene


def label_point(mesh, target, normal):
    """The surface point nearest to `target`, with the surface normal there."""
    i = int(np.argmin(np.linalg.norm(mesh.vertices - np.asarray(target), axis=1)))
    n = mesh.vertex_normals[i]
    return [round(float(x), 3) for x in mesh.vertices[i]], [round(float(x), 3) for x in (n if normal is None else normal)]


def write_glb(scene, path: Path):
    glb = trimesh.exchange.gltf.export_glb(scene, include_normals=True)
    json_len = struct.unpack_from("<I", glb, 12)[0]
    doc = json.loads(glb[20:20 + json_len])
    rest = glb[20 + json_len:]
    names = [m.get("name", f"part{i}") for i, m in enumerate(doc["meshes"])]
    rough = {"Eyes": 0.25, "Mouth": 0.5, "Feet": 0.55, "Udder": 0.55}
    doc["materials"] = [{"name": n, "pbrMetallicRoughness": {
        "baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0, "roughnessFactor": rough.get(n, 0.75)}}
        for n in names]
    for i, m in enumerate(doc["meshes"]):
        for prim in m["primitives"]:
            prim["material"] = i
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + len(rest)
    path.write_bytes(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js + rest)


# Zone labels: (zone id, label, point near which to place it, fixed normal or None)
LABELS = [
    ("mouth", "Mouth, tongue, gums", (1.58, 1.00, 0.05), None),
    ("muzzle", "Muzzle, nostrils", (1.55, 1.08, 0.06), None),
    ("eyes", "Eyes", (1.25, 1.33, 0.14), None),
    ("feet", "Feet: claws, coronary band", (0.70, 0.08, 0.22), None),
    ("udder", "Udder, teats", (-0.40, 0.52, 0.10), None),
    ("rear", "Rear: tail, vulva, hindquarters", (-1.02, 0.98, 0.14), (-0.5, 0.0, 0.866)),   # seen from behind-side
    ("general", "General state", (0.0, 1.42, 0.10), None),
]


def main():
    import sys
    cache = Path(sys.argv[1]) if len(sys.argv) > 1 else None   # optional: reuse a built surface
    if cache and cache.exists():
        mesh = trimesh.load(cache, process=False)
    else:
        mesh = build_mesh()
        if cache:
            mesh.export(cache)
    print(f"surface: {len(mesh.vertices)} vertices, {len(mesh.faces)} faces")
    scene = scene_and_zones(mesh)
    write_glb(scene, OUT / "cow-exam.glb")
    zones = []
    for zid, label, target, normal in LABELS:
        pos, nrm = label_point(mesh, target, normal)
        zones.append({"id": zid, "label": label, "position": pos, "normal": nrm})
    (OUT / "cow-exam.zones.json").write_text(json.dumps({"zones": zones}, indent=1), encoding="utf-8")
    print(f"wrote {OUT / 'cow-exam.glb'} ({(OUT / 'cow-exam.glb').stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
