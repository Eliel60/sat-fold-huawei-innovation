# assets/3d/ — illustrations and 3D models

Files shown on the `/3d/` page. Format of `catalog.json`: see `docs/DATA_CONTRACT.md` §7.

## Add an item (no code change)

1. Copy the file into this folder (`.png`, `.jpg`, `.webp`, `.svg` for images; `.glb` for models).
2. Add an entry to `catalog.json` with a unique `id`, a `title`, `type` (`image` or `model`) and
   `file`.
3. Reload `/3d/`.

Images can be zoomed; models can be rotated with the mouse or a finger.

## Content

- `fmdv-capsid.glb` — **real 3D structure** of the foot-and-mouth disease virus capsid
  (about 30 nm), built from the measured atom positions of PDB entry
  [1BBT](https://www.rcsb.org/structure/1BBT) (X-ray, 2.6 Å; Acharya, Fry, Logan, Stuart;
  public domain, CC0). The 60 BIOMT symmetry operations rebuild the full icosahedral shell
  (308 520 atoms); a Gaussian molecular surface is coloured by protein: VP1 blue, VP2 green,
  VP3 red, VP4 gold (inside). 250 000 triangles, 6.5 MB. The flexible GH loop of VP1 is not
  resolved in this crystal structure, so it is absent from the model.
  Rebuild (tools only, not needed to run the site):

  ```powershell
  python -m venv .venv3d
  .venv3d\Scripts\pip install -r assets\3d\tools\requirements.txt
  .venv3d\Scripts\python assets\3d\tools\build_fmdv_capsid.py   # downloads 1BBT.pdb
  ```

- `virus-illustration.jpg` — foot-and-mouth disease virus (FMDV) infographic supplied by the
  project team (2026-12-24). Its `credit` field (author / licence) is still to be filled.
  The site's dark design follows this illustration (see `frontend/README.md`).

Illustrations are educational. They must not be presented as a diagnosis of any animal.
