"""Build realistic 3D models (.glb) of the foot-and-mouth disease virus capsid from real data.

Source: Protein Data Bank entry 1BBT (FMDV strain BFS 1860, X-ray, 2.6 A; Acharya, Fry, Logan,
Stuart). PDB data are public domain (CC0). Nothing is invented: every bump on the surface is the
measured position of real atoms, and every label position is computed from the structure.

Outputs (in assets/3d/):
  fmdv-capsid.glb           complete shell
  fmdv-capsid-cutaway.glb   front half removed: shell thickness and inside (VP4) visible
  fmdv-capsid.details.json  facts, protein parts and label positions, read by the /3d/ page

Steps
1. Read the protomer atoms (chains 1-4 = VP1, VP2, VP3, VP4) and the 60 BIOMT operations
   (REMARK 350) -> the complete icosahedral capsid (~308 000 atoms).
2. Spread each atom as a Gaussian on a 3D grid and take an iso-surface (marching cubes): a smooth
   molecular surface in the style of scientific illustrations. For the cut-away, the density of
   the front half (z > 0) is removed first, so the surface closes on the cut plane.
   The surface is smoothed (Taubin, keeps the volume) before and after decimation, which removes
   the thin slivers decimation leaves on the outline.
3. Colour each face by the protein of most of its vertices (VP1 blue, VP2 green, VP3 red, VP4
   gold, in soft illustration tones) and shade it twice: ambient occlusion (number of atoms
   around the point) darkens grooves, and radial depth cueing (distance from the centre, as in
   VIPERdb-style virus images) makes peaks lighter and valleys darker, so the relief reads.
4. One mesh and one named material per protein, so the page can highlight a protein.
5. Labels: the 5-, 3- and 2-fold symmetry axes found in the BIOMT rotations, and the VP1 G-H
   loop (residues 135-156, not resolved in 1BBT) located between its resolved ends 134 and 157.

Usage (PowerShell, from the repository root; tools are NOT needed to run the site):
    python -m venv .venv3d
    .venv3d\\Scripts\\pip install -r assets\\3d\\tools\\requirements.txt
    .venv3d\\Scripts\\python assets\\3d\\tools\\build_fmdv_capsid.py
"""

from __future__ import annotations

import argparse
import json
import struct
import urllib.request
from pathlib import Path

import numpy as np
import trimesh
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE.parent
PDB_ID = "1BBT"
PDB_URL = f"https://files.rcsb.org/download/{PDB_ID}.pdb"
SCALE = 0.01  # glTF units per angstrom (the capsid is about 3 units wide)

PARTS = {  # chain -> (name, sRGB colour, role shown on the page)
    "1": ("VP1", (112, 160, 216), "Outer surface protein. Carries the G-H loop, the main antibody "
                                 "site, with the RGD motif used to attach to host cells."),
    "2": ("VP2", (132, 190, 140), "Outer surface protein, between VP1 and VP3."),
    "3": ("VP3", (222, 132, 116), "Outer surface protein, grouped around the 3-fold axes."),
    "4": ("VP4", (236, 196, 112), "Small protein on the inner face of the shell; hidden in the "
                                 "full view, visible in the cut-away."),
}
AO_OFFSET = 3.0   # A: AO probe point = vertex + normal x offset
AO_RADIUS = 8.0   # A: atoms counted around the probe point
AO_STRENGTH = 0.34
SECTION = ("Section", (226, 219, 204))  # flat cut face of the cut-away: one plain colour
SECTION_Z = 1.0  # A: faces this close to the cut plane z = 0 and facing it are the cut face
DEPTH_LOW, DEPTH_HIGH = 0.62, 1.10  # radial depth cue: brightness at the inner / outer radius
SMOOTH_BEFORE, SMOOTH_AFTER = 12, 6  # Taubin iterations before and after decimation


