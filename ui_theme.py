"""Calm color palettes, Windows 11 DWM chrome, and soft antialiased UI components."""

from __future__ import annotations

import ctypes
import tkinter as tk
from tkinter import font as tkfont
from typing import Callable, Optional

from platform_utils import IS_MACOS, IS_WINDOWS

try:
    from PIL import Image, ImageDraw, ImageTk

    HAS_PIL = True
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageDraw = None  # type: ignore[assignment]
    ImageTk = None  # type: ignore[assignment]
    HAS_PIL = False


DEFAULT_THEME = "misty_sage"
THEME_ORDER = ["misty_sage", "warm_linen", "twilight_mist"]

THEMES: dict[str, dict] = {
    "misty_sage": {
        "label": "Emerald Dome",
        "short_label": "Emerald",
        "is_dark": True,
        "swatch": ("#15201D", "#86B8A2", "#DFC08A"),
        "bg_main": "#15201D",
        "bg_surface": "#1C2925",
        "bg_surface_alt": "#22312C",
        "bg_elevated": "#21322C",
        "bg_active_row": "#21362F",
        "border_subtle": "#2B3D37",
        "border_accent": "#4F7465",
        "fg_primary": "#EAEFE9",
        "fg_secondary": "#ABBDB5",
        "fg_muted": "#889B92",
        "accent_primary": "#86B8A2",
        "accent_warm": "#DFC08A",
        "accent_dawn": "#93B5C6",
        "accent_gentle_rose": "#D89592",
        "pill_sage_bg": "#213A31",
        "pill_warm_bg": "#382F21",
        "pill_rose_bg": "#3B2628",
        "pill_muted_bg": "#25322E",
        "alert_adhan_bg": "#1B332B",
        "alert_adhan_accent": "#86B8A2",
        "alert_iqama_bg": "#332B1E",
        "alert_iqama_accent": "#DFC08A",
        "alert_missed_bg": "#382325",
        "alert_missed_accent": "#D89592",
        "btn_bg": "#25342F",
        "btn_hover": "#30433D",
        "btn_fg": "#DFE9E3",
        "btn_primary_bg": "#76A891",
        "btn_primary_hover": "#88B8A2",
        "btn_primary_fg": "#111A17",
        "input_bg": "#121B18",
        "input_border": "#2F413B",
        "input_focus": "#76A891",
        "track_bg": "#2C3E38",
        "sky_top": "#101B18",
        "sky_bottom": "#1C2D27",
        "dome_fill": "#15231E",
        "dome_outline": "#598373",
        "arch_stroke": "#567B6C",
        "star_color": "#DFC08A",
    },
    "warm_linen": {
        "label": "Editorial Paper",
        "short_label": "Paper",
        "is_dark": False,
        "swatch": ("#F7F5F0", "#1F4E3D", "#7A5410"),
        "bg_main": "#F7F5F0",
        "bg_surface": "#EFECE6",
        "bg_surface_alt": "#E2DDD4",
        "bg_elevated": "#D9E2DC",
        "bg_active_row": "#D9E2DC",
        "border_subtle": "#E2DDD4",
        "border_accent": "#1F4E3D",
        "fg_primary": "#181816",
        "fg_secondary": "#636059",
        "fg_muted": "#636059",
        "accent_primary": "#1F4E3D",
        "accent_warm": "#7A5410",
        "accent_dawn": "#446A80",
        "accent_gentle_rose": "#BA1A1A",
        "pill_sage_bg": "#D9E2DC",
        "pill_warm_bg": "#EFE4D0",
        "pill_rose_bg": "#FFDAD6",
        "pill_muted_bg": "#E2DDD4",
        "alert_adhan_bg": "#D9E2DC",
        "alert_adhan_accent": "#1F4E3D",
        "alert_iqama_bg": "#EFE4D0",
        "alert_iqama_accent": "#7A5410",
        "alert_missed_bg": "#FFDAD6",
        "alert_missed_accent": "#93000A",
        "btn_bg": "#EFECE6",
        "btn_hover": "#E2DDD4",
        "btn_fg": "#181816",
        "btn_primary_bg": "#1F4E3D",
        "btn_primary_hover": "#16382C",
        "btn_primary_fg": "#FFFFFF",
        "input_bg": "#F7F5F0",
        "input_border": "#E2DDD4",
        "input_focus": "#1F4E3D",
        "track_bg": "#E2DDD4",
        "sky_top": "#EFECE6",
        "sky_bottom": "#E2DDD4",
        "dome_fill": "#D9E2DC",
        "dome_outline": "#1F4E3D",
        "arch_stroke": "#1F4E3D",
        "star_color": "#7A5410",
    },
    "twilight_mist": {
        "label": "Qibla Night",
        "short_label": "Night",
        "is_dark": True,
        "swatch": ("#161A26", "#90B8CE", "#DFC28C"),
        "bg_main": "#161A26",
        "bg_surface": "#1E2332",
        "bg_surface_alt": "#242A3C",
        "bg_elevated": "#232B3E",
        "bg_active_row": "#232E40",
        "border_subtle": "#2D3448",
        "border_accent": "#526C86",
        "fg_primary": "#E9ECF2",
        "fg_secondary": "#ACB5C7",
        "fg_muted": "#8894AA",
        "accent_primary": "#90B8CE",
        "accent_warm": "#DFC28C",
        "accent_dawn": "#A7A2C9",
        "accent_gentle_rose": "#D9979C",
        "pill_sage_bg": "#213240",
        "pill_warm_bg": "#362F22",
        "pill_rose_bg": "#3B282E",
        "pill_muted_bg": "#272D3E",
        "alert_adhan_bg": "#1D2E3B",
        "alert_adhan_accent": "#90B8CE",
        "alert_iqama_bg": "#332C20",
        "alert_iqama_accent": "#DFC28C",
        "alert_missed_bg": "#372429",
        "alert_missed_accent": "#D9979C",
        "btn_bg": "#272D3F",
        "btn_hover": "#31394F",
        "btn_fg": "#E1E6F0",
        "btn_primary_bg": "#7DA9C0",
        "btn_primary_hover": "#91BACE",
        "btn_primary_fg": "#121620",
        "input_bg": "#131621",
        "input_border": "#30384C",
        "input_focus": "#7DA9C0",
        "track_bg": "#2E384D",
        "sky_top": "#101420",
        "sky_bottom": "#1F273B",
        "dome_fill": "#161B29",
        "dome_outline": "#6483A0",
        "arch_stroke": "#56728C",
        "star_color": "#DFC28C",
    },
}


def get_theme(name: str) -> dict:
    """Return the requested theme dictionary, falling back to Misty Sage."""
    return THEMES.get(name, THEMES[DEFAULT_THEME])


