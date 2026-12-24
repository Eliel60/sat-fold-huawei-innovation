"""Build a realistic 3D model (.glb) of the foot-and-mouth disease virus capsid from real data.

Source: Protein Data Bank entry 1BBT (FMDV serotype O1 BFS, X-ray, 2.6 A; Acharya, Fry, Logan,
Stuart). PDB data are public domain (CC0). Nothing is invented: every bump on the surface is the
measured position of real atoms.

Steps
1. Read the atoms of the protomer (chains 1-4 = VP1, VP2, VP3, VP4).
2. Apply the 60 BIOMT operations (REMARK 350) -> the complete icosahedral capsid (~308 000 atoms).
3. Spread each atom as a Gaussian on a 3D grid, take an iso-surface (marching cubes): a smooth
   molecular surface like the "blobby" style of scientific illustrations.
4. Colour each vertex by the protein of the nearest atom (same colours as the illustration:
   VP1 blue, VP2 green, VP3 red, VP4 gold - VP4 lies inside and is barely visible).
5. Simplify and export as binary glTF (.glb) for <model-viewer>.

Usage (PowerShell, from the repository root; tools are NOT needed to run the site):
    python -m venv .venv3d
    .venv3d\\Scripts\\pip install -r assets\\3d\\tools\\requirements.txt
    .venv3d\\Scripts\\python assets\\3d\\tools\\build_fmdv_capsid.py
"""

from __future__ import annotations

import argparse
import urllib.request
from pathlib import Path

import numpy as np
import trimesh
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

HERE = Path(__file__).resolve().parent
PDB_ID = "1BBT"
PDB_URL = f"https://files.rcsb.org/download/{PDB_ID}.pdb"

# Linear RGB-ish sRGB colours taken from the FMDV illustration.
CHAIN_COLOURS = {
    "1": (74, 143, 224),   # VP1 blue
    "2": (63, 179, 111),   # VP2 green
    "3": (229, 83, 75),    # VP3 red
    "4": (240, 184, 77),   # VP4 gold
}


def load_pdb(path: Path) -> tuple[np.ndarray, np.ndarray, list[np.ndarray]]:
    coords, chains, biomt_rows = [], [], []
    for line in path.read_text().splitlines():
        if line.startswith("ATOM"):
            coords.append((float(line[30:38]), float(line[38:46]), float(line[46:54])))
            chains.append(line[21])
        elif line.startswith("REMARK 350   BIOMT"):
            parts = line.split()
            biomt_rows.append([float(x) for x in parts[4:8]])
    if len(biomt_rows) % 3:
        raise ValueError("incomplete BIOMT records")
    mats = []
    for i in range(0, len(biomt_rows), 3):
        m = np.eye(4)
        m[:3, :] = np.array(biomt_rows[i:i + 3])
        mats.append(m)
    return np.array(coords), np.array(chains), mats


def build(spacing: float, sigma: float, level: float, faces: int, out: Path, pdb_path: Path) -> None:
    xyz, chains, mats = load_pdb(pdb_path)
    print(f"protomer: {len(xyz)} atoms, {len(mats)} symmetry operations")

    hom = np.c_[xyz, np.ones(len(xyz))]
    all_xyz = np.concatenate([(hom @ m.T)[:, :3] for m in mats])
    all_chain = np.tile(chains, len(mats))
    all_xyz -= all_xyz.mean(axis=0)  # centre the capsid on the origin
    r = np.linalg.norm(all_xyz, axis=1)
    print(f"capsid: {len(all_xyz)} atoms, outer radius {r.max() / 10:.1f} nm")

    # Gaussian density on a grid -> molecular surface.
    pad = 4 * sigma + 2 * spacing
    lo = all_xyz.min(axis=0) - pad
    shape = np.ceil((all_xyz.max(axis=0) + pad - lo) / spacing).astype(int) + 1
    print(f"grid {tuple(shape)} at {spacing} A")
    idx = np.round((all_xyz - lo) / spacing).astype(int)
    grid = np.zeros(shape, dtype=np.float32)
    np.add.at(grid, tuple(idx.T), 1.0)
    grid = gaussian_filter(grid, sigma=sigma / spacing)
    verts, tris, _normals, _ = marching_cubes(grid, level=level * grid.max())
    verts = verts * spacing + lo
    mesh = trimesh.Trimesh(verts, tris, process=True)
    # Keep the outer shell only (drops small internal pockets).
    parts = mesh.split(only_watertight=False)
    mesh = max(parts, key=lambda m: m.area)
    print(f"surface: {len(mesh.faces)} faces")

    if len(mesh.faces) > faces:
        mesh = mesh.simplify_quadric_decimation(face_count=faces)
        print(f"simplified: {len(mesh.faces)} faces")

    # Colour by nearest atom's protein.
    _, nearest = cKDTree(all_xyz).query(mesh.vertices)
    palette = {k: np.array(v + (255,), dtype=np.uint8) for k, v in CHAIN_COLOURS.items()}
    colours = np.array([palette[c] for c in all_chain[nearest]])
    mesh.visual = trimesh.visual.ColorVisuals(mesh, vertex_colors=colours)

    mesh.apply_scale(0.01)  # 1 unit = 1 m in glTF; 100 A -> 1 unit keeps the model ~3 units wide
    scene = trimesh.Scene(mesh)
    glb = trimesh.exchange.gltf.export_glb(scene, include_normals=True)
    out.write_bytes(add_matte_material(glb))
    print(f"wrote {out} ({out.stat().st_size / 1e6:.1f} MB)")


def add_matte_material(glb: bytes) -> bytes:
    """Give the mesh a non-metallic, slightly rough material (glTF's default is fully metallic,
    which makes vertex colours look dark). Rewrites the GLB JSON chunk."""
    import json
    import struct

    json_len = struct.unpack_from("<I", glb, 12)[0]
    doc = json.loads(glb[20:20 + json_len])
    rest = glb[20 + json_len:]  # BIN chunk, unchanged
    doc["materials"] = [{
        "name": "protein",
        "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0,
                                 "roughnessFactor": 0.55},
    }]
    for mesh in doc["meshes"]:
        for prim in mesh["primitives"]:
            prim["material"] = 0
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)  # chunks are 4-byte aligned; JSON pads with spaces
    body = struct.pack("<I4s", len(js), b"JSON") + js + rest
    return struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pdb", type=Path, help="local copy of 1BBT.pdb (downloaded if absent)")
    ap.add_argument("--out", type=Path, default=HERE.parent / "fmdv-capsid.glb")
    ap.add_argument("--spacing", type=float, default=1.5, help="grid step in angstrom")
    ap.add_argument("--sigma", type=float, default=2.0, help="atom Gaussian width in angstrom")
    ap.add_argument("--level", type=float, default=0.12, help="iso-level, fraction of max density")
    ap.add_argument("--faces", type=int, default=250_000, help="target triangle count")
    args = ap.parse_args()
    pdb = args.pdb
    if pdb is None:
        pdb = HERE / f"{PDB_ID}.pdb"
        if not pdb.exists():
            print(f"downloading {PDB_URL}")
            urllib.request.urlretrieve(PDB_URL, pdb)
    build(args.spacing, args.sigma, args.level, args.faces, args.out, pdb)


if __name__ == "__main__":
    main()
