"""Write the studio lighting used by the /3d/ viewer: frontend/static/img/studio-env.hdr.

model-viewer lights a model from an "environment image" (a 360-degree panorama). Its built-in
"neutral" one lights evenly from everywhere, which makes a virus surface look flat. This one is a
dark studio with three soft lights, as in scientific illustration renders:
  key  - large and bright, upper left, in front of the model: main shading
  fill - dim, right and slightly low: keeps the shadow side readable
  rim  - behind, upper right: a thin bright edge that separates the model from the background

Only numpy is needed. Usage (from the repository root):
    python assets/3d/tools/make_studio_env.py
"""
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[2].parent / "frontend" / "static" / "img" / "studio-env.hdr"
W, H = 512, 256

# direction toward the light (camera on +Z looking at the origin, +Y up), radius in degrees,
# linear RGB intensity
LIGHTS = [
    ((-0.62, 0.62, 0.78), 22, (9.0, 8.6, 8.0)),    # key, slightly warm
    ((0.85, -0.12, 0.55), 38, (1.1, 1.25, 1.5)),   # fill, slightly cool
    ((0.45, 0.55, -0.85), 14, (5.0, 5.4, 6.0)),    # rim
]
AMBIENT_TOP, AMBIENT_BOTTOM = np.array([0.10, 0.13, 0.20]), np.array([0.03, 0.035, 0.05])


def directions():
    """Unit direction of every pixel, with three.js's equirectangular mapping."""
    u = (np.arange(W) + 0.5) / W
    v = (np.arange(H) + 0.5) / H
    phi = (u - 0.5) * 2 * np.pi            # u = atan2(z, x) / 2pi + 0.5
    elev = (0.5 - v) * np.pi               # row 0 = straight up
    phi, elev = np.meshgrid(phi, elev)
    return np.stack([np.cos(phi) * np.cos(elev), np.sin(elev), np.sin(phi) * np.cos(elev)], -1)


def render():
    d = directions()
    up = (d[..., 1:2] + 1) / 2
    img = AMBIENT_BOTTOM + (AMBIENT_TOP - AMBIENT_BOTTOM) * up
    for direction, radius, colour in LIGHTS:
        n = np.asarray(direction, float)
        n /= np.linalg.norm(n)
        angle = np.degrees(np.arccos(np.clip(d @ n, -1, 1)))
        img = img + np.exp(-0.5 * (angle / (radius / 2)) ** 2)[..., None] * np.asarray(colour)
    return img.astype(np.float32)


def write_hdr(img, path):
    """Radiance RGBE, flat scanlines (read by three.js RGBELoader, used by model-viewer)."""
    peak = img.max(axis=-1)
    mant, expo = np.frexp(peak)
    scale = np.where(peak > 1e-32, mant * 256.0 / np.maximum(peak, 1e-32), 0)
    rgbe = np.zeros(img.shape[:2] + (4,), np.uint8)
    rgbe[..., :3] = np.clip(img * scale[..., None], 0, 255).astype(np.uint8)
    rgbe[..., 3] = np.where(peak > 1e-32, expo + 128, 0).astype(np.uint8)
    header = f"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y {H} +X {W}\n".encode()
    path.write_bytes(header + rgbe.tobytes())
    print(f"wrote {path} ({path.stat().st_size / 1e3:.0f} kB)")


if __name__ == "__main__":
    write_hdr(render(), OUT)