def next_theme_key(current: str) -> str:
    """Cycle to the next curated theme key."""
    if current not in THEME_ORDER:
        return DEFAULT_THEME
    idx = THEME_ORDER.index(current)
    return THEME_ORDER[(idx + 1) % len(THEME_ORDER)]


def _relative_luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    rgb = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def wcag_contrast_ratio(hex_a: str, hex_b: str) -> float:
    """Compute WCAG 2.x contrast ratio between two #RRGGBB colors."""
    lum_a = _relative_luminance(hex_a)
    lum_b = _relative_luminance(hex_b)
    return (max(lum_a, lum_b) + 0.05) / (min(lum_a, lum_b) + 0.05)


def enable_dpi_awareness() -> None:
    """Enable per-monitor/system DPI awareness before creating Tk windows on Windows."""
    if not IS_WINDOWS:
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def hex_to_colorref(hex_color: str) -> int:
    """Convert #RRGGBB hex string to Win32 BGR COLORREF (0x00BBGGRR)."""
    h = hex_color.lstrip("#")
    r = int(h[0:2], 16)
    g = int(h[2:4], 16)
    b = int(h[4:6], 16)
    return (b << 16) | (g << 8) | r


def apply_windows_chrome(win: tk.Misc, theme: dict) -> None:
    """Style the native Windows 11 titlebar, corners, and border to match the theme."""
    if not IS_WINDOWS:
        return
    try:
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id()) or win.winfo_id()
        dwmapi = ctypes.windll.dwmapi
        attrs = [
            (20, 1 if theme["is_dark"] else 0),  # DWMWA_USE_IMMERSIVE_DARK_MODE
            (33, 2),  # DWMWA_WINDOW_CORNER_PREFERENCE -> DWMWCP_ROUND
            (35, hex_to_colorref(theme["bg_main"])),  # DWMWA_CAPTION_COLOR
            (36, hex_to_colorref(theme["fg_muted"])),  # DWMWA_TEXT_COLOR
            (34, hex_to_colorref(theme["border_subtle"])),  # DWMWA_BORDER_COLOR
        ]
        for attr, val in attrs:
            c_val = ctypes.c_int(val)
            dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(hwnd),
                ctypes.c_uint(attr),
                ctypes.byref(c_val),
                ctypes.sizeof(c_val),
            )
    except Exception:
        pass


def resolve_fonts(root: tk.Misc) -> dict[str, str]:
    """Select calm native OS fonts with clean cross-platform fallbacks."""
    try:
        available = set(tkfont.families(root))
    except Exception:
        available = set()

    def _pick(*candidates: str, default: str) -> str:
        for fam in candidates:
            if fam in available:
                return fam
        return default

    if IS_WINDOWS:
        return {
            "display": _pick("Segoe UI Variable Display", "Segoe UI Semibold", "Segoe UI", default="Segoe UI"),
            "body": _pick("Segoe UI Variable Text", "Segoe UI", default="Segoe UI"),
            "mono": _pick("Cascadia Mono", "Consolas", "Segoe UI", default="Consolas"),
        }
    if IS_MACOS:
        return {
            "display": _pick("SF Pro Display", "Helvetica Neue", "Helvetica", default="Helvetica"),
            "body": _pick("SF Pro Text", "Helvetica Neue", "Helvetica", default="Helvetica"),
            "mono": _pick("SF Mono", "Menlo", "Monaco", default="Menlo"),
        }
    return {
        "display": _pick("Inter", "Ubuntu", "Cantarell", "Noto Sans", "DejaVu Sans", default="DejaVu Sans"),
        "body": _pick("Inter", "Ubuntu", "Cantarell", "Noto Sans", "DejaVu Sans", default="DejaVu Sans"),
        "mono": _pick("JetBrains Mono", "Ubuntu Mono", "DejaVu Sans Mono", default="DejaVu Sans Mono"),
    }


