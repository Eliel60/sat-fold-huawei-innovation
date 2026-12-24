# assets/3d/ — illustrations and 3D models

Files shown on the `/3d/` page. Format of `catalog.json`: see `docs/DATA_CONTRACT.md` §7.

## Add an item (no code change)

1. Copy the file into this folder (`.png`, `.jpg`, `.webp`, `.svg` for images; `.glb` for models).
2. Add an entry to `catalog.json` with a unique `id`, a `title`, `type` (`image` or `model`) and
   `file`.
3. Reload `/3d/`.

Images can be zoomed; models can be rotated with the mouse or a finger.

## Content

- `virus-illustration.jpg` — foot-and-mouth disease virus (FMDV) infographic supplied by the
  project team (2026-12-24). Its `credit` field (author / licence) is still to be filled.
  The site's dark design follows this illustration (see `frontend/README.md`).

Illustrations are educational. They must not be presented as a diagnosis of any animal.