def load_pdb(path: Path):
    coords, chains, resseq, names, biomt = [], [], [], [], []
    seqlen = {}
    for line in path.read_text().splitlines():
        if line.startswith("SEQRES"):
            seqlen[line[11]] = int(line[13:17])
        if line.startswith("ATOM"):
            coords.append((float(line[30:38]), float(line[38:46]), float(line[46:54])))
            chains.append(line[21])
            resseq.append(int(line[22:26]))
            names.append(line[12:16].strip())
        elif line.startswith("REMARK 350   BIOMT"):
            biomt.append([float(x) for x in line.split()[4:8]])
    if not biomt or len(biomt) % 3:
        raise ValueError("BIOMT records missing or incomplete")
    mats = []
    for i in range(0, len(biomt), 3):
        m = np.eye(4)
        m[:3, :] = np.array(biomt[i:i + 3])
        mats.append(m)
    return np.array(coords), np.array(chains), np.array(resseq), np.array(names), mats, seqlen


def unresolved(chains, resseq, seqlen):
    """Residue ranges present in the sequence but without coordinates, e.g. 'VP1 135-156'."""
    out = []
    for chain, (name, _rgb, _role) in PARTS.items():
        have = set(resseq[chains == chain].tolist())
        gaps, start = [], None
        for n in range(1, seqlen.get(chain, 0) + 1):
            if n not in have and start is None:
                start = n
            if n in have and start is not None:
                gaps.append((start, n - 1)); start = None
        if start is not None:
            gaps.append((start, seqlen[chain]))
        if gaps:
            out.append(f"{name} " + ", ".join(f"{a}-{b}" if a != b else f"{a}" for a, b in gaps))
    return "; ".join(out)


def assemble(xyz, mats):
    hom = np.c_[xyz, np.ones(len(xyz))]
    return np.concatenate([(hom @ m.T)[:, :3] for m in mats])


def surface(atoms, spacing, sigma, level, cut_front):
    pad = 4 * sigma + 2 * spacing
    lo = atoms.min(axis=0) - pad
    shape = np.ceil((atoms.max(axis=0) + pad - lo) / spacing).astype(int) + 1
    idx = np.round((atoms - lo) / spacing).astype(int)
    grid = np.zeros(shape, dtype=np.float32)
    np.add.at(grid, tuple(idx.T), 1.0)
    grid = gaussian_filter(grid, sigma=sigma / spacing)
    peak = grid.max()
    if cut_front:  # remove the front half: the surface closes on the plane z = 0
        z = lo[2] + np.arange(shape[2]) * spacing
        grid[:, :, z > 0] = 0.0
    verts, faces, _n, _v = marching_cubes(grid, level=level * peak)
    mesh = trimesh.Trimesh(verts * spacing + lo, faces, process=True)
    mesh = max(mesh.split(only_watertight=False), key=lambda m: m.area)
    trimesh.smoothing.filter_taubin(mesh, iterations=SMOOTH_BEFORE)
    return mesh


def tidy(mesh, faces):
    """Decimate to `faces` triangles, then smooth again and drop broken faces (slivers)."""
    if len(mesh.faces) > faces:
        mesh = mesh.simplify_quadric_decimation(face_count=faces)
    trimesh.smoothing.filter_taubin(mesh, iterations=SMOOTH_AFTER)
    mesh.update_faces(mesh.nondegenerate_faces(height=1e-6))
    mesh.remove_unreferenced_vertices()
    mesh.fix_normals()
    return max(mesh.split(only_watertight=False), key=lambda m: m.area)


def ambient_occlusion(mesh, tree):
    probe = mesh.vertices + mesh.vertex_normals * AO_OFFSET
    counts = tree.query_ball_point(probe, AO_RADIUS, return_length=True).astype(float)
    hi = np.quantile(counts, 0.98) or 1.0
    return 1.0 - AO_STRENGTH * np.clip(counts / hi, 0, 1)