def _hex_to_rgba(hex_color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


def _render_rounded_rect_photo(
    width: int,
    height: int,
    radius: int,
    outer_bg: Optional[str],
    fill_bg: str,
    border_color: Optional[str] = None,
    border_width: int = 1,
):
    """Render an antialiased 4x supersampled rounded rectangle PhotoImage."""
    ss = 4
    sw, sh = max(1, width * ss), max(1, height * ss)
    bg_rgba = _hex_to_rgba(outer_bg, 255) if outer_bg else (0, 0, 0, 0)
    img = Image.new("RGBA", (sw, sh), bg_rgba)
    draw = ImageDraw.Draw(img)

    r_ss = max(1, min(radius * ss, min(sw, sh) // 2))
    outline_rgba = _hex_to_rgba(border_color, 255) if border_color else None
    bw_ss = max(1, border_width * ss) if outline_rgba else 0
    draw.rounded_rectangle(
        [0, 0, sw - 1, sh - 1],
        radius=r_ss,
        fill=_hex_to_rgba(fill_bg, 255),
        outline=outline_rgba,
        width=bw_ss,
    )
    resized = img.resize((max(1, width), max(1, height)), Image.Resampling.LANCZOS)
    return ImageTk.PhotoImage(resized)


def create_mosque_emblem_photo(
    size: int,
    fg_hex: str,
    gold_hex: str,
    bg_hex: Optional[str] = None,
):
    """Render an antialiased mosque dome + crescent emblem PhotoImage."""
    if not HAS_PIL:
        return None
    ss = 4
    s = max(16, size * ss)
    bg_rgba = _hex_to_rgba(bg_hex, 255) if bg_hex else (0, 0, 0, 0)
    img = Image.new("RGBA", (s, s), bg_rgba)
    draw = ImageDraw.Draw(img)
    fg = _hex_to_rgba(fg_hex, 255)
    gold = _hex_to_rgba(gold_hex, 255)

    # Base terrace
    draw.rounded_rectangle(
        [round(s * 0.14), round(s * 0.72), round(s * 0.86), round(s * 0.90)],
        radius=max(2, round(s * 0.05)),
        fill=fg,
    )
    # Central mosque dome (pointed onion-arch silhouette)
    draw.pieslice(
        [round(s * 0.22), round(s * 0.34), round(s * 0.78), round(s * 1.02)],
        start=180,
        end=360,
        fill=fg,
    )
    # Dome apex peak
    draw.polygon(
        [
            (round(s * 0.50), round(s * 0.22)),
            (round(s * 0.34), round(s * 0.44)),
            (round(s * 0.66), round(s * 0.44)),
        ],
        fill=fg,
    )
    # Left & right slender minarets
    for mx in (0.17, 0.83):
        x0 = round(s * (mx - 0.045))
        x1 = round(s * (mx + 0.045))
        draw.rectangle([x0, round(s * 0.42), x1, round(s * 0.88)], fill=fg)
        draw.polygon(
            [
                (round(s * mx), round(s * 0.30)),
                (x0, round(s * 0.43)),
                (x1, round(s * 0.43)),
            ],
            fill=fg,
        )
    # Golden spire & crescent finial at apex
    draw.line(
        [(round(s * 0.50), round(s * 0.12)), (round(s * 0.50), round(s * 0.24))],
        fill=gold,
        width=max(2, round(s * 0.04)),
    )
    cr = max(3, round(s * 0.075))
    cx, cy = round(s * 0.50), round(s * 0.11)
    draw.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=gold)
    # Tiny inner doorway arch cutout
    arch_col = bg_rgba if bg_hex else (0, 0, 0, 0)
    draw.pieslice(
        [round(s * 0.41), round(s * 0.64), round(s * 0.59), round(s * 0.90)],
        start=180,
        end=360,
        fill=arch_col,
    )
    draw.rectangle(
        [round(s * 0.41), round(s * 0.76), round(s * 0.59), round(s * 0.90)],
        fill=arch_col,
    )

    resized = img.resize((size, size), Image.Resampling.LANCZOS)
    return ImageTk.PhotoImage(resized)


def _lerp_rgb(c1: tuple[int, int, int, int], c2: tuple[int, int, int, int], t: float) -> tuple[int, int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(round(c1[0] + (c2[0] - c1[0]) * t)),
        int(round(c1[1] + (c2[1] - c1[1]) * t)),
        int(round(c1[2] + (c2[2] - c1[2]) * t)),
        255,
    )


class MosqueSkylineBanner(tk.Canvas):
    """Antialiased mosque skyline silhouette with central dome, twin minarets, and stars."""

    def __init__(
        self,
        parent: tk.Misc,
        theme: dict,
        height: int = 64,
        radius: int = 14,
        cursor: str = "",
    ) -> None:
        self._theme = theme
        self._height = max(44, int(height))
        self._radius = radius
        self._photo = None
        self._last_key: Optional[tuple] = None
        super().__init__(
            parent,
            height=self._height,
            bg=theme["bg_main"],
            bd=0,
            highlightthickness=0,
            cursor=cursor,
        )
        self.bind("<Configure>", self._on_configure)

    def _on_configure(self, _event: tk.Event) -> None:
        self._draw()

    def set_theme(self, theme: dict) -> None:
        self._theme = theme
        self.configure(bg=theme["bg_main"])
        self._last_key = None
        self._draw()

    def _draw(self) -> None:
        w = self.winfo_width()
        h = self._height
        if w <= 8 or h <= 8:
            return
        t = self._theme
        key = (
            w,
            h,
            t["bg_main"],
            t["sky_top"],
            t["sky_bottom"],
            t["dome_fill"],
            t["dome_outline"],
            t["star_color"],
            t["is_dark"],
        )
        if key == self._last_key:
            return
        self._last_key = key
        self.delete("all")

        if not HAS_PIL:
            self.create_rectangle(0, 0, w, h, fill=t["sky_bottom"], outline=t["border_subtle"])
            return

        ss = 4
        sw, sh = w * ss, h * ss
        r_ss = min(self._radius * ss, sh // 2)

        # Build gradient sky inside rounded rectangle mask
        sky = Image.new("RGBA", (sw, sh), _hex_to_rgba(t["sky_bottom"], 255))
        sdraw = ImageDraw.Draw(sky)
        c_top = _hex_to_rgba(t["sky_top"], 255)
        c_bot = _hex_to_rgba(t["sky_bottom"], 255)
        steps = max(16, h)
        for i in range(steps):
            y0 = round(i * sh / steps)
            y1 = round((i + 1) * sh / steps)
            sdraw.rectangle([0, y0, sw, y1], fill=_lerp_rgb(c_top, c_bot, i / max(1, steps - 1)))

        star_rgba = _hex_to_rgba(t["star_color"], 210 if t["is_dark"] else 130)
        outline_rgba = _hex_to_rgba(t["dome_outline"], 255)
        dome_rgba = _hex_to_rgba(t["dome_fill"], 255)

        # Subtle stars (dark themes) or soft horizon glow (light theme)
        if t["is_dark"]:
            star_coords = [
                (0.08, 0.24, 1.8),
                (0.16, 0.16, 1.3),
                (0.29, 0.22, 1.6),
                (0.38, 0.14, 1.2),
                (0.62, 0.15, 1.3),
                (0.71, 0.23, 1.7),
                (0.84, 0.17, 1.4),
                (0.92, 0.26, 1.8),
            ]
            for sx, sy, sr in star_coords:
                px, py, rad = round(sw * sx), round(sh * sy), max(2, round(sr * ss * 0.65))
                sdraw.ellipse([px - rad, py - rad, px + rad, py + rad], fill=star_rgba)
        else:
            # Soft warm sun arc behind the dome
            cx_sun, cy_sun = round(sw * 0.50), round(sh * 0.62)
            rad_sun = round(sh * 0.44)
            glow = _hex_to_rgba(t["accent_warm"], 36)
            sdraw.ellipse([cx_sun - rad_sun, cy_sun - rad_sun, cx_sun + rad_sun, cy_sun + rad_sun], fill=glow)

        # Crescent moon floating quietly in upper-right sky
        mcx, mcy = round(sw * 0.87), round(sh * 0.26)
        mr = max(4, round(sh * 0.105))
        sdraw.ellipse([mcx - mr, mcy - mr, mcx + mr, mcy + mr], fill=star_rgba)
        sdraw.ellipse(
            [mcx - mr + round(mr * 0.55), mcy - mr - round(mr * 0.25), mcx + mr + round(mr * 0.45), mcy + mr - round(mr * 0.35)],
            fill=_lerp_rgb(c_top, c_bot, 0.26),
        )

        # Ground terrace
        base_y = round(sh * 0.82)
        sdraw.rectangle([0, base_y, sw, sh], fill=dome_rgba)

        # Side smaller domes
        for d_cx in (0.31, 0.69):
            dx = round(sw * d_cx)
            dr_w = round(sw * 0.085)
            dr_h = round(sh * 0.28)
            sdraw.pieslice(
                [dx - dr_w, base_y - dr_h, dx + dr_w, base_y + dr_h],
                start=180,
                end=360,
                fill=dome_rgba,
                outline=outline_rgba,
                width=max(2, ss),
            )
            # Small finial
            sdraw.line(
                [(dx, base_y - dr_h - round(sh * 0.07)), (dx, base_y - dr_h)],
                fill=star_rgba,
                width=max(2, ss),
            )

        # Twin slender minarets
        for m_cx in (0.17, 0.83):
            mx = round(sw * m_cx)
            mw = max(4, round(sw * 0.016))
            m_top = round(sh * 0.26)
            bal_y = round(sh * 0.44)
            # Shaft
            sdraw.rectangle(
                [mx - mw, m_top + round(sh * 0.12), mx + mw, sh],
                fill=dome_rgba,
                outline=outline_rgba,
                width=max(2, ss),
            )
            # Balcony gallery
            sdraw.rounded_rectangle(
                [mx - round(mw * 1.65), bal_y, mx + round(mw * 1.65), bal_y + round(sh * 0.065)],
                radius=max(2, ss),
                fill=dome_rgba,
                outline=outline_rgba,
                width=max(2, ss),
            )
            # Pointed spire cap
            sdraw.polygon(
                [
                    (mx, m_top),
                    (mx - mw, m_top + round(sh * 0.14)),
                    (mx + mw, m_top + round(sh * 0.14)),
                ],
                fill=dome_rgba,
                outline=outline_rgba,
            )
            # Finial dot
            fr = max(2, round(ss * 1.1))
            sdraw.ellipse([mx - fr, m_top - fr * 2, mx + fr, m_top], fill=star_rgba)

        # Grand central dome (Mihrab centerpiece)
        cx = sw // 2
        cd_w = round(sw * 0.145)
        cd_h = round(sh * 0.44)
        dome_top = base_y - cd_h
        sdraw.pieslice(
            [cx - cd_w, dome_top, cx + cd_w, base_y + cd_h],
            start=180,
            end=360,
            fill=dome_rgba,
            outline=outline_rgba,
            width=max(2, round(ss * 1.2)),
        )
        # Pointed dome crown
        sdraw.polygon(
            [
                (cx, dome_top - round(sh * 0.09)),
                (cx - round(cd_w * 0.48), dome_top + round(cd_h * 0.24)),
                (cx + round(cd_w * 0.48), dome_top + round(cd_h * 0.24)),
            ],
            fill=dome_rgba,
        )
        # Central golden spire + crescent finial
        finial_top = dome_top - round(sh * 0.20)
        sdraw.line(
            [(cx, finial_top), (cx, dome_top - round(sh * 0.07))],
            fill=star_rgba,
            width=max(2, round(ss * 1.2)),
        )
        f_r = max(3, round(ss * 1.8))
        sdraw.ellipse([cx - f_r, finial_top - f_r, cx + f_r, finial_top + f_r], fill=star_rgba)

        # Warm glowing arched windows along the central sanctuary base
        win_col = _hex_to_rgba(t["accent_warm"], 175 if t["is_dark"] else 120)
        for offset_x in (-0.06, 0.0, 0.06):
            wx = round(cx + sw * offset_x)
            ww = max(3, round(sw * 0.014))
            wh = round(sh * 0.12)
            wy = base_y + round(sh * 0.03)
            sdraw.pieslice([wx - ww, wy - wh // 2, wx + ww, wy + wh // 2], start=180, end=360, fill=win_col)
            sdraw.rectangle([wx - ww, wy, wx + ww, wy + wh // 2], fill=win_col)

        # Clip to rounded card & add subtle border
        mask = Image.new("L", (sw, sh), 0)
        mdraw = ImageDraw.Draw(mask)
        mdraw.rounded_rectangle([0, 0, sw - 1, sh - 1], radius=r_ss, fill=255)

        out = Image.new("RGBA", (sw, sh), _hex_to_rgba(t["bg_main"], 255))
        out.paste(sky, (0, 0), mask)
        odraw = ImageDraw.Draw(out)
        odraw.rounded_rectangle(
            [0, 0, sw - 1, sh - 1],
            radius=r_ss,
            outline=_hex_to_rgba(t["border_accent"], 255),
            width=ss,
        )

        resized = out.resize((w, h), Image.Resampling.LANCZOS)
        self._photo = ImageTk.PhotoImage(resized)
        self.create_image(0, 0, anchor="nw", image=self._photo)


class MihrabArchCard(tk.Frame):
    """Hero card framed with a subtle Islamic Mihrab pointed-arch filigree border."""

    def __init__(
        self,
        parent: tk.Misc,
        outer_bg: str,
        fill_bg: str,
        border_color: str,
        arch_color: str,
        gold_color: str,
        radius: int = 14,
        pad_x: int = 16,
        pad_y: int = 14,
    ) -> None:
        super().__init__(parent, bg=outer_bg, bd=0, highlightthickness=0)
        self._outer_bg = outer_bg
        self._fill_bg = fill_bg
        self._border_color = border_color
        self._arch_color = arch_color
        self._gold_color = gold_color
        self._radius = radius
        self._bg_photo = None
        self._last_key: Optional[tuple] = None

        self._canvas = tk.Canvas(self, bg=outer_bg, bd=0, highlightthickness=0)
        self._canvas.place(x=0, y=0, relwidth=1, relheight=1)

        self.body = tk.Frame(self, bg=fill_bg, bd=0, highlightthickness=0)
        self.body.pack(fill="both", expand=True, padx=pad_x, pady=(pad_y + 4, pad_y))
        self.body.lift()

        self.bind("<Configure>", self._on_configure)

    def _on_configure(self, event: tk.Event) -> None:
        self._redraw(event.width, event.height)

    def set_colors(
        self,
        outer_bg: str,
        fill_bg: str,
        border_color: str,
        arch_color: str,
        gold_color: str,
    ) -> None:
        self._outer_bg = outer_bg
        self._fill_bg = fill_bg
        self._border_color = border_color
        self._arch_color = arch_color
        self._gold_color = gold_color
        self._last_key = None
        self.configure(bg=outer_bg)
        self._canvas.configure(bg=outer_bg)
        self.body.configure(bg=fill_bg)
        self._redraw(self.winfo_width(), self.winfo_height())

    def _redraw(self, w: int, h: int) -> None:
        if w <= 4 or h <= 4:
            return
        key = (w, h, self._outer_bg, self._fill_bg, self._border_color, self._arch_color, self._gold_color, self._radius)
        if key == self._last_key:
            return
        self._last_key = key
        self._canvas.delete("bg")

        if not HAS_PIL:
            self._canvas.create_rectangle(0, 0, w - 1, h - 1, fill=self._fill_bg, outline=self._border_color, tags="bg")
            return

        ss = 4
        sw, sh = w * ss, h * ss
        r_ss = max(2, min(self._radius * ss, min(sw, sh) // 2))
        img = Image.new("RGBA", (sw, sh), _hex_to_rgba(self._outer_bg, 255))
        draw = ImageDraw.Draw(img)

        # Base rounded card
        draw.rounded_rectangle(
            [0, 0, sw - 1, sh - 1],
            radius=r_ss,
            fill=_hex_to_rgba(self._fill_bg, 255),
            outline=_hex_to_rgba(self._border_color, 255),
            width=ss,
        )

        # Subtle pointed Mihrab arch filigree across the top
        arch_rgba = _hex_to_rgba(self._arch_color, 130)
        gold_rgba = _hex_to_rgba(self._gold_color, 185)
        inset = round(6 * ss)
        apex_x = sw // 2
        apex_y = inset + round(2 * ss)
        shoulder_y = inset + round(14 * ss)

        # Left & right gentle ogee/pointed arch curves meeting at apex
        draw.line(
            [
                (inset, sh - inset),
                (inset, shoulder_y),
                (round(sw * 0.28), inset + round(6 * ss)),
                (apex_x, apex_y),
                (round(sw * 0.72), inset + round(6 * ss)),
                (sw - inset, shoulder_y),
                (sw - inset, sh - inset),
            ],
            fill=arch_rgba,
            width=max(2, round(ss * 0.9)),
            joint="curve",
        )

        # Small golden diamond ornament at the arch apex
        d = max(3, round(3.2 * ss))
        draw.polygon(
            [(apex_x, apex_y - d), (apex_x + d, apex_y), (apex_x, apex_y + d), (apex_x - d, apex_y)],
            fill=gold_rgba,
        )

        resized = img.resize((w, h), Image.Resampling.LANCZOS)
        self._bg_photo = ImageTk.PhotoImage(resized)
        self._canvas.create_image(0, 0, anchor="nw", image=self._bg_photo, tags="bg")


def create_crescent_photo(size: int, fg_hex: str, bg_hex: Optional[str] = None):
    """Render an antialiased minimalist crescent moon + star PhotoImage."""
    if not HAS_PIL:
        return None
    ss = 4
    s = max(16, size * ss)
    mask = Image.new("L", (s, s), 0)
    mdraw = ImageDraw.Draw(mask)

    # Outer circle shifted slightly lower-left; cutout circle shifted upper-right
    pad = round(s * 0.10)
    outer_box = [pad, pad, s - pad, s - pad]
    mdraw.ellipse(outer_box, fill=255)
    cut_dx = round(s * 0.25)
    cut_dy = -round(s * 0.16)
    cut_box = [
        pad + cut_dx,
        pad + cut_dy,
        s - pad + cut_dx - round(s * 0.06),
        s - pad + cut_dy - round(s * 0.06),
    ]
    mdraw.ellipse(cut_box, fill=0)

    # Tiny calm star dot in the crescent opening
    sx = round(s * 0.72)
    sy = round(s * 0.29)
    sr = max(2, round(s * 0.075))
    mdraw.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=255)

    bg_rgba = _hex_to_rgba(bg_hex, 255) if bg_hex else (0, 0, 0, 0)
    canvas = Image.new("RGBA", (s, s), bg_rgba)
    fg_layer = Image.new("RGBA", (s, s), _hex_to_rgba(fg_hex, 255))
    canvas.paste(fg_layer, (0, 0), mask)
    resized = canvas.resize((size, size), Image.Resampling.LANCZOS)
    return ImageTk.PhotoImage(resized)


def create_swatch_photo(
    colors: tuple[str, str, str],
    dot_size: int,
    bg_hex: str,
    ring_hex: Optional[str] = None,
):
    """Render 3 crisp circular color swatch dots for theme cards."""
    if not HAS_PIL:
        return None
    ss = 4
    gap = max(3, dot_size // 3)
    w = dot_size * 3 + gap * 2 + 2
    h = dot_size + 2
    img = Image.new("RGBA", (w * ss, h * ss), _hex_to_rgba(bg_hex, 255))
    draw = ImageDraw.Draw(img)
    outline = _hex_to_rgba(ring_hex, 255) if ring_hex else None
    for idx, hex_c in enumerate(colors):
        x0 = (1 + idx * (dot_size + gap)) * ss
        y0 = 1 * ss
        x1 = x0 + dot_size * ss - 1
        y1 = y0 + dot_size * ss - 1
        draw.ellipse(
            [x0, y0, x1, y1],
            fill=_hex_to_rgba(hex_c, 255),
            outline=outline,
            width=ss if outline else 0,
        )
    resized = img.resize((w, h), Image.Resampling.LANCZOS)
    return ImageTk.PhotoImage(resized)


class RoundedFrame(tk.Frame):
    """Container card with antialiased rounded corners and optional 1px hairline border."""

    def __init__(
        self,
        parent: tk.Misc,
        outer_bg: str,
        fill_bg: str,
        border_color: Optional[str] = None,
        radius: int = 12,
        pad_x: int = 12,
        pad_y: int = 10,
        border_width: int = 1,
        cursor: str = "",
    ) -> None:
        super().__init__(parent, bg=outer_bg, bd=0, highlightthickness=0, cursor=cursor)
        self._outer_bg = outer_bg
        self._fill_bg = fill_bg
        self._border_color = border_color
        self._radius = radius
        self._border_width = border_width
        self._bg_photo = None
        self._last_key: Optional[tuple] = None

        self._canvas = tk.Canvas(self, bg=outer_bg, bd=0, highlightthickness=0, cursor=cursor)
        self._canvas.place(x=0, y=0, relwidth=1, relheight=1)

        self.body = tk.Frame(self, bg=fill_bg, bd=0, highlightthickness=0, cursor=cursor)
        self.body.pack(fill="both", expand=True, padx=pad_x, pady=pad_y)
        self.body.lift()

        self.bind("<Configure>", self._on_configure)

    def _on_configure(self, event: tk.Event) -> None:
        self._redraw(event.width, event.height)

    def _redraw(self, w: int, h: int) -> None:
        if w <= 2 or h <= 2:
            return
        key = (w, h, self._outer_bg, self._fill_bg, self._border_color, self._radius, self._border_width)
        if key == self._last_key:
            return
        self._last_key = key

        self._canvas.delete("bg")
        if HAS_PIL:
            self._bg_photo = _render_rounded_rect_photo(
                w,
                h,
                self._radius,
                self._outer_bg,
                self._fill_bg,
                self._border_color,
                self._border_width,
            )
            self._canvas.create_image(0, 0, anchor="nw", image=self._bg_photo, tags="bg")
        else:
            self._canvas.create_rectangle(
                0,
                0,
                w - 1,
                h - 1,
                fill=self._fill_bg,
                outline=self._border_color or self._fill_bg,
                tags="bg",
            )

    def set_colors(self, outer_bg: str, fill_bg: str, border_color: Optional[str] = None) -> None:
        self._outer_bg = outer_bg
        self._fill_bg = fill_bg
        self._border_color = border_color
        self._last_key = None
        self.configure(bg=outer_bg)
        self._canvas.configure(bg=outer_bg)
        self.body.configure(bg=fill_bg)
        self._redraw(self.winfo_width(), self.winfo_height())


class SoftButton(tk.Canvas):
    """Quiet, rounded pill button with smooth hover tint and accurate DPI text sizing."""

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command: Callable[[], None],
        font: tuple,
        outer_bg: str,
        bg: str,
        hover_bg: str,
        fg: str,
        border_color: Optional[str] = None,
        padx: int = 12,
        pady: int = 5,
        radius: int = 10,
        min_width: int = 24,
    ) -> None:
        self._text = text
        self._command = command
        self._font = font
        self._outer_bg = outer_bg
        self._bg = bg
        self._hover_bg = hover_bg
        self._fg = fg
        self._border_color = border_color
        self._padx = padx
        self._pady = pady
        self._radius = radius
        self._min_width = max(24, int(min_width))
        self._hovered = False
        self._photo = None
        self._last_key: Optional[tuple] = None

        w, h = self._measure_size()
        super().__init__(
            parent,
            width=w,
            height=h,
            bg=outer_bg,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        )
        self._btn_w = w
        self._btn_h = h
        self._draw()

        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonRelease-1>", self._on_release)

    def _measure_size(self) -> tuple[int, int]:
        f = tkfont.Font(font=self._font)
        tw = f.measure(self._text)
        th = f.metrics("linespace")
        return max(self._min_width, tw + self._padx * 2), max(22, th + self._pady * 2)

    def _draw(self) -> None:
        fill = self._hover_bg if self._hovered else self._bg
        key = (self._btn_w, self._btn_h, self._text, self._outer_bg, fill, self._fg, self._border_color, self._radius)
        if key == self._last_key:
            return
        self._last_key = key

        self.delete("all")
        if HAS_PIL:
            self._photo = _render_rounded_rect_photo(
                self._btn_w,
                self._btn_h,
                self._radius,
                self._outer_bg,
                fill,
                self._border_color,
                border_width=1,
            )
            self.create_image(0, 0, anchor="nw", image=self._photo)
        else:
            self.create_rectangle(
                0,
                0,
                self._btn_w - 1,
                self._btn_h - 1,
                fill=fill,
                outline=self._border_color or fill,
            )
        self.create_text(
            self._btn_w / 2,
            self._btn_h / 2,
            text=self._text,
            fill=self._fg,
            font=self._font,
            anchor="center",
        )

    def _on_enter(self, _event: tk.Event) -> None:
        self._hovered = True
        self._draw()

    def _on_leave(self, _event: tk.Event) -> None:
        self._hovered = False
        self._draw()

    def _on_release(self, event: tk.Event) -> None:
        if 0 <= event.x <= self._btn_w and 0 <= event.y <= self._btn_h:
            self._command()

    def set_text(self, text: str) -> None:
        if text == self._text:
            return
        self._text = text
        self._btn_w, self._btn_h = self._measure_size()
        self.configure(width=self._btn_w, height=self._btn_h)
        self._last_key = None
        self._draw()

    def set_colors(
        self,
        outer_bg: str,
        bg: str,
        hover_bg: str,
        fg: str,
        border_color: Optional[str] = None,
    ) -> None:
        self._outer_bg = outer_bg
        self._bg = bg
        self._hover_bg = hover_bg
        self._fg = fg
        self._border_color = border_color
        self.configure(bg=outer_bg)
        self._last_key = None
        self._draw()


class CalmCheckbox(tk.Canvas):
    """Antialiased rounded square checkbox bound to a tk.BooleanVar."""

    def __init__(
        self,
        parent: tk.Misc,
        variable: Optional[tk.BooleanVar] = None,
        command: Optional[Callable[[], None]] = None,
        size: int = 19,
        radius: int = 5,
        outer_bg: str = "#202926",
        unchecked_bg: str = "#202926",
        border_color: str = "#4B6A5E",
        hover_border: str = "#86B8A2",
        checked_bg: str = "#86B8A2",
        check_fg: str = "#181F1D",
    ) -> None:
        super().__init__(
            parent,
            width=size,
            height=size,
            bg=outer_bg,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        )
        self.var = variable if variable is not None else tk.BooleanVar(value=False)
        self._command = command
        self._size = size
        self._radius = radius
        self._outer_bg = outer_bg
        self._unchecked_bg = unchecked_bg
        self._border_color = border_color
        self._hover_border = hover_border
        self._checked_bg = checked_bg
        self._check_fg = check_fg
        self._hovered = False
        self._photo = None
        self._last_key: Optional[tuple] = None

        self._trace_id = self.var.trace_add("write", self._on_var_changed)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Destroy>", self._on_destroy)
        self._draw()

    def _on_destroy(self, event: tk.Event) -> None:
        if event.widget is self and self._trace_id:
            try:
                self.var.trace_remove("write", self._trace_id)
            except tk.TclError:
                pass
            self._trace_id = ""

    def _on_var_changed(self, *_args: object) -> None:
        self._draw()

    def _on_enter(self, _event: tk.Event) -> None:
        self._hovered = True
        self._draw()

    def _on_leave(self, _event: tk.Event) -> None:
        self._hovered = False
        self._draw()

    def _on_release(self, event: tk.Event) -> None:
        if 0 <= event.x <= self._size and 0 <= event.y <= self._size:
            self.toggle()

    def toggle(self) -> None:
        self.var.set(not bool(self.var.get()))
        if self._command is not None:
            self._command()

    def _draw(self) -> None:
        checked = bool(self.var.get())
        key = (
            checked,
            self._hovered,
            self._size,
            self._outer_bg,
            self._unchecked_bg,
            self._border_color,
            self._hover_border,
            self._checked_bg,
            self._check_fg,
        )
        if key == self._last_key:
            return
        self._last_key = key

        self.delete("all")
        s = self._size
        if HAS_PIL:
            ss = 4
            S = s * ss
            img = Image.new("RGBA", (S, S), _hex_to_rgba(self._outer_bg, 255))
            draw = ImageDraw.Draw(img)
            r_ss = max(2, min(self._radius * ss, S // 2))
            if checked:
                draw.rounded_rectangle(
                    [0, 0, S - 1, S - 1],
                    radius=r_ss,
                    fill=_hex_to_rgba(self._checked_bg, 255),
                )
                p1 = (round(S * 0.25), round(S * 0.53))
                p2 = (round(S * 0.43), round(S * 0.70))
                p3 = (round(S * 0.76), round(S * 0.32))
                lw = max(ss, round(S * 0.115))
                fg_rgba = _hex_to_rgba(self._check_fg, 255)
                draw.line([p1, p2, p3], fill=fg_rgba, width=lw, joint="curve")
                cap_r = lw // 2
                for px, py in (p1, p2, p3):
                    draw.ellipse([px - cap_r, py - cap_r, px + cap_r, py + cap_r], fill=fg_rgba)
            else:
                border = self._hover_border if self._hovered else self._border_color
                draw.rounded_rectangle(
                    [0, 0, S - 1, S - 1],
                    radius=r_ss,
                    fill=_hex_to_rgba(self._unchecked_bg, 255),
                    outline=_hex_to_rgba(border, 255),
                    width=max(ss, round(ss * 1.4)),
                )
            resized = img.resize((s, s), Image.Resampling.LANCZOS)
            self._photo = ImageTk.PhotoImage(resized)
            self.create_image(0, 0, anchor="nw", image=self._photo)
        else:
            fill = self._checked_bg if checked else self._unchecked_bg
            outline = self._checked_bg if checked else (self._hover_border if self._hovered else self._border_color)
            self.create_rectangle(1, 1, s - 2, s - 2, fill=fill, outline=outline)
            if checked:
                self.create_line(
                    s * 0.25,
                    s * 0.53,
                    s * 0.43,
                    s * 0.70,
                    s * 0.76,
                    s * 0.32,
                    fill=self._check_fg,
                    width=2,
                )

    def set_colors(
        self,
        outer_bg: str,
        unchecked_bg: str,
        border_color: str,
        hover_border: str,
        checked_bg: str,
        check_fg: str,
    ) -> None:
        self._outer_bg = outer_bg
        self._unchecked_bg = unchecked_bg
        self._border_color = border_color
        self._hover_border = hover_border
        self._checked_bg = checked_bg
        self._check_fg = check_fg
        self.configure(bg=outer_bg)
        self._last_key = None
        self._draw()


class StatusPill(tk.Canvas):
    """Compact rounded status badge with change caching so 1Hz ticks do zero extra work."""

    def __init__(
        self,
        parent: tk.Misc,
        font: tuple,
        outer_bg: str,
        pill_bg: str,
        fg: str,
        min_width: int = 82,
        height: int = 23,
        radius: int = 11,
        padx: int = 10,
    ) -> None:
        self._font = font
        self._font_obj = tkfont.Font(font=font)
        self._min_width = min_width
        self._height = height
        self._radius = radius
        self._padx = padx
        self._text = ""
        self._outer_bg = outer_bg
        self._pill_bg = pill_bg
        self._fg = fg
        self._photo = None
        self._last_key: Optional[tuple] = None

        super().__init__(
            parent,
            width=min_width,
            height=height,
            bg=outer_bg,
            bd=0,
            highlightthickness=0,
        )
        self.set_state("Upcoming", outer_bg, pill_bg, fg)

    def set_state(self, text: str, outer_bg: str, pill_bg: str, fg: str) -> None:
        tw = self._font_obj.measure(text)
        w = max(self._min_width, tw + self._padx * 2)
        h = self._height
        key = (text, outer_bg, pill_bg, fg, w, h)
        if key == self._last_key:
            return
        self._last_key = key

        self._text = text
        self._outer_bg = outer_bg
        self._pill_bg = pill_bg
        self._fg = fg
        self.configure(width=w, height=h, bg=outer_bg)
        self.delete("all")

        if HAS_PIL:
            self._photo = _render_rounded_rect_photo(w, h, self._radius, outer_bg, pill_bg, None, 0)
            self.create_image(0, 0, anchor="nw", image=self._photo)
        else:
            self.create_rectangle(0, 0, w - 1, h - 1, fill=pill_bg, outline=pill_bg)

        self.create_text(w / 2, h / 2, text=text, fill=fg, font=self._font, anchor="center")


class CalmProgressBar(tk.Canvas):
    """Slim rounded progress track showing gentle progression between prayer events."""

    def __init__(
        self,
        parent: tk.Misc,
        height: int = 5,
        outer_bg: str = "#26332F",
        track_bg: str = "#2F3E39",
        fill_color: str = "#86B8A2",
    ) -> None:
        super().__init__(parent, height=height, bg=outer_bg, bd=0, highlightthickness=0)
        self._height = height
        self._outer_bg = outer_bg
        self._track_bg = track_bg
        self._fill_color = fill_color
        self._fraction = 0.0
        self._photo = None
        self._last_key: Optional[tuple] = None
        self.bind("<Configure>", self._on_configure)

    def _on_configure(self, _event: tk.Event) -> None:
        self._draw()

    def set_progress(
        self,
        fraction: float,
        outer_bg: Optional[str] = None,
        track_bg: Optional[str] = None,
        fill_color: Optional[str] = None,
    ) -> None:
        self._fraction = max(0.0, min(1.0, float(fraction)))
        if outer_bg is not None:
            self._outer_bg = outer_bg
            self.configure(bg=outer_bg)
        if track_bg is not None:
            self._track_bg = track_bg
        if fill_color is not None:
            self._fill_color = fill_color
        self._draw()

    def _draw(self) -> None:
        w = self.winfo_width()
        h = self._height
        if w <= 4 or h <= 1:
            return
        pct_key = int(round(self._fraction * 1000))
        key = (w, h, pct_key, self._outer_bg, self._track_bg, self._fill_color)
        if key == self._last_key:
            return
        self._last_key = key

        self.delete("all")
        if HAS_PIL:
            ss = 4
            sw, sh = w * ss, h * ss
            r_ss = max(2, sh // 2)
            img = Image.new("RGBA", (sw, sh), _hex_to_rgba(self._outer_bg, 255))
            draw = ImageDraw.Draw(img)
            draw.rounded_rectangle([0, 0, sw - 1, sh - 1], radius=r_ss, fill=_hex_to_rgba(self._track_bg, 255))
            if self._fraction > 0.0:
                fill_w = max(sh, round(sw * self._fraction))
                fill_w = min(sw, fill_w)
                draw.rounded_rectangle(
                    [0, 0, fill_w - 1, sh - 1],
                    radius=r_ss,
                    fill=_hex_to_rgba(self._fill_color, 255),
                )
            resized = img.resize((w, h), Image.Resampling.LANCZOS)
            self._photo = ImageTk.PhotoImage(resized)
            self.create_image(0, 0, anchor="nw", image=self._photo)
        else:
            self.create_rectangle(0, 0, w, h, fill=self._track_bg, outline="")
            if self._fraction > 0.0:
                self.create_rectangle(0, 0, max(h, round(w * self._fraction)), h, fill=self._fill_color, outline="")


class CalmSlider(tk.Canvas):
    """Antialiased horizontal slider with smooth drag, click, and mousewheel support."""

    def __init__(
        self,
        parent: tk.Misc,
        value: int = 75,
        on_change: Optional[Callable[[int], None]] = None,
        on_release: Optional[Callable[[int], None]] = None,
        height: int = 16,
        track_height: int = 5,
        thumb_radius: int = 6,
        outer_bg: str = "#202926",
        track_bg: str = "#2F3E39",
        fill_color: str = "#86B8A2",
        thumb_color: str = "#E6ECE8",
    ) -> None:
        super().__init__(
            parent,
            height=height,
            bg=outer_bg,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        )
        self._value = max(0, min(100, int(value)))
        self._on_change = on_change
        self._on_release = on_release
        self._height = max(10, int(height))
        self._track_height = max(2, int(track_height))
        self._thumb_radius = max(3, int(thumb_radius))
        self._outer_bg = outer_bg
        self._track_bg = track_bg
        self._fill_color = fill_color
        self._thumb_color = thumb_color
        self._photo = None
        self._last_key: Optional[tuple] = None

        self.bind("<Configure>", self._on_configure)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_mouse_release)
        self.bind("<MouseWheel>", self._on_wheel)
        self.bind("<Button-4>", lambda _e: self._apply_value(self._value + 5, notify_change=True, notify_release=True))
        self.bind("<Button-5>", lambda _e: self._apply_value(self._value - 5, notify_change=True, notify_release=True))

    @property
    def value(self) -> int:
        return self._value

    def _on_configure(self, _event: tk.Event) -> None:
        self._draw()

    def _x_to_value(self, x: int, width: Optional[int] = None) -> int:
        w = width if width is not None else self.winfo_width()
        if w <= 2:
            try:
                w = max(2, int(float(self.cget("width"))))
            except Exception:
                w = 120
        pad = self._thumb_radius + 1
        span = w - pad * 2
        if span <= 0:
            return 0 if x <= pad else 100
        frac = max(0.0, min(1.0, (x - pad) / span))
        return int(round(frac * 100))

    def _apply_value(self, value: int, notify_change: bool, notify_release: bool) -> None:
        clamped = max(0, min(100, int(value)))
        changed = clamped != self._value
        self._value = clamped
        self._draw()
        if notify_change and changed and self._on_change is not None:
            self._on_change(clamped)
        if notify_release and self._on_release is not None:
            self._on_release(clamped)

    def _on_press(self, event: tk.Event) -> None:
        self._apply_value(self._x_to_value(event.x), notify_change=True, notify_release=False)

    def _on_drag(self, event: tk.Event) -> None:
        self._apply_value(self._x_to_value(event.x), notify_change=True, notify_release=False)

    def _on_mouse_release(self, event: tk.Event) -> None:
        self._apply_value(self._x_to_value(event.x), notify_change=True, notify_release=True)

    def _on_wheel(self, event: tk.Event) -> None:
        step = 5 if event.delta > 0 else -5
        self._apply_value(self._value + step, notify_change=True, notify_release=True)

    def set_value(self, value: int, notify: bool = False) -> None:
        self._apply_value(value, notify_change=notify, notify_release=False)

    def set_colors(
        self,
        outer_bg: str,
        track_bg: str,
        fill_color: str,
        thumb_color: str,
    ) -> None:
        self._outer_bg = outer_bg
        self._track_bg = track_bg
        self._fill_color = fill_color
        self._thumb_color = thumb_color
        self.configure(bg=outer_bg)
        self._last_key = None
        self._draw()

    def _draw(self) -> None:
        w = self.winfo_width()
        h = self._height
        if w <= 4 or h <= 2:
            return
        key = (w, h, self._value, self._outer_bg, self._track_bg, self._fill_color, self._thumb_color)
        if key == self._last_key:
            return
        self._last_key = key

        self.delete("all")
        pad = self._thumb_radius + 1
        span = max(1, w - pad * 2)
        cx = pad + span * (self._value / 100.0)
        cy = h / 2.0
        th = self._track_height

        if HAS_PIL:
            ss = 4
            sw, sh = w * ss, h * ss
            pad_ss = pad * ss
            cx_ss = round(cx * ss)
            cy_ss = sh // 2
            th_ss = th * ss
            y0 = max(0, cy_ss - th_ss // 2)
            y1 = min(sh - 1, y0 + th_ss)
            r_track = max(2, th_ss // 2)

            img = Image.new("RGBA", (sw, sh), _hex_to_rgba(self._outer_bg, 255))
            draw = ImageDraw.Draw(img)
            draw.rounded_rectangle(
                [pad_ss, y0, max(pad_ss + th_ss, sw - pad_ss), y1],
                radius=r_track,
                fill=_hex_to_rgba(self._track_bg, 255),
            )
            if self._value > 0:
                fill_x1 = max(pad_ss + th_ss, min(sw - pad_ss, cx_ss))
                draw.rounded_rectangle(
                    [pad_ss, y0, fill_x1, y1],
                    radius=r_track,
                    fill=_hex_to_rgba(self._fill_color, 255),
                )
            tr_ss = self._thumb_radius * ss
            draw.ellipse(
                [cx_ss - tr_ss, cy_ss - tr_ss, cx_ss + tr_ss, cy_ss + tr_ss],
                fill=_hex_to_rgba(self._thumb_color, 255),
            )
            resized = img.resize((w, h), Image.Resampling.LANCZOS)
            self._photo = ImageTk.PhotoImage(resized)
            self.create_image(0, 0, anchor="nw", image=self._photo)
        else:
            y0 = cy - th / 2.0
            y1 = cy + th / 2.0
            self.create_rectangle(pad, y0, w - pad, y1, fill=self._track_bg, outline="")
            if self._value > 0:
                self.create_rectangle(pad, y0, max(pad + 2, cx), y1, fill=self._fill_color, outline="")
            tr = self._thumb_radius
            self.create_oval(cx - tr, cy - tr, cx + tr, cy + tr, fill=self._thumb_color, outline="")


class StyledEntry(tk.Frame):
    """Flat hairline-bordered text entry with generous breathing room and focus glow."""

    def __init__(
        self,
        parent: tk.Misc,
        font: tuple,
        bg: str,
        fg: str,
        border_color: str,
        focus_color: str,
        textvariable: Optional[tk.StringVar] = None,
        width: int = 14,
        justify: str = "left",
        padx: int = 7,
        pady: int = 5,
    ) -> None:
        super().__init__(parent, bg=border_color, padx=1, pady=1, bd=0, highlightthickness=0)
        self._bg = bg
        self._fg = fg
        self._border_color = border_color
        self._focus_color = focus_color

        self._inner = tk.Frame(self, bg=bg, padx=padx, pady=pady, bd=0, highlightthickness=0)
        self._inner.pack(fill="both", expand=True)

        self.entry = tk.Entry(
            self._inner,
            textvariable=textvariable,
            width=width,
            font=font,
            bg=bg,
            fg=fg,
            insertbackground=fg,
            selectbackground=focus_color,
            selectforeground=bg,
            relief="flat",
            bd=0,
            highlightthickness=0,
            justify=justify,
        )
        self.entry.pack(fill="both", expand=True)
        self.entry.bind("<FocusIn>", lambda _e: self.configure(bg=self._focus_color))
        self.entry.bind("<FocusOut>", lambda _e: self.configure(bg=self._border_color))

    def set_colors(self, bg: str, fg: str, border_color: str, focus_color: str) -> None:
        self._bg = bg
        self._fg = fg
        self._border_color = border_color
        self._focus_color = focus_color
        self.configure(bg=border_color)
        self._inner.configure(bg=bg)
        self.entry.configure(
            bg=bg,
            fg=fg,
            insertbackground=fg,
            selectbackground=focus_color,
            selectforeground=bg,
        )
