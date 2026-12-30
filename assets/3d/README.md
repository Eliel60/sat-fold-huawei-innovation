# assets/3d/ — illustrations and 3D models

Files shown on the `/3d/virus/` page, and the 3D cow of the `/3d/` cow guide and the farmer check. Format of `catalog.json`: see `docs/DATA_CONTRACT.md` §7.

## Add an item (no code change)

1. Copy the file into this folder (`.png`, `.jpg`, `.webp`, `.svg` for images; `.glb` for models).
2. Add an entry to `catalog.json` with a unique `id`, a `title`, `type` (`image` or `model`) and
   `file`.
3. Reload `/3d/virus/`.

Images can be zoomed; models can be rotated with the mouse or a finger.

## Content

- `fmdv-capsid.glb` and `fmdv-capsid-cutaway.glb` — **real 3D structure** of the
  foot-and-mouth disease virus capsid (about 30 nm), built from the measured atom positions of
  PDB entry [1BBT](https://www.rcsb.org/structure/1BBT) (strain BFS 1860, X-ray, 2.6 Å;
  Acharya, Fry, Logan, Stuart; public domain, CC0). The 60 BIOMT symmetry operations rebuild
  the icosahedral shell (308 520 atoms). Gaussian molecular surface (2.8 Å atom width on a
  1.2 Å grid, so protein shapes show rather than single atoms), smoothed (Taubin) before and
  after decimation. One mesh and one material per protein, in soft illustration tones (VP1 blue,
  VP2 green, VP3 red, VP4 gold), shaded by ambient occlusion (atoms around each point) and by
  radial depth cueing (distance from the centre: valleys darker, peaks lighter). The cut-away
  removes the front half; its flat cut face is a separate "Section" part in one plain colour, so
  the shell thickness reads clearly, with VP4 visible inside. About 220 000 triangles and 6 MB each.
  Updated 2026-12-27 (softer colours, smoother surface, depth cue, plain cut face).
- `fmdv-capsid.details.json` — written by the same script: facts, protein parts, both views and
  their labels. Label positions come from the structure: the 5-, 3- and 2-fold axes from the
  BIOMT rotations; the VP1 G-H loop between its resolved ends (residues 134 and 157; residues
  135–156, with the RGD motif at 145–147, are not resolved in 1BBT).
  Rebuild (tools only, not needed to run the site):

  ```powershell
  python -m venv .venv3d
  .venv3d\Scripts\pip install -r assets\3d\tools\requirements.txt
  .venv3d\Scripts\python assets\3d\tools\build_fmdv_capsid.py   # downloads 1BBT.pdb
  python assets\3d\tools\make_studio_env.py                      # lighting, numpy only
  ```

- `cow-exam.glb` and `cow-exam.zones.json` — **cow for the farmer check** (`/alerts/<id>/exam/`),
  written by `tools/build_cow.py` (2026-12-29). A Holstein-like dairy cow modelled from simple
  shapes (signed distance fields blended together, marching cubes, Taubin smoothing), about
  90 000 triangles, 2.4 MB. One mesh and one material per examination zone (Body, Head, Eyes,
  Mouth, Feet, Udder; the rear zone is part of Body), so the page can highlight a zone; black-and-white patches as vertex
  colours. The JSON gives each zone's label position and direction. A teaching model, not a
  scan of a real animal. Rebuild: `.venv3d\Scripts\python assets\3d\tools\build_cow.py`.
- Lighting: `frontend/static/img/studio-env.hdr`, written by `tools/make_studio_env.py`. A dark
  studio with a soft key light (upper left, front), a dim fill (right) and a rim light (behind),
  used by the viewer instead of model-viewer's flat "neutral" lighting.

- `virus-illustration.jpg` — foot-and-mouth disease virus (FMDV) infographic supplied by the
  project team (2026-12-24). Kept only as the design reference for the site's dark theme (see
  `frontend/README.md`); it is no longer listed in `catalog.json`, so `/3d/virus/` does not show it.
  Author and licence are still unknown: do not publish it without them.

Illustrations are educational. They must not be presented as a diagnosis of any animal.