def srgb_to_linear(c):
    """glTF vertex colours are linear: convert sRGB 0-255 to linear 0-1."""
    c = np.asarray(c, dtype=float) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def depth_cue(mesh, r_inner, r_outer):
    """Brightness from the distance to the centre: valleys darker, peaks lighter."""
    t = (np.linalg.norm(mesh.vertices, axis=1) - r_inner) / max(r_outer - r_inner, 1e-9)
    return DEPTH_LOW + (DEPTH_HIGH - DEPTH_LOW) * np.clip(t, 0, 1) ** 1.3


def face_chains(mesh, vchain):
    """Protein of each face: the one most of its 3 vertices belong to (smoother borders)."""
    fv = vchain[mesh.faces]
    pick = fv[:, 0].copy()
    agree = fv[:, 1] == fv[:, 2]
    pick[agree] = fv[agree, 1]
    return pick


def parts_scene(mesh, atoms, atom_chain, tree, r_inner, r_outer, section=False):
    """Split the surface into one mesh per protein, coloured and shaded. With `section`, the flat
    cut face becomes its own plain-coloured part, so the shell thickness reads clearly."""
    _, nearest = tree.query(mesh.vertices)
    vchain = atom_chain[nearest]
    ao = ambient_occlusion(mesh, tree)
    shade = ao * depth_cue(mesh, r_inner, r_outer)
    normals = mesh.vertex_normals
    fchain = face_chains(mesh, vchain).astype("<U1")
    groups = {c: (n, rgb) for c, (n, rgb, _role) in PARTS.items()}
    if section:
        on_plane = np.all(np.abs(mesh.vertices[mesh.faces][:, :, 2]) < SECTION_Z, axis=1)
        fchain[on_plane & (mesh.face_normals[:, 2] > 0.8)] = "S"
        groups["S"] = SECTION
        # constant: occlusion would count the removed front-half atoms and darken the cut face
        shade = np.where(np.abs(mesh.vertices[:, 2]) < SECTION_Z, 0.9, shade)
    scene = trimesh.Scene()
    for chain, (name, rgb) in groups.items():
        sel = mesh.faces[fchain == chain]
        if not len(sel):
            continue
        used, inverse = np.unique(sel, return_inverse=True)
        linear = srgb_to_linear(rgb)[None, :] * shade[used, None]  # shading acts on linear light
        colours = np.c_[np.round(linear.clip(0, 1) * 255), np.full(len(used), 255)]
        part = trimesh.Trimesh(mesh.vertices[used] * SCALE, inverse.reshape(-1, 3),
                               vertex_normals=normals[used], process=False)
        part.visual = trimesh.visual.ColorVisuals(part, vertex_colors=colours.astype(np.uint8))
        scene.add_geometry(part, geom_name=name, node_name=name)
    return scene


