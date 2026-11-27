"""Generate Mihrab icons for Windows (.ico), macOS (.icns), Linux (.png), and Android mipmaps."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT_DIR / "assets"
ANDROID_RES_DIR = ROOT_DIR / "android" / "app" / "src" / "main" / "res"

BG_HEX = (24, 31, 29, 255)          # #181F1D Misty Sage bg_main
SURFACE_HEX = (32, 41, 38, 255)     # #202926 Subtle inner glow
BORDER_HEX = (75, 106, 94, 255)     # #4B6A5E border_accent
SAGE_HEX = (134, 184, 162, 255)     # #86B8A2 accent_primary
GOLD_HEX = (214, 184, 137, 255)     # #D6B889 accent_warm

ANDROID_DENSITIES: dict[str, int] = {
    "mdpi": 48,
    "hdpi": 72,
    "xhdpi": 96,
    "xxhdpi": 144,
    "xxxhdpi": 192,
}


def render_master_icon(size: int = 1024, circular: bool = False) -> Image.Image:
    """Render a crisp 1024x1024 (2x supersampled) Mihrab icon."""
    ss = 2
    s = size * ss
    canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    pad = round(s * 0.04)
    radius = round(s * 0.22)
    border_w = max(2, round(s * 0.014))

    if circular:
        draw.ellipse(
            [pad, pad, s - pad, s - pad],
            fill=BG_HEX,
            outline=BORDER_HEX,
            width=border_w,
        )
    else:
        draw.rounded_rectangle(
            [pad, pad, s - pad, s - pad],
            radius=radius,
            fill=BG_HEX,
            outline=BORDER_HEX,
            width=border_w,
        )

    # Subtle inner arch / mihrab glow circle
    glow_pad = round(s * 0.14)
    draw.ellipse([glow_pad, glow_pad, s - glow_pad, s - glow_pad], fill=SURFACE_HEX)

    # Crescent moon mask
    mask = Image.new("L", (s, s), 0)
    mdraw = ImageDraw.Draw(mask)
    m_pad = round(s * 0.20)
    mdraw.ellipse([m_pad, m_pad, s - m_pad, s - m_pad], fill=255)

    cut_dx = round(s * 0.18)
    cut_dy = -round(s * 0.11)
    cut_shrink = round(s * 0.05)
    mdraw.ellipse(
        [
            m_pad + cut_dx,
            m_pad + cut_dy,
            s - m_pad + cut_dx - cut_shrink,
            s - m_pad + cut_dy - cut_shrink,
        ],
        fill=0,
    )
    sage_layer = Image.new("RGBA", (s, s), SAGE_HEX)
    canvas.paste(sage_layer, (0, 0), mask)

    # Warm gold 4-point star accent inside crescent opening
    cx = round(s * 0.65)
    cy = round(s * 0.34)
    outer_r = round(s * 0.085)
    inner_r = round(s * 0.032)
    pts = []
    for i in range(8):
        angle = math.pi / 4.0 * i - math.pi / 2.0
        r = outer_r if i % 2 == 0 else inner_r
        pts.append((cx + r * math.cos(angle), cy + r * math.sin(angle)))
    draw = ImageDraw.Draw(canvas)
    draw.polygon(pts, fill=GOLD_HEX)

    return canvas.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    master = render_master_icon(1024, circular=False)
    master_round = render_master_icon(1024, circular=True)

    # Desktop PNG (512x512)
    png_path = ASSETS_DIR / "mihrab.png"
    master.resize((512, 512), Image.Resampling.LANCZOS).save(png_path, format="PNG")

    # Windows multi-size ICO
    ico_path = ASSETS_DIR / "mihrab.ico"
    ico_sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    master.save(ico_path, format="ICO", sizes=ico_sizes)

    # macOS ICNS
    icns_path = ASSETS_DIR / "mihrab.icns"
    master.save(icns_path, format="ICNS")

    # Android mipmap launcher icons
    for density, px in ANDROID_DENSITIES.items():
        mipmap_dir = ANDROID_RES_DIR / f"mipmap-{density}"
        mipmap_dir.mkdir(parents=True, exist_ok=True)
        master.resize((px, px), Image.Resampling.LANCZOS).save(
            mipmap_dir / "ic_launcher.png", format="PNG"
        )
        master_round.resize((px, px), Image.Resampling.LANCZOS).save(
            mipmap_dir / "ic_launcher_round.png", format="PNG"
        )

    print(f"Generated desktop icons in {ASSETS_DIR} and Android mipmaps in {ANDROID_RES_DIR}")


if __name__ == "__main__":
    main()
