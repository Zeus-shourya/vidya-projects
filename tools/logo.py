"""
Cut the client's logo (tools/logo-source.jpg, white background) into transparent web assets.

    <venv-with-pillow>/python.exe -I tools/logo.py

Writes to src/assets/img/:
    logo.png / logo.webp          full logo, transparent (header; footer shows it on a white badge,
                                  because the halftone sun breaks up when recoloured for dark)
    logo-mark.png                 sun + road only, square (favicon / app icon source)
"""
import pathlib

import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "tools" / "logo-source.jpg"
OUT = ROOT / "src" / "assets" / "img"


def color_to_alpha(rgb):
    """GIMP-style 'colour to alpha' against white: keeps soft edges, no white halo."""
    a = rgb.astype(np.float64) / 255.0
    alpha = (1.0 - a).max(axis=2)            # how far from white
    alpha = np.clip((alpha - 0.06) / 0.94, 0, 1)  # drop JPEG paper noise
    safe = np.where(alpha > 0, alpha, 1)
    col = (a - (1 - alpha)[..., None]) / safe[..., None]
    col = np.clip(col, 0, 1)
    out = np.dstack([col, alpha]) * 255
    return out.round().astype(np.uint8)


def crop_box(alpha, pad):
    ys, xs = np.where(alpha > 24)
    return max(xs.min() - pad, 0), max(ys.min() - pad, 0), xs.max() + pad, ys.max() + pad


def main():
    rgb = np.asarray(Image.open(SRC).convert("RGB"))
    rgba = color_to_alpha(rgb)
    x0, y0, x1, y1 = crop_box(rgba[..., 3], 6)
    full = rgba[y0:y1, x0:x1].copy()
    Image.fromarray(full).save(OUT / "logo.png", optimize=True)
    Image.fromarray(full).save(OUT / "logo.webp", quality=92, method=6)

    # mark: the sun + road band (everything above the wordmark), squared
    h = full.shape[0]
    band = full[: int(h * 0.56)]
    bx0, by0, bx1, by1 = crop_box(band[..., 3], 4)
    mark = band[by0:by1, bx0:bx1]
    side = max(mark.shape[:2]) + 24
    canvas = np.zeros((side, side, 4), np.uint8)
    oy, ox = (side - mark.shape[0]) // 2, (side - mark.shape[1]) // 2
    canvas[oy:oy + mark.shape[0], ox:ox + mark.shape[1]] = mark
    Image.fromarray(canvas).save(OUT / "logo-mark.png", optimize=True)
    print("logo", full.shape[1], "x", full.shape[0], "| mark", side)


if __name__ == "__main__":
    main()