def write_glb(scene, path: Path):
    glb = trimesh.exchange.gltf.export_glb(scene, include_normals=True)
    json_len = struct.unpack_from("<I", glb, 12)[0]
    doc = json.loads(glb[20:20 + json_len])
    rest = glb[20 + json_len:]
    names = [m.get("name", f"part{i}") for i, m in enumerate(doc["meshes"])]
    # One named, non-metallic material per protein (glTF's default material is fully metallic).
    doc["materials"] = [{"name": n, "pbrMetallicRoughness": {
        "baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.0, "roughnessFactor": 0.6}}
        for n in names]
    for i, mesh in enumerate(doc["meshes"]):
        for prim in mesh["primitives"]:
            prim["material"] = i
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    body = struct.pack("<I4s", len(js), b"JSON") + js + rest
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body)
    print(f"wrote {path.name} ({path.stat().st_size / 1e6:.1f} MB)")


def symmetry_axes(mats):
    """Unit axes of the 5-, 3- and 2-fold rotations among the BIOMT operations."""
    axes = {5: [], 3: [], 2: []}
    for m in mats:
        r = m[:3, :3]
        angle = np.degrees(np.arccos(np.clip((np.trace(r) - 1) / 2, -1, 1)))
        fold = {72: 5, 144: 5, 120: 3, 180: 2}.get(int(round(angle)))
        if fold is None:
            continue
        w, v = np.linalg.eig(r)
        axis = np.real(v[:, np.argmin(np.abs(w - 1))])
        axis /= np.linalg.norm(axis)
        if not any(abs(axis @ a) > 0.999 for a in axes[fold]):
            axes[fold].extend([axis, -axis])
    return axes


def surface_point(mesh, direction, cone_deg=4.0):
    v = mesh.vertices
    r = np.linalg.norm(v, axis=1)
    cosang = (v @ direction) / np.maximum(r, 1e-9)
    near = cosang > np.cos(np.radians(cone_deg))
    i = np.flatnonzero(near)[np.argmax(r[near])]
    return v[i]


def hotspot(hid, label, text, position, normal):
    return {"id": hid, "label": label, "text": text,
            "position": [round(float(x) * SCALE, 4) for x in position],
            "normal": [round(float(x), 4) for x in normal]}


def build(args):
    xyz, chains, resseq, names, mats, seqlen = load_pdb(args.pdb)
    atoms = assemble(xyz, mats)
    centre = atoms.mean(axis=0)
    atoms -= centre
    atom_chain = np.tile(chains, len(mats))
    r_atoms = np.linalg.norm(atoms, axis=1)
    tree = cKDTree(atoms)
    print(f"protomer {len(xyz)} atoms x {len(mats)} = {len(atoms)} atoms; "
          f"outer radius {r_atoms.max() / 10:.1f} nm")

    full = surface(atoms, args.spacing, args.sigma, args.level, cut_front=False)
    cut = surface(atoms, args.spacing, args.sigma, args.level, cut_front=True)
    for name, mesh in (("full", full), ("cut-away", cut)):
        print(f"{name}: {len(mesh.faces)} faces")
    full, cut = tidy(full, args.faces), tidy(cut, args.faces)
    # depth cue range: from the inner face of the shell to the highest peaks
    r_in, r_out = np.quantile(r_atoms, 0.02), np.quantile(r_atoms, 0.998)
    write_glb(parts_scene(full, atoms, atom_chain, tree, r_in, r_out), OUT_DIR / "fmdv-capsid.glb")
    write_glb(parts_scene(cut, atoms, atom_chain, tree, r_in, r_out, section=True),
              OUT_DIR / "fmdv-capsid-cutaway.glb")

    # --- Labels (positions from the structure) -------------------------------------------
    axes = symmetry_axes(mats)

    def toward(x, y):  # unit direction seen at screen offset (x, y) from the default camera
        v = np.array([x, y, 1.0])
        return v / np.linalg.norm(v)

    # Each label uses the axis nearest a different spot of the visible face, so they spread out.
    a5 = max(axes[5], key=lambda a: a @ toward(0.05, 0.25))
    a3 = max(axes[3], key=lambda a: a @ toward(-0.55, 0.6))
    a2 = max(axes[2], key=lambda a: a @ toward(0.6, -0.35))
    # VP1 G-H loop: between the CA atoms of residues 134 and 157 (the loop 135-156 is missing).
    ends = [np.flatnonzero((chains == "1") & (resseq == n) & (names == "CA"))[0] for n in (134, 157)]
    per = len(xyz)
    mids = np.array([(atoms[k * per + ends[0]] + atoms[k * per + ends[1]]) / 2 for k in range(len(mats))])
    dirs = mids / np.linalg.norm(mids, axis=1)[:, None]
    gh = dirs[int(np.argmax(dirs @ toward(-0.5, -0.45)))]

    full_spots = [
        hotspot("fivefold", "5-fold axis", "Five VP1 proteins meet here (12 such points).",
                surface_point(full, a5), a5),
        hotspot("threefold", "3-fold axis", "VP2 and VP3 alternate around this point (20 such points).",
                surface_point(full, a3), a3),
        hotspot("twofold", "2-fold axis", "Two protomers meet across this point (30 such points).",
                surface_point(full, a2), a2),
        hotspot("ghloop", "VP1 G-H loop",
                "Main antibody site; contains the RGD motif (VP1 145-147). Too flexible to be "
                "located in this crystal, so it is absent from the surface.",
                surface_point(full, gh, cone_deg=6.0), gh),
    ]
    inner = np.quantile(r_atoms, 0.01)
    outer = np.quantile(r_atoms, 0.999)
    on_plane = cut.vertices[np.abs(cut.vertices[:, 2]) < args.spacing]
    rr = np.linalg.norm(on_plane[:, :2], axis=1)
    mid_r = (inner + outer) / 2
    face_pt = on_plane[np.argmin(np.abs(rr - mid_r) + 5 * np.abs(on_plane[:, 1]))]
    vp4 = atoms[(atom_chain == "4") & (atoms[:, 2] < -0.3 * inner)]
    vp4_pt = vp4[np.argmax(-vp4[:, 2] / np.linalg.norm(vp4, axis=1))]
    inward = -vp4_pt / np.linalg.norm(vp4_pt)
    _, vi = cKDTree(cut.vertices).query(vp4_pt + inward * 6)
    cut_spots = [
        hotspot("shell", "Protein shell",
                f"About {(outer - inner) / 10:.0f} nm thick, made of 60 copies of VP1-VP4.",
                face_pt, (0, 0, 1)),
        hotspot("vp4", "VP4", "Lines the inside of the shell, next to the RNA genome.",
                cut.vertices[vi], inward),
        hotspot("genome", "Genome cavity",
                "Holds the single-stranded RNA genome (about 8 400 nucleotides). The RNA is not "
                "ordered in this crystal structure and is not shown.", (0, -inner * 0.35, -inner * 0.35),
                (0, 0, 1)),
    ]

    details = {
        "generated_by": "assets/3d/tools/build_fmdv_capsid.py",
        "facts": [
            ["Source", "PDB 1BBT (RCSB Protein Data Bank)"],
            ["Organism", "Foot-and-mouth disease virus, strain BFS 1860"],
            ["Method", "X-ray crystallography, 2.6 Å resolution"],
            ["Symmetry", f"Icosahedral: {len(mats)} copies of VP1-VP4"],
            ["Atoms", f"{len(atoms):,}".replace(",", " ")],
            ["Diameter", f"about {2 * r_atoms.max() / 10:.0f} nm"],
            ["Shell thickness", f"about {(outer - inner) / 10:.0f} nm"],
            ["Not resolved", unresolved(chains, resseq, seqlen) + "; the RNA genome"],
        ],
        "parts": [{"material": n, "label": n, "color": "#%02x%02x%02x" % rgb, "role": role}
                  for n, rgb, role in PARTS.values()],
        "variants": [
            {"id": "full", "label": "Full capsid", "file": "fmdv-capsid.glb", "hotspots": full_spots},
            {"id": "cutaway", "label": "Cut-away", "file": "fmdv-capsid-cutaway.glb",
             "hotspots": cut_spots},
        ],
    }
    path = OUT_DIR / "fmdv-capsid.details.json"
    path.write_text(json.dumps(details, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {path.name}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pdb", type=Path, help="local copy of 1BBT.pdb (downloaded if absent)")
    ap.add_argument("--spacing", type=float, default=1.2, help="grid step in angstrom")
    ap.add_argument("--sigma", type=float, default=2.8,
                    help="atom Gaussian width in angstrom (larger = smoother, protein shapes rather than atoms)")
    ap.add_argument("--level", type=float, default=0.10, help="iso-level, fraction of max density")
    ap.add_argument("--faces", type=int, default=220_000, help="target triangles per model")
    args = ap.parse_args()
    if args.pdb is None:
        args.pdb = HERE / f"{PDB_ID}.pdb"
        if not args.pdb.exists():
            print(f"downloading {PDB_URL}")
            urllib.request.urlretrieve(PDB_URL, args.pdb)
    build(args)


if __name__ == "__main__":
    main()
