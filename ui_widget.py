"""Peaceful Cross-Platform Desktop Prayer Widget UI with Check-In Alert Popup and Settings."""

from __future__ import annotations

import datetime as dt
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Dict, Optional

from alert_state import ActiveAlert, AlertStateManager
from islamic_content import DailyHadith, DailyVerse, get_daily_hadith, get_daily_verse
from notifier import BeepAlarmController, send_windows_toast
from platform_utils import (
    IS_MACOS,
    create_desktop_shortcut,
    is_autostart_enabled,
    set_autostart,
    startup_label,
)
from prayer_times import (
    CALCULATION_METHODS,
    DISPLAY_NAMES,
    PRAYER_NAMES,
    DayPrayerSchedule,
    PrayerScheduleManager,
    autodetect_location,
    geocode_city,
    recommended_method_for_country,
)
from quran_radio import (
    RADIO_STATE_CONNECTING,
    RADIO_STATE_ERROR,
    RADIO_STATE_PLAYING,
    RADIO_STATE_RECONNECTING,
    RADIO_STATE_STOPPED,
    RADIO_STATION_NAME,
    BroadcastStation,
    QuranRadioPlayer,
    RadioAlertCoordinator,
    resolve_station_for_location,
)
from ui_theme import (
    DEFAULT_THEME,
    THEME_ORDER,
    THEMES,
    CalmCheckbox,
    CalmProgressBar,
    CalmSlider,
    MihrabArchCard,
    MosqueSkylineBanner,
    RoundedFrame,
    SoftButton,
    StatusPill,
    StyledEntry,
    apply_windows_chrome,
    create_crescent_photo,
    create_mosque_emblem_photo,
    create_swatch_photo,
    enable_dpi_awareness,
    get_theme,
    next_theme_key,
    resolve_fonts,
)

DRAG_CURSOR = "openhand" if IS_MACOS else "fleur"

# Uniform status pill styling lookup: (friendly_label, bg_token, fg_token)
STATUS_PILL_MAP: dict[str, tuple[str, str, str]] = {
    "Done": ("Done", "pill_sage_bg", "accent_primary"),
    "Checked": ("Done", "pill_sage_bg", "accent_primary"),
    "Adhan OK": ("Adhan OK", "pill_sage_bg", "accent_primary"),
    "Iqama": ("Iqama", "pill_warm_bg", "accent_warm"),
    "Adhan": ("Adhan", "pill_sage_bg", "accent_primary"),
    "Passed": ("Passed", "pill_muted_bg", "fg_muted"),
    "Upcoming": ("Upcoming", "pill_muted_bg", "fg_secondary"),
}


def is_windows_startup_enabled() -> bool:
    return is_autostart_enabled()


def set_windows_startup(enabled: bool, script_path: Path) -> None:
    set_autostart(enabled, script_path)


def compute_interval_progress(
    sched: DayPrayerSchedule,
    now: dt.datetime,
    next_event: Optional[tuple[str, str, dt.datetime]],
) -> float:
    """Compute gentle 0.0..1.0 progress between the preceding milestone and next event."""
    if next_event is None:
        return 1.0

    _, _, target_dt = next_event
    milestones: list[dt.datetime] = []
    for name in DISPLAY_NAMES:
        if name in sched.adhan:
            milestones.append(sched.adhan[name])
    for name in PRAYER_NAMES:
        if name in sched.iqama:
            milestones.append(sched.iqama[name])

    earlier = [t for t in milestones if t < target_dt]
    if earlier:
        prev_dt = max(earlier)
    else:
        prev_dt = dt.datetime.combine(sched.date, dt.time(0, 0), tzinfo=target_dt.tzinfo)

    total = (target_dt - prev_dt).total_seconds()
    if total <= 0:
        return 1.0
    elapsed = (now - prev_dt).total_seconds()
    return max(0.0, min(1.0, elapsed / total))


def _alert_visual_tokens(alert: ActiveAlert, theme: dict) -> tuple[str, str, str, str, str, str]:
    """Return (bg, accent, eyebrow, heading, subtitle, check_label) for an ActiveAlert."""
    time_str = alert.event_time.strftime("%I:%M %p").lstrip("0")
    prefix = "Test · " if alert.is_test else ""

    if alert.kind == "iqama":
        return (
            theme["alert_iqama_bg"],
            theme["alert_iqama_accent"],
            f"{prefix}Iqama Time",
            f"{alert.prayer} Iqama is Now",
            f"{alert.prayer} Iqama starts at {time_str}.",
            f"Dismiss {alert.prayer} Iqama",
        )
    return (
        theme["alert_adhan_bg"],
        theme["alert_adhan_accent"],
        f"{prefix}Adhan Time",
        f"Time for {alert.prayer} Prayer",
        f"{alert.prayer} Adhan is at {time_str}.",
        f"Dismiss {alert.prayer} Adhan",
    )


class CheckInPopup(tk.Toplevel):
    """Calm always-on-top Adhan/Iqama popup that can be dismissed anytime."""

    def __init__(
        self,
        parent: tk.Tk,
        alert: ActiveAlert,
        on_checkin: Callable[[ActiveAlert], None],
        theme: Optional[dict] = None,
        scale: float = 1.0,
        fonts: Optional[dict[str, str]] = None,
    ) -> None:
        super().__init__(parent)
        self.alert = alert
        self.on_checkin = on_checkin
        self.theme = theme or get_theme(DEFAULT_THEME)
        self._scale = max(1.0, float(scale))
        self._fonts = fonts or resolve_fonts(parent)
        self.checked_var = tk.BooleanVar(value=False)
        self._icon_photo = None

        self.overrideredirect(False)
        self.attributes("-topmost", True)
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self._on_close_attempt)

        self._build_ui()
        self.apply_theme(self.theme)
        self._center_window()
        self.lift()
        self.focus_force()

    def _s(self, px: int) -> int:
        return max(1, round(px * self._scale))

    def _center_window(self) -> None:
        self.update_idletasks()
        w = max(self._s(430), self.winfo_reqwidth())
        h = self.winfo_reqheight()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = max(12, (sw - w) // 2)
        y = max(12, (sh - h) // 3)
        self.geometry(f"{w}x{h}+{x}+{y}")

    def _on_close_attempt(self) -> None:
        self.on_checkin(self.alert)
        self.destroy()

    def _build_ui(self) -> None:
        t = self.theme
        s = self._s
        bg, accent, eyebrow, heading, subtitle, check_label = _alert_visual_tokens(self.alert, t)

        self.title(f"{eyebrow} — {self.alert.prayer}")
        self.configure(bg=t["bg_main"])

        self._top_strip = tk.Frame(self, bg=accent, height=s(4), bd=0, highlightthickness=0)
        self._top_strip.pack(fill="x")

        self._wrap = tk.Frame(self, bg=t["bg_main"], padx=s(16), pady=s(14))
        self._wrap.pack(fill="both", expand=True)

        self._card = RoundedFrame(
            self._wrap,
            outer_bg=t["bg_main"],
            fill_bg=bg,
            border_color=accent,
            radius=s(14),
            pad_x=s(18),
            pad_y=s(16),
        )
        self._card.pack(fill="both", expand=True)

        body = self._card.body
        self._eyebrow_lbl = tk.Label(
            body,
            text=eyebrow,
            font=(self._fonts["body"], 9, "bold"),
            fg=accent,
            bg=bg,
            anchor="w",
        )
        self._eyebrow_lbl.pack(anchor="w")

        self._heading_lbl = tk.Label(
            body,
            text=heading,
            font=(self._fonts["display"], 15, "bold"),
            fg=t["fg_primary"],
            bg=bg,
            anchor="w",
        )
        self._heading_lbl.pack(anchor="w", pady=(s(2), s(6)))

        self._subtitle_lbl = tk.Label(
            body,
            text=subtitle,
            font=(self._fonts["body"], 9),
            fg=t["fg_secondary"],
            bg=bg,
            justify="left",
            wraplength=s(365),
            anchor="w",
        )
        self._subtitle_lbl.pack(anchor="w", pady=(0, s(14)))

        self._chk_card = RoundedFrame(
            body,
            outer_bg=bg,
            fill_bg=t["bg_surface"],
            border_color=accent,
            radius=s(10),
            pad_x=s(12),
            pad_y=s(10),
            cursor="hand2",
        )
        self._chk_card.pack(fill="x", pady=(0, s(10)))

        chk_row = self._chk_card.body
        self._chk = CalmCheckbox(
            chk_row,
            variable=self.checked_var,
            command=self._on_checked,
            size=s(20),
            radius=s(5),
            outer_bg=t["bg_surface"],
            unchecked_bg=t["bg_surface"],
            border_color=accent,
            hover_border=t["fg_primary"],
            checked_bg=accent,
            check_fg=t["bg_main"],
        )
        self._chk.pack(side="left")

        self._chk_lbl = tk.Label(
            chk_row,
            text=check_label,
            font=(self._fonts["body"], 10, "bold"),
            fg=t["fg_primary"],
            bg=t["bg_surface"],
            cursor="hand2",
            anchor="w",
        )
        self._chk_lbl.pack(side="left", padx=(s(10), 0), fill="x", expand=True)

        for widget in (self._chk_card, self._chk_card._canvas, chk_row, self._chk_lbl):
            widget.bind("<ButtonRelease-1>", lambda _e: self._chk.toggle())

        self._hint_lbl = tk.Label(
            body,
            text="Click above or close this window to dismiss.",
            font=(self._fonts["body"], 8, "italic"),
            fg=t["fg_muted"],
            bg=bg,
            anchor="w",
        )
        self._hint_lbl.pack(anchor="w")

    def apply_theme(self, theme: dict) -> None:
        self.theme = theme
        t = theme
        bg, accent, *_ = _alert_visual_tokens(self.alert, t)

        self.configure(bg=t["bg_main"])
        self._top_strip.configure(bg=accent)
        self._wrap.configure(bg=t["bg_main"])
        self._card.set_colors(t["bg_main"], bg, accent)
        self._eyebrow_lbl.configure(fg=accent, bg=bg)
        self._heading_lbl.configure(fg=t["fg_primary"], bg=bg)
        self._subtitle_lbl.configure(fg=t["fg_secondary"], bg=bg)
        self._chk_card.set_colors(bg, t["bg_surface"], accent)
        self._chk.set_colors(
            t["bg_surface"],
            t["bg_surface"],
            accent,
            t["fg_primary"],
            accent,
            t["bg_main"],
        )
        self._chk_lbl.configure(fg=t["fg_primary"], bg=t["bg_surface"])
        self._hint_lbl.configure(fg=t["fg_muted"], bg=bg)

        self._icon_photo = create_crescent_photo(self._s(24), t["accent_primary"])
        if self._icon_photo is not None:
            try:
                self.iconphoto(False, self._icon_photo)
            except tk.TclError:
                pass
        apply_windows_chrome(self, t)

    def _on_checked(self) -> None:
        if self.checked_var.get():
            self.on_checkin(self.alert)
            self.destroy()


class SettingsDialog(tk.Toplevel):
    """Calm, spacious two-column settings and test-alert dialog."""

    def __init__(
        self,
        parent: "PrayerWidgetApp",
        config: dict,
        main_script: Path,
        on_save: Callable[[dict], None],
        on_test: Callable[[str], None],
    ) -> None:
        super().__init__(parent.root)
        self.parent_app = parent
        self.config_data = dict(config)
        self.main_script = main_script
        self.on_save = on_save
        self.on_test = on_test

        self.theme = dict(parent._theme)
        self._scale = parent._scale
        self._fonts = parent._fonts
        self._swatch_photos: dict[str, object] = {}
        self._theme_cards: dict[str, tuple[RoundedFrame, tk.Label, tk.Label]] = {}
        self._madhhab_pills: dict[str, tuple[RoundedFrame, tk.Label]] = {}
        self._icon_photo = None

        self.selected_theme_var = tk.StringVar(value=self.config_data.get("theme", parent._theme_key))
        self.language_var = tk.StringVar(value=str(self.config_data.get("language", "en")))

        self.title("Prayer Widget Settings")
        self.configure(bg=self.theme["bg_main"])
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self.transient(parent.root)
        self.grab_set()

        self._configure_ttk_styles()
        self._build_ui()
        self._apply_icon_and_chrome()

        self.update_idletasks()
        w = max(self._s(700), self.winfo_reqwidth())
        h = self.winfo_reqheight()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w = min(w, sw - 32)
        h = min(h, sh - 48)
        x = max(12, (sw - w) // 2)
        y = max(12, (sh - h) // 2)
        self.geometry(f"{w}x{h}+{x}+{y}")

    def _s(self, px: int) -> int:
        return max(1, round(px * self._scale))

    def _apply_icon_and_chrome(self) -> None:
        self._icon_photo = create_crescent_photo(self._s(24), self.theme["accent_primary"])
        if self._icon_photo is not None:
            try:
                self.iconphoto(False, self._icon_photo)
            except tk.TclError:
                pass
        apply_windows_chrome(self, self.theme)

    def _configure_ttk_styles(self) -> None:
        t = self.theme
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Calm.TCombobox",
            fieldbackground=t["input_bg"],
            background=t["btn_bg"],
            foreground=t["fg_primary"],
            bordercolor=t["input_border"],
            lightcolor=t["input_border"],
            darkcolor=t["input_border"],
            arrowcolor=t["fg_secondary"],
            selectbackground=t["bg_elevated"],
            selectforeground=t["fg_primary"],
            padding=4,
        )
        style.map(
            "Calm.TCombobox",
            fieldbackground=[("readonly", t["input_bg"])],
            foreground=[("readonly", t["fg_primary"])],
            background=[("active", t["btn_hover"]), ("readonly", t["btn_bg"])],
            bordercolor=[("focus", t["input_focus"])],
        )
        self.option_add("*TCombobox*Listbox*Background", t["input_bg"])
        self.option_add("*TCombobox*Listbox*Foreground", t["fg_primary"])
        self.option_add("*TCombobox*Listbox*selectBackground", t["bg_active_row"])
        self.option_add("*TCombobox*Listbox*selectForeground", t["fg_primary"])

    def _make_card(self, parent: tk.Misc, title: str, accent_key: str = "accent_primary") -> RoundedFrame:
        t = self.theme
        s = self._s
        card = RoundedFrame(
            parent,
            outer_bg=t["bg_main"],
            fill_bg=t["bg_surface"],
            border_color=t["border_subtle"],
            radius=s(12),
            pad_x=s(14),
            pad_y=s(12),
        )
        tk.Label(
            card.body,
            text=title,
            font=(self._fonts["body"], 9, "bold"),
            fg=t[accent_key],
            bg=t["bg_surface"],
            anchor="w",
        ).pack(anchor="w", pady=(0, s(8)))
        return card

    def _make_entry(
        self,
        parent: tk.Misc,
        var: tk.StringVar,
        width: int = 14,
        justify: str = "left",
    ) -> StyledEntry:
        t = self.theme
        return StyledEntry(
            parent,
            font=(self._fonts["body"], 9),
            bg=t["input_bg"],
            fg=t["fg_primary"],
            border_color=t["input_border"],
            focus_color=t["input_focus"],
            textvariable=var,
            width=width,
            justify=justify,
            padx=self._s(6),
            pady=self._s(4),
        )

    def _build_ui(self) -> None:
        t = self.theme
        s = self._s
        main = tk.Frame(self, bg=t["bg_main"], padx=s(18), pady=s(14))
        main.pack(fill="both", expand=True)

        # Header
        header = tk.Frame(main, bg=t["bg_main"])
        header.pack(fill="x", pady=(0, s(12)))
        tk.Label(
            header,
            text="Settings",
            font=(self._fonts["display"], 16, "bold"),
            fg=t["fg_primary"],
            bg=t["bg_main"],
        ).pack(anchor="w")
        tk.Label(
            header,
            text="Personalize appearance, location, Iqama delays, and gentle alerts.",
            font=(self._fonts["body"], 9),
            fg=t["fg_secondary"],
            bg=t["bg_main"],
        ).pack(anchor="w", pady=(s(2), 0))

        # Two-column layout
        cols = tk.Frame(main, bg=t["bg_main"])
        cols.pack(fill="both", expand=True)
        cols.columnconfigure(0, weight=1, uniform="settings_col")
        cols.columnconfigure(1, weight=1, uniform="settings_col")

        left_col = tk.Frame(cols, bg=t["bg_main"])
        left_col.grid(row=0, column=0, sticky="nsew", padx=(0, s(8)))
        right_col = tk.Frame(cols, bg=t["bg_main"])
        right_col.grid(row=0, column=1, sticky="nsew", padx=(s(8), 0))

        # --- LEFT COLUMN ---
        # 1. Appearance
        app_card = self._make_card(left_col, "Appearance")
        app_card.pack(fill="x", pady=(0, s(10)))
        theme_row = tk.Frame(app_card.body, bg=t["bg_surface"])
        theme_row.pack(fill="x")
        for idx, key in enumerate(THEME_ORDER):
            theme_row.columnconfigure(idx, weight=1, uniform="theme_tile")
            cfg = THEMES[key]
            tile = RoundedFrame(
                theme_row,
                outer_bg=t["bg_surface"],
                fill_bg=t["bg_main"],
                border_color=t["border_subtle"],
                radius=s(9),
                pad_x=s(8),
                pad_y=s(7),
                cursor="hand2",
            )
            pad_r = 0 if idx == len(THEME_ORDER) - 1 else s(6)
            tile.grid(row=0, column=idx, sticky="nsew", padx=(0, pad_r))

            sw_lbl = tk.Label(tile.body, bg=t["bg_main"], cursor="hand2")
            sw_lbl.pack(anchor="center", pady=(0, s(4)))

            name_lbl = tk.Label(
                tile.body,
                text=cfg["label"],
                font=(self._fonts["body"], 8, "bold"),
                fg=t["fg_primary"],
                bg=t["bg_main"],
                cursor="hand2",
            )
            name_lbl.pack(anchor="center")

            for w in (tile, tile._canvas, tile.body, sw_lbl, name_lbl):
                w.bind("<ButtonRelease-1>", lambda _e, k=key: self._select_theme(k))

            self._theme_cards[key] = (tile, sw_lbl, name_lbl)
        self._refresh_theme_cards()

        lang_row = tk.Frame(app_card.body, bg=t["bg_surface"])
        lang_row.pack(fill="x", pady=(s(10), 0))
        tk.Label(lang_row, text="Language", bg=t["bg_surface"], fg=t["fg_secondary"], font=(self._fonts["body"], 9)).pack(side="left", padx=(0, s(10)))
        self._lang_keys = ["en", "ar"]
        self.lang_combo = ttk.Combobox(
            lang_row,
            values=["English", "العربية"],
            state="readonly",
            style="Calm.TCombobox",
            font=(self._fonts["body"], 9),
            width=14,
        )
        cur_lang = self.language_var.get()
        self.lang_combo.current(self._lang_keys.index(cur_lang) if cur_lang in self._lang_keys else 0)
        self.lang_combo.pack(side="left")

        # 2. Location
        loc_card = self._make_card(left_col, "Location")
        loc_card.pack(fill="x", pady=(0, s(10)))
        loc_grid = tk.Frame(loc_card.body, bg=t["bg_surface"])
        loc_grid.pack(fill="x")
        loc_grid.columnconfigure(1, weight=1)
        loc_grid.columnconfigure(3, weight=1)

        self.city_var = tk.StringVar(value=self.config_data.get("city", "Riyadh"))
        self.country_var = tk.StringVar(value=self.config_data.get("country", "Saudi Arabia"))
        self.lat_var = tk.StringVar(value=str(self.config_data.get("lat", 24.7136)))
        self.lon_var = tk.StringVar(value=str(self.config_data.get("lon", 46.6753)))

        lbl_opts = {"bg": t["bg_surface"], "fg": t["fg_secondary"], "font": (self._fonts["body"], 9)}
        tk.Label(loc_grid, text="City", **lbl_opts).grid(row=0, column=0, sticky="w", padx=(0, s(6)), pady=(0, s(6)))
        self._make_entry(loc_grid, self.city_var, width=13).grid(row=0, column=1, sticky="ew", padx=(0, s(10)), pady=(0, s(6)))
        tk.Label(loc_grid, text="Country", **lbl_opts).grid(row=0, column=2, sticky="w", padx=(0, s(6)), pady=(0, s(6)))
        self._make_entry(loc_grid, self.country_var, width=13).grid(row=0, column=3, sticky="ew", pady=(0, s(6)))

        tk.Label(loc_grid, text="Lat", **lbl_opts).grid(row=1, column=0, sticky="w", padx=(0, s(6)))
        self._make_entry(loc_grid, self.lat_var, width=13).grid(row=1, column=1, sticky="ew", padx=(0, s(10)))
        tk.Label(loc_grid, text="Lon", **lbl_opts).grid(row=1, column=2, sticky="w", padx=(0, s(6)))
        self._make_entry(loc_grid, self.lon_var, width=13).grid(row=1, column=3, sticky="ew")

        loc_btns = tk.Frame(loc_card.body, bg=t["bg_surface"])
        loc_btns.pack(fill="x", pady=(s(10), 0))
        SoftButton(
            loc_btns,
            text="Lookup City",
            command=self._lookup_city,
            font=(self._fonts["body"], 8, "bold"),
            outer_bg=t["bg_surface"],
            bg=t["btn_bg"],
            hover_bg=t["btn_hover"],
            fg=t["btn_fg"],
            border_color=t["border_subtle"],
            padx=s(10),
            pady=s(4),
            radius=s(8),
        ).pack(side="left", padx=(0, s(8)))
        SoftButton(
            loc_btns,
            text="Auto-Detect",
            command=self._autodetect,
            font=(self._fonts["body"], 8, "bold"),
            outer_bg=t["bg_surface"],
            bg=t["bg_elevated"],
            hover_bg=t["bg_active_row"],
            fg=t["accent_primary"],
            border_color=t["border_accent"],
            padx=s(10),
            pady=s(4),
            radius=s(8),
        ).pack(side="left")

        self.auto_location_var = tk.BooleanVar(value=bool(self.config_data.get("auto_location", True)))
        auto_loc_row = tk.Frame(loc_card.body, bg=t["bg_surface"], cursor="hand2")
        auto_loc_row.pack(fill="x", pady=(s(9), 0))
        auto_loc_chk = CalmCheckbox(
            auto_loc_row,
            variable=self.auto_location_var,
            size=s(18),
            radius=s(5),
            outer_bg=t["bg_surface"],
            unchecked_bg=t["input_bg"],
            border_color=t["border_accent"],
            hover_border=t["accent_primary"],
            checked_bg=t["accent_primary"],
            check_fg=t["btn_primary_fg"],
        )
        auto_loc_chk.pack(side="left")
        auto_loc_lbl = tk.Label(
            auto_loc_row,
            text="Use device location & regional broadcast automatically",
            font=(self._fonts["body"], 9),
            fg=t["fg_primary"],
            bg=t["bg_surface"],
            cursor="hand2",
        )
        auto_loc_lbl.pack(side="left", padx=(s(8), 0))
        auto_loc_lbl.bind("<ButtonRelease-1>", lambda _e: auto_loc_chk.toggle())

        # 3. Calculation & Accuracy
        calc_card = self._make_card(left_col, "Calculation & Accuracy")
        calc_card.pack(fill="both", expand=True)
        cb = calc_card.body

        method_keys = list(CALCULATION_METHODS.keys())
        method_labels = [CALCULATION_METHODS[k]["name"] for k in method_keys]
        current_method = self.config_data.get("method", "umm_al_qura")
        current_idx = method_keys.index(current_method) if current_method in method_keys else 0
        self._method_keys = method_keys

        tk.Label(cb, text="Method", bg=t["bg_surface"], fg=t["fg_secondary"], font=(self._fonts["body"], 9)).pack(anchor="w")
        self.method_combo = ttk.Combobox(cb, values=method_labels, state="readonly", style="Calm.TCombobox", font=(self._fonts["body"], 9))
        self.method_combo.current(current_idx)
        self.method_combo.pack(fill="x", pady=(s(4), s(10)))

        madhhab_row = tk.Frame(cb, bg=t["bg_surface"])
        madhhab_row.pack(fill="x", pady=(0, s(10)))
        tk.Label(madhhab_row, text="Asr Madhhab", bg=t["bg_surface"], fg=t["fg_secondary"], font=(self._fonts["body"], 9)).pack(side="left", padx=(0, s(10)))

        self.madhhab_var = tk.StringVar(value=self.config_data.get("madhhab", "standard"))
        for m_val, m_label in (("standard", "Standard"), ("hanafi", "Hanafi")):
            pill = RoundedFrame(
                madhhab_row,
                outer_bg=t["bg_surface"],
                fill_bg=t["bg_main"],
                border_color=t["border_subtle"],
                radius=s(8),
                pad_x=s(10),
                pad_y=s(4),
                cursor="hand2",
            )
            pill.pack(side="left", padx=(0, s(6)))
            mlbl = tk.Label(pill.body, text=m_label, font=(self._fonts["body"], 8, "bold"), fg=t["fg_primary"], bg=t["bg_main"], cursor="hand2")
            mlbl.pack()
            for w in (pill, pill._canvas, pill.body, mlbl):
                w.bind("<ButtonRelease-1>", lambda _e, v=m_val: self._select_madhhab(v))
            self._madhhab_pills[m_val] = (pill, mlbl)
        self._refresh_madhhab_pills()

        self.use_api_var = tk.BooleanVar(value=bool(self.config_data.get("use_aladhan_api", True)))
        api_row = tk.Frame(cb, bg=t["bg_surface"], cursor="hand2")
        api_row.pack(fill="x")
        api_chk = CalmCheckbox(
            api_row,
            variable=self.use_api_var,
            size=s(18),
            radius=s(5),
            outer_bg=t["bg_surface"],
            unchecked_bg=t["input_bg"],
            border_color=t["border_accent"],
            hover_border=t["accent_primary"],
            checked_bg=t["accent_primary"],
            check_fg=t["btn_primary_fg"],
        )
        api_chk.pack(side="left")
        api_lbl = tk.Label(
            api_row,
            text="Sync with Aladhan API (offline fallback)",
            font=(self._fonts["body"], 9),
            fg=t["fg_primary"],
            bg=t["bg_surface"],
            cursor="hand2",
        )
        api_lbl.pack(side="left", padx=(s(8), 0))
        api_lbl.bind("<ButtonRelease-1>", lambda _e: api_chk.toggle())

        # --- RIGHT COLUMN ---
        # 4. Iqama Delays & Minute Adjustments
        iq_card = self._make_card(right_col, "Iqama Delays & Adjustments", accent_key="accent_warm")
        iq_card.pack(fill="x", pady=(0, s(10)))
        iq_grid = tk.Frame(iq_card.body, bg=t["bg_surface"])
        iq_grid.pack(fill="x")
        iq_grid.columnconfigure(0, weight=1)

        hdr_opts = {"bg": t["bg_surface"], "fg": t["fg_muted"], "font": (self._fonts["body"], 8, "bold")}
        tk.Label(iq_grid, text="Prayer", anchor="w", **hdr_opts).grid(row=0, column=0, sticky="w", pady=(0, s(4)))
        tk.Label(iq_grid, text="Iqama (+m)", **hdr_opts).grid(row=0, column=1, padx=s(8), pady=(0, s(4)))
        tk.Label(iq_grid, text="Offset (±m)", **hdr_opts).grid(row=0, column=2, padx=(s(8), 0), pady=(0, s(4)))

        self.iqama_vars: Dict[str, tk.StringVar] = {}
        self.adj_vars: Dict[str, tk.StringVar] = {}
        iqama_cfg = self.config_data.get("iqama_minutes", {})
        adj_cfg = self.config_data.get("adjustments", {})

        for idx, name in enumerate(PRAYER_NAMES, start=1):
            tk.Label(
                iq_grid,
                text=name,
                bg=t["bg_surface"],
                fg=t["fg_primary"],
                font=(self._fonts["body"], 9, "bold"),
                anchor="w",
            ).grid(row=idx, column=0, sticky="w", pady=s(3))

            iv = tk.StringVar(value=str(iqama_cfg.get(name, 15)))
            av = tk.StringVar(value=str(adj_cfg.get(name, 0)))
            self.iqama_vars[name] = iv
            self.adj_vars[name] = av

            self._make_entry(iq_grid, iv, width=6, justify="center").grid(row=idx, column=1, padx=s(8), pady=s(3))
            self._make_entry(iq_grid, av, width=6, justify="center").grid(row=idx, column=2, padx=(s(8), 0), pady=s(3))

        # 5. Behavior, Adhan Voice & Startup
        al_card = self._make_card(right_col, "Adhan Voice & Behavior")
        al_card.pack(fill="x", pady=(0, s(10)))
        ab = al_card.body

        voice_row = tk.Frame(ab, bg=t["bg_surface"])
        voice_row.pack(fill="x", pady=(0, s(8)))
        tk.Label(voice_row, text="Adhan Voice", bg=t["bg_surface"], fg=t["fg_secondary"], font=(self._fonts["body"], 9)).pack(anchor="w")

        self._voice_keys = ["default", "custom"]
        voice_labels = [
            "Default Adhan (Recorded)",
            "Custom Audio File (.mp3 / .wav)",
        ]
        cur_voice = str(self.config_data.get("adhan_voice", "default"))
        v_idx = self._voice_keys.index(cur_voice) if cur_voice in self._voice_keys else 0
        self.voice_combo = ttk.Combobox(voice_row, values=voice_labels, state="readonly", style="Calm.TCombobox", font=(self._fonts["body"], 9))
        self.voice_combo.current(v_idx)
        self.voice_combo.pack(fill="x", pady=(s(4), s(6)))

        custom_row = tk.Frame(voice_row, bg=t["bg_surface"])
        custom_row.pack(fill="x")
        self.custom_adhan_var = tk.StringVar(value=str(self.config_data.get("adhan_custom_path", "")))
        self._make_entry(custom_row, self.custom_adhan_var, width=22).pack(side="left", fill="x", expand=True, padx=(0, s(6)))
        SoftButton(
            custom_row,
            text="Browse",
            command=self._browse_adhan_file,
            font=(self._fonts["body"], 8, "bold"),
            outer_bg=t["bg_surface"],
            bg=t["btn_bg"],
            hover_bg=t["btn_hover"],
            fg=t["btn_fg"],
            border_color=t["border_subtle"],
            padx=s(10),
            pady=s(4),
            radius=s(8),
        ).pack(side="right")

        self.topmost_var = tk.BooleanVar(value=bool(self.config_data.get("always_on_top", True)))
        self.startup_var = tk.BooleanVar(value=is_windows_startup_enabled())

        chk_row = tk.Frame(ab, bg=t["bg_surface"])
        chk_row.pack(fill="x")
        for var, label_txt, right_pad in (
            (self.topmost_var, "Always on Top", s(16)),
            (self.startup_var, startup_label(), 0),
        ):
            item = tk.Frame(chk_row, bg=t["bg_surface"], cursor="hand2")
            item.pack(side="left", padx=(0, right_pad))
            c = CalmCheckbox(
                item,
                variable=var,
                size=s(18),
                radius=s(5),
                outer_bg=t["bg_surface"],
                unchecked_bg=t["input_bg"],
                border_color=t["border_accent"],
                hover_border=t["accent_primary"],
                checked_bg=t["accent_primary"],
                check_fg=t["btn_primary_fg"],
            )
            c.pack(side="left")
            lbl = tk.Label(item, text=label_txt, font=(self._fonts["body"], 9), fg=t["fg_primary"], bg=t["bg_surface"], cursor="hand2")
            lbl.pack(side="left", padx=(s(7), 0))
            lbl.bind("<ButtonRelease-1>", lambda _e, box=c: box.toggle())

        if not IS_MACOS:
            shortcut_row = tk.Frame(ab, bg=t["bg_surface"])
            shortcut_row.pack(fill="x", pady=(s(10), 0))
            SoftButton(
                shortcut_row,
                text="Create Desktop Icon",
                command=self._create_desktop_icon,
                font=(self._fonts["body"], 8, "bold"),
                outer_bg=t["bg_surface"],
                bg=t["btn_bg"],
                hover_bg=t["btn_hover"],
                fg=t["btn_fg"],
                border_color=t["border_subtle"],
                padx=s(10),
                pady=s(4),
                radius=s(8),
            ).pack(side="left")

        # 6. Test Alerts
        test_card = self._make_card(right_col, "Test Alerts", accent_key="fg_secondary")
        test_card.pack(fill="both", expand=True)
        test_row = tk.Frame(test_card.body, bg=t["bg_surface"])
        test_row.pack(fill="x")

        for kind, text, bg_k, fg_k in (
            ("adhan", "Test Adhan", "alert_adhan_bg", "accent_primary"),
            ("iqama", "Test Iqama", "alert_iqama_bg", "accent_warm"),
        ):
            SoftButton(
                test_row,
                text=text,
                command=lambda k=kind: self.on_test(k),
                font=(self._fonts["body"], 8, "bold"),
                outer_bg=t["bg_surface"],
                bg=t[bg_k],
                hover_bg=t["btn_hover"],
                fg=t[fg_k],
                border_color=t["border_subtle"],
                padx=s(10),
                pady=s(5),
                radius=s(8),
            ).pack(side="left", padx=(0, s(8)))

        # Bottom Save / Cancel bar
        bottom = tk.Frame(main, bg=t["bg_main"])
        bottom.pack(fill="x", pady=(s(12), 0))
        SoftButton(
            bottom,
            text="Save & Apply",
            command=self._save,
            font=(self._fonts["body"], 9, "bold"),
            outer_bg=t["bg_main"],
            bg=t["btn_primary_bg"],
            hover_bg=t["btn_primary_hover"],
            fg=t["btn_primary_fg"],
            padx=s(18),
            pady=s(7),
            radius=s(10),
        ).pack(side="right")
        SoftButton(
            bottom,
            text="Cancel",
            command=self.destroy,
            font=(self._fonts["body"], 9),
            outer_bg=t["bg_main"],
            bg=t["btn_bg"],
            hover_bg=t["btn_hover"],
            fg=t["btn_fg"],
            border_color=t["border_subtle"],
            padx=s(14),
            pady=s(7),
            radius=s(10),
        ).pack(side="right", padx=(0, s(10)))

    def _select_theme(self, key: str) -> None:
        self.selected_theme_var.set(key)
        self._refresh_theme_cards()

    def _refresh_theme_cards(self) -> None:
        t = self.theme
        s = self._s
        sel = self.selected_theme_var.get()
        for key, (tile, sw_lbl, name_lbl) in self._theme_cards.items():
            active = key == sel
            fill = t["bg_elevated"] if active else t["bg_main"]
            border = t["border_accent"] if active else t["border_subtle"]
            fg = t["accent_primary"] if active else t["fg_secondary"]
            tile.set_colors(t["bg_surface"], fill, border)
            sw_photo = create_swatch_photo(THEMES[key]["swatch"], dot_size=s(9), bg_hex=fill, ring_hex=t["border_subtle"])
            self._swatch_photos[key] = sw_photo
            sw_lbl.configure(image=sw_photo, bg=fill)
            name_lbl.configure(bg=fill, fg=fg)

    def _select_madhhab(self, val: str) -> None:
        self.madhhab_var.set(val)
        self._refresh_madhhab_pills()

    def _refresh_madhhab_pills(self) -> None:
        t = self.theme
        sel = self.madhhab_var.get()
        for val, (pill, lbl) in self._madhhab_pills.items():
            active = val == sel
            fill = t["bg_elevated"] if active else t["input_bg"]
            border = t["border_accent"] if active else t["input_border"]
            fg = t["accent_primary"] if active else t["fg_secondary"]
            pill.set_colors(t["bg_surface"], fill, border)
            lbl.configure(bg=fill, fg=fg)

    def _lookup_city(self) -> None:
        res = geocode_city(self.city_var.get().strip(), self.country_var.get().strip())
        if res is None:
            messagebox.showwarning("Lookup Failed", "Could not find that city. Check spelling or enter Lat/Lon manually.", parent=self)
            return
        lat, lon, _ = res
        self.lat_var.set(f"{lat:.4f}")
        self.lon_var.set(f"{lon:.4f}")
        self.auto_location_var.set(False)

    def _autodetect(self) -> None:
        res = autodetect_location()
        if res is None:
            messagebox.showwarning("Auto-Detect Failed", "Could not detect location automatically.", parent=self)
            return
        self.city_var.set(str(res["city"]))
        self.country_var.set(str(res["country"]))
        self.lat_var.set(f"{res['lat']:.4f}")
        self.lon_var.set(f"{res['lon']:.4f}")
        self.auto_location_var.set(True)
        rec_method = str(res.get("method") or recommended_method_for_country(str(res.get("country", ""))))
        if rec_method in self._method_keys:
            self.method_combo.current(self._method_keys.index(rec_method))

    def _browse_adhan_file(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title="Select Adhan Audio File",
            filetypes=[("Audio Files", "*.mp3 *.wav *.ogg *.m4a"), ("All Files", "*.*")],
        )
        if path:
            self.custom_adhan_var.set(path)
            self.voice_combo.current(self._voice_keys.index("custom"))

    def _create_desktop_icon(self) -> None:
        ok, msg = create_desktop_shortcut(self.main_script)
        if ok:
            messagebox.showinfo("Desktop Icon Created", msg, parent=self)
        else:
            messagebox.showwarning("Shortcut Failed", msg, parent=self)

    def _save(self) -> None:
        try:
            lat = float(self.lat_var.get())
            lon = float(self.lon_var.get())
            iqama_minutes = {k: max(0, int(v.get())) for k, v in self.iqama_vars.items()}
            adjustments = {k: int(v.get()) for k, v in self.adj_vars.items()}
        except ValueError:
            messagebox.showerror("Invalid Input", "Please enter valid numbers for coordinates, Iqama delays, and offsets.", parent=self)
            return

        new_cfg = dict(self.config_data)
        new_cfg.update(
            {
                "city": self.city_var.get().strip() or "Custom",
                "country": self.country_var.get().strip(),
                "lat": lat,
                "lon": lon,
                "method": self._method_keys[self.method_combo.current()],
                "madhhab": self.madhhab_var.get(),
                "use_aladhan_api": self.use_api_var.get(),
                "iqama_minutes": iqama_minutes,
                "adjustments": adjustments,
                "always_on_top": self.topmost_var.get(),
                "auto_location": self.auto_location_var.get(),
                "theme": self.selected_theme_var.get(),
                "language": self._lang_keys[self.lang_combo.current()],
                "adhan_voice": self._voice_keys[self.voice_combo.current()],
                "adhan_custom_path": self.custom_adhan_var.get().strip(),
            }
        )
        set_windows_startup(self.startup_var.get(), self.main_script)
        self.on_save(new_cfg)
        self.destroy()


class PrayerWidgetApp:
    """Main desktop prayer widget controller and calm Tkinter window."""

    def __init__(
        self,
        config: dict,
        save_config_cb: Callable[[dict], None],
        schedule_mgr: PrayerScheduleManager,
        state_mgr: AlertStateManager,
        main_script: Path,
    ) -> None:
        enable_dpi_awareness()

        self.config = config
        self.save_config_cb = save_config_cb
        self.schedule_mgr = schedule_mgr
        self.state_mgr = state_mgr
        self.main_script = main_script
        self._closing = False

        self._station: BroadcastStation = resolve_station_for_location(
            str(self.config.get("city", "")),
            str(self.config.get("country", "")),
        )
        self.beeper = BeepAlarmController(
            quran_radio_url=self._station.url if self._station.supports_live_adhan else None,
        )
        self._apply_adhan_voice_config()
        self._refresh_daily_content_async()

        init_vol = int(self.config.get("radio_volume", 75))
        init_muted = bool(self.config.get("radio_muted", False))
        self.radio = QuranRadioPlayer(
            stream_url=self._station.url,
            station_name=self._station.name,
            volume=init_vol,
            muted=init_muted,
            on_state_change=self._on_radio_state_callback,
        )
        self.radio_coordinator = RadioAlertCoordinator()

        self._theme_key = str(self.config.get("theme", DEFAULT_THEME))
        if self._theme_key not in THEMES:
            self._theme_key = DEFAULT_THEME
        self._theme = get_theme(self._theme_key)

        self.root = tk.Tk()
        self._scale = max(1.0, float(self.root.winfo_fpixels("1i")) / 96.0)
        self._fonts = resolve_fonts(self.root)

        self.root.title("Mihrab — Prayer Times & Quran Radio")
        self.root.configure(bg=self._theme["bg_main"])
        self.root.resizable(False, False)
        self.root.attributes("-topmost", bool(self.config.get("always_on_top", True)))
        self.root.protocol("WM_DELETE_WINDOW", self._quit)

        self._drag_x = 0
        self._drag_y = 0
        self._popup: Optional[CheckInPopup] = None
        self._settings_dlg: Optional[SettingsDialog] = None
        self._active_alert: Optional[ActiveAlert] = None
        self._current_schedule: Optional[DayPrayerSchedule] = None
        self._tomorrow_schedule: Optional[DayPrayerSchedule] = None
        self._inline_visible = False

        self._header_emblem_photo = None
        self._window_icon_photo = None

        self.row_widgets: Dict[str, dict] = {}
        self._row_dividers: list[tk.Frame] = []

        self._build_ui()
        self._load_today_schedule(boot=True)
        self._apply_window_chrome_and_icons()
        self._position_top_right()
        self._tick()
        if self.config.get("auto_location", True):
            threading.Thread(target=self._refresh_device_location_async, daemon=True).start()

    def _s(self, px: int) -> int:
        return max(1, round(px * self._scale))

    def _apply_window_chrome_and_icons(self) -> None:
        t = self._theme
        self._window_icon_photo = create_mosque_emblem_photo(self._s(24), t["accent_primary"], t["accent_warm"])
        if self._window_icon_photo is not None:
            try:
                self.root.iconphoto(False, self._window_icon_photo)
            except tk.TclError:
                pass
        self._header_emblem_photo = create_mosque_emblem_photo(
            self._s(20), t["accent_primary"], t["accent_warm"], t["bg_main"]
        )
        if self._header_emblem_photo is not None:
            self.emblem_lbl.configure(image=self._header_emblem_photo, bg=t["bg_main"])
        else:
            self.emblem_lbl.configure(text="🕌", fg=t["accent_primary"], bg=t["bg_main"])
        apply_windows_chrome(self.root, t)

    def _bind_drag(self, widget: tk.Misc) -> None:
        widget.bind("<ButtonPress-1>", self._start_drag)
        widget.bind("<B1-Motion>", self._do_drag)
        widget.bind("<ButtonRelease-1>", self._stop_drag)

    def _position_top_right(self) -> None:
        self.root.update_idletasks()
        w = self.root.winfo_reqwidth()
        h = self.root.winfo_reqheight()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = self.config.get("window_x")
        y = self.config.get("window_y")
        if x is None or y is None:
            x = max(16, sw - w - 24)
            y = 28
        x = max(8, min(int(x), max(8, sw - w - 8)))
        y = max(8, min(int(y), max(8, sh - h - 8)))
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _resize_to_fit(self) -> None:
        self.root.update_idletasks()
        w = self.root.winfo_reqwidth()
        h = self.root.winfo_reqheight()
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max(8, min(self.root.winfo_x(), max(8, sw - w - 8)))
        y = max(8, min(self.root.winfo_y(), max(8, sh - h - 8)))
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _start_drag(self, event: tk.Event) -> None:
        self._drag_x = event.x
        self._drag_y = event.y

    def _do_drag(self, event: tk.Event) -> None:
        x = self.root.winfo_x() + (event.x - self._drag_x)
        y = self.root.winfo_y() + (event.y - self._drag_y)
        self.root.geometry(f"+{x}+{y}")
        self.config["window_x"] = x
        self.config["window_y"] = y

    def _stop_drag(self, _event: tk.Event) -> None:
        self.save_config_cb(self.config)

    def _build_ui(self) -> None:
        t = self._theme
        s = self._s
        f_disp = self._fonts["display"]
        f_body = self._fonts["body"]

        self.outer = tk.Frame(self.root, bg=t["bg_main"], padx=s(20), pady=s(16))
        self.outer.pack(fill="both", expand=True)

        # 1. Quiet Editorial Top Bar (draggable): مِحراب / Mihrab  |  EN / العربية  |  Theme  |  Settings
        self.header_frame = tk.Frame(self.outer, bg=t["bg_main"], cursor=DRAG_CURSOR)
        self.header_frame.pack(fill="x")
        self._bind_drag(self.header_frame)

        title_group = tk.Frame(self.header_frame, bg=t["bg_main"], cursor=DRAG_CURSOR)
        title_group.pack(side="left")
        self._bind_drag(title_group)

        self.emblem_lbl = tk.Label(title_group, bg=t["bg_main"], bd=0, cursor=DRAG_CURSOR)
        self.emblem_lbl.pack(side="left", padx=(0, s(6)))
        self._bind_drag(self.emblem_lbl)

        self.subtitle_ar_lbl = tk.Label(
            title_group,
            text="مِحراب",
            font=(f_disp, 13, "bold"),
            fg=t["fg_primary"],
            bg=t["bg_main"],
            cursor=DRAG_CURSOR,
        )
        self.subtitle_ar_lbl.pack(side="left")
        self._bind_drag(self.subtitle_ar_lbl)

        self.title_lbl = tk.Label(
            title_group,
            text=" / Mihrab",
            font=(f_disp, 13),
            fg=t["fg_secondary"],
            bg=t["bg_main"],
            cursor=DRAG_CURSOR,
        )
        self.title_lbl.pack(side="left")
        self._bind_drag(self.title_lbl)

        self.ctrl_frame = tk.Frame(self.header_frame, bg=t["bg_main"])
        self.ctrl_frame.pack(side="right")

        self.lang_btn = SoftButton(
            self.ctrl_frame,
            text="العربية" if str(self.config.get("language", "en")) == "en" else "EN",
            command=self._toggle_language,
            font=(f_body, 8, "bold"),
            outer_bg=t["bg_main"],
            bg=t["btn_bg"],
            hover_bg=t["btn_hover"],
            fg=t["fg_primary"],
            border_color=t["border_subtle"],
            padx=s(10),
            pady=s(4),
            radius=s(8),
        )
        self.lang_btn.pack(side="left", padx=(0, s(6)))

        self.theme_btn = SoftButton(
            self.ctrl_frame,
            text=t["short_label"],
            command=self._cycle_theme,
            font=(f_body, 8, "bold"),
            outer_bg=t["bg_main"],
            bg=t["btn_bg"],
            hover_bg=t["btn_hover"],
            fg=t["fg_secondary"],
            border_color=t["border_subtle"],
            padx=s(10),
            pady=s(4),
            radius=s(8),
        )
        self.theme_btn.pack(side="left", padx=(0, s(6)))

        self.settings_btn = SoftButton(
            self.ctrl_frame,
            text="Settings",
            command=self._open_settings,
            font=(f_body, 8, "bold"),
            outer_bg=t["bg_main"],
            bg=t["btn_bg"],
            hover_bg=t["btn_hover"],
            fg=t["btn_fg"],
            border_color=t["border_subtle"],
            padx=s(10),
            pady=s(4),
            radius=s(8),
        )
        self.settings_btn.pack(side="left")

        # Top hairline divider
        self.top_div = tk.Frame(self.outer, bg=t["border_subtle"], height=1)
        self.top_div.pack(fill="x", pady=(s(10), s(12)))

        # Two-Column Swiss Timetable Grid
        self.columns_frame = tk.Frame(self.outer, bg=t["bg_main"])
        self.columns_frame.pack(fill="both", expand=True)
        self.columns_frame.columnconfigure(0, weight=5, minsize=s(320))
        self.columns_frame.columnconfigure(1, weight=7, minsize=s(390))

        self.left_col = tk.Frame(self.columns_frame, bg=t["bg_main"])
        self.left_col.grid(row=0, column=0, sticky="nsew", padx=(0, s(16)))
        self.right_col = tk.Frame(self.columns_frame, bg=t["bg_main"])
        self.right_col.grid(row=0, column=1, sticky="nsew")

        # 2. Clock & Date Block (Left Column, draggable)
        self.clock_section = tk.Frame(self.left_col, bg=t["bg_main"], cursor=DRAG_CURSOR)
        self.clock_section.pack(fill="x", pady=(0, s(10)))
        self._bind_drag(self.clock_section)

        self.clock_row = tk.Frame(self.clock_section, bg=t["bg_main"], cursor=DRAG_CURSOR)
        self.clock_row.pack(anchor="w")
        self._bind_drag(self.clock_row)

        self.clock_digits_lbl = tk.Label(
            self.clock_row,
            text="--:--:--",
            font=(f_disp, 28),
            fg=t["fg_primary"],
            bg=t["bg_main"],
            cursor=DRAG_CURSOR,
        )
        self.clock_digits_lbl.pack(side="left")
        self._bind_drag(self.clock_digits_lbl)

        self.clock_ampm_lbl = tk.Label(
            self.clock_row,
            text="",
            font=(f_disp, 11),
            fg=t["fg_secondary"],
            bg=t["bg_main"],
            cursor=DRAG_CURSOR,
        )
        self.clock_ampm_lbl.pack(side="left", anchor="s", padx=(s(6), 0), pady=(0, s(5)))
        self._bind_drag(self.clock_ampm_lbl)

        self.date_lbl = tk.Label(
            self.clock_section,
            text="",
            font=(f_body, 9),
            fg=t["fg_secondary"],
            bg=t["bg_main"],
            anchor="w",
            cursor=DRAG_CURSOR,
        )
        self.date_lbl.pack(anchor="w", pady=(s(1), 0))
        self._bind_drag(self.date_lbl)

        self.hijri_lbl = tk.Label(
            self.clock_section,
            text="",
            font=(f_body, 9),
            fg=t["accent_primary"],
            bg=t["bg_main"],
            anchor="w",
            cursor=DRAG_CURSOR,
        )
        self._bind_drag(self.hijri_lbl)

        # 3. Next Prayer Countdown Card (Left Column, flat editorial surface)
        self.hero_card = RoundedFrame(
            self.left_col,
            outer_bg=t["bg_main"],
            fill_bg=t["bg_surface"],
            border_color=t["border_subtle"],
            radius=s(8),
            pad_x=s(16),
            pad_y=s(14),
        )
        self.hero_card.pack(fill="x")

        hero_top = tk.Frame(self.hero_card.body, bg=t["bg_surface"])
        hero_top.pack(fill="x")
        self.hero_top = hero_top

        self.next_badge_lbl = tk.Label(
            hero_top,
            text="Next Prayer",
            font=(f_body, 8, "bold"),
            fg=t["accent_primary"],
            bg=t["bg_surface"],
        )
        self.next_badge_lbl.pack(side="left")

        self.next_time_lbl = tk.Label(
            hero_top,
            text="",
            font=(f_body, 9),
            fg=t["fg_secondary"],
            bg=t["bg_surface"],
        )
        self.next_time_lbl.pack(side="right")

        hero_mid = tk.Frame(self.hero_card.body, bg=t["bg_surface"])
        hero_mid.pack(fill="x", pady=(s(4), s(10)))
        self.hero_mid = hero_mid

        self.next_name_lbl = tk.Label(
            hero_mid,
            text="—",
            font=(f_disp, 15, "bold"),
            fg=t["fg_primary"],
            bg=t["bg_surface"],
        )
        self.next_name_lbl.pack(side="left", anchor="s")

        self.countdown_lbl = tk.Label(
            hero_mid,
            text="--:--:--",
            font=(f_disp, 18, "bold"),
            fg=t["accent_primary"],
            bg=t["bg_surface"],
        )
        self.countdown_lbl.pack(side="right", anchor="s")

        self.progress_bar = CalmProgressBar(
            self.hero_card.body,
            height=s(5),
            outer_bg=t["bg_surface"],
            track_bg=t["track_bg"],
            fill_color=t["accent_primary"],
        )
        self.progress_bar.pack(fill="x")

        # 4. Inline Alert Strip (packed dynamically in Left Column when active)
        self.inline_alert_card = RoundedFrame(
            self.left_col,
            outer_bg=t["bg_main"],
            fill_bg=t["alert_adhan_bg"],
            border_color=t["alert_adhan_accent"],
            radius=s(8),
            pad_x=s(12),
            pad_y=s(9),
        )
        self.inline_alert_lbl = tk.Label(
            self.inline_alert_card.body,
            text="",
            font=(f_body, 9, "bold"),
            fg=t["fg_primary"],
            bg=t["alert_adhan_bg"],
            anchor="w",
        )
        self.inline_alert_lbl.pack(side="left", fill="x", expand=True, padx=(0, s(8)))

        self.inline_ack_btn = SoftButton(
            self.inline_alert_card.body,
            text="Open Popup",
            command=self._open_active_popup,
            font=(f_body, 8, "bold"),
            outer_bg=t["alert_adhan_bg"],
            bg=t["btn_primary_bg"],
            hover_bg=t["btn_primary_hover"],
            fg=t["btn_primary_fg"],
            padx=s(11),
            pady=s(4),
            radius=s(8),
        )
        self.inline_ack_btn.pack(side="right")

        # 5. Prayer Schedule Card (Right Column)
        self.schedule_card = RoundedFrame(
            self.right_col,
            outer_bg=t["bg_main"],
            fill_bg=t["bg_surface"],
            border_color=t["border_subtle"],
            radius=s(8),
            pad_x=s(12),
            pad_y=s(10),
        )
        self.schedule_card.pack(fill="x", pady=(0, s(10)))

        table = self.schedule_card.body
        col_specs = [
            (0, s(8)),   # left accent strip
            (1, s(92)),  # prayer name
            (2, s(82)),  # adhan
            (3, s(82)),  # iqama
            (4, s(96)),  # status pill
        ]

        self.table_header = tk.Frame(table, bg=t["bg_surface"], padx=s(4), pady=s(2))
        self.table_header.pack(fill="x")
        for col, min_w in col_specs:
            self.table_header.columnconfigure(col, minsize=min_w)

        self._header_labels: list[tk.Label] = []
        hdr_defs = [
            ("Prayer", 1, "w"),
            ("Adhan", 2, ""),
            ("Iqama", 3, ""),
            ("Status", 4, ""),
        ]
        for h_text, col, anchor in hdr_defs:
            lbl = tk.Label(
                self.table_header,
                text=h_text,
                font=(f_body, 8, "bold"),
                fg=t["fg_muted"],
                bg=t["bg_surface"],
            )
            lbl.grid(row=0, column=col, sticky=anchor)
            self._header_labels.append(lbl)

        self.table_header_div = tk.Frame(table, bg=t["border_subtle"], height=1)
        self.table_header_div.pack(fill="x", pady=(s(5), s(3)))

        for idx, name in enumerate(DISPLAY_NAMES):
            row_frame = tk.Frame(table, bg=t["bg_surface"], padx=s(4), pady=s(5))
            row_frame.pack(fill="x")
            for col, min_w in col_specs:
                row_frame.columnconfigure(col, minsize=min_w)

            bar = tk.Frame(row_frame, bg=t["bg_surface"], width=s(3), height=s(19))
            bar.grid(row=0, column=0, sticky="w")
            bar.grid_propagate(False)

            is_prayer = name in PRAYER_NAMES
            lbl_name = tk.Label(
                row_frame,
                text=name,
                font=(f_body, 10, "bold") if is_prayer else (f_body, 9),
                fg=t["fg_primary"] if is_prayer else t["fg_muted"],
                bg=t["bg_surface"],
                anchor="w",
            )
            lbl_name.grid(row=0, column=1, sticky="w")

            lbl_adhan = tk.Label(
                row_frame,
                text="--:--",
                font=(f_body, 9),
                fg=t["fg_primary"] if is_prayer else t["fg_muted"],
                bg=t["bg_surface"],
            )
            lbl_adhan.grid(row=0, column=2)

            lbl_iqama = tk.Label(
                row_frame,
                text="--:--" if is_prayer else "—",
                font=(f_body, 9),
                fg=t["accent_warm"] if is_prayer else t["fg_muted"],
                bg=t["bg_surface"],
            )
            lbl_iqama.grid(row=0, column=3)

            if is_prayer:
                pill_widget = StatusPill(
                    row_frame,
                    font=(f_body, 8, "bold"),
                    outer_bg=t["bg_surface"],
                    pill_bg=t["pill_muted_bg"],
                    fg=t["fg_secondary"],
                    min_width=s(84),
                    height=s(22),
                    radius=s(11),
                    padx=s(10),
                )
            else:
                pill_widget = StatusPill(
                    row_frame,
                    font=(f_body, 8),
                    outer_bg=t["bg_surface"],
                    pill_bg=t["pill_muted_bg"],
                    fg=t["fg_muted"],
                    min_width=s(84),
                    height=s(22),
                    radius=s(11),
                    padx=s(10),
                )
                pill_widget.set_state("Sunrise", t["bg_surface"], t["pill_muted_bg"], t["fg_muted"])
            pill_widget.grid(row=0, column=4, sticky="e")

            self.row_widgets[name] = {
                "frame": row_frame,
                "bar": bar,
                "name": lbl_name,
                "adhan": lbl_adhan,
                "iqama": lbl_iqama,
                "pill": pill_widget,
                "is_prayer": is_prayer,
            }

            if idx < len(DISPLAY_NAMES) - 1:
                div = tk.Frame(table, bg=t["border_subtle"], height=1)
                div.pack(fill="x", pady=s(1))
                self._row_dividers.append(div)

        # 5.5 Live Quran Radio Card (Left Column)
        self.radio_card = RoundedFrame(
            self.left_col,
            outer_bg=t["bg_main"],
            fill_bg=t["bg_surface"],
            border_color=t["border_subtle"],
            radius=s(8),
            pad_x=s(14),
            pad_y=s(10),
        )
        self.radio_card.pack(fill="x", pady=(s(10), 0))

        rb = self.radio_card.body
        self.radio_top = tk.Frame(rb, bg=t["bg_surface"])
        self.radio_top.pack(fill="x")

        self.radio_info = tk.Frame(self.radio_top, bg=t["bg_surface"])
        self.radio_info.pack(side="left", fill="x", expand=True)

        self.radio_title_row = tk.Frame(self.radio_info, bg=t["bg_surface"])
        self.radio_title_row.pack(anchor="w")

        self.radio_title_lbl = tk.Label(
            self.radio_title_row,
            text="Quran Radio",
            font=(f_body, 10, "bold"),
            fg=t["fg_primary"],
            bg=t["bg_surface"],
        )
        self.radio_title_lbl.pack(side="left")

        self.radio_status_pill = StatusPill(
            self.radio_title_row,
            font=(f_body, 8, "bold"),
            outer_bg=t["bg_surface"],
            pill_bg=t["pill_muted_bg"],
            fg=t["fg_muted"],
            min_width=s(64),
            height=s(20),
            radius=s(10),
            padx=s(8),
        )
        self.radio_status_pill.pack(side="left", padx=(s(8), 0))

        self.radio_sub_lbl = tk.Label(
            self.radio_info,
            text=RADIO_STATION_NAME,
            font=(f_body, 8),
            fg=t["fg_secondary"],
            bg=t["bg_surface"],
            anchor="w",
        )
        self.radio_sub_lbl.pack(anchor="w", pady=(s(2), 0))

        self.radio_play_btn = SoftButton(
            self.radio_top,
            text="▶ Play",
            command=self._toggle_quran_radio,
            font=(f_body, 9, "bold"),
            outer_bg=t["bg_surface"],
            bg=t["btn_primary_bg"],
            hover_bg=t["btn_primary_hover"],
            fg=t["btn_primary_fg"],
            padx=s(12),
            pady=s(6),
            radius=s(9),
            min_width=s(86),
        )
        self.radio_play_btn.pack(side="right", padx=(s(10), 0))

        self.radio_vol_row = tk.Frame(rb, bg=t["bg_surface"])
        self.radio_vol_row.pack(fill="x", pady=(s(8), 0))

        self.radio_mute_lbl = tk.Label(
            self.radio_vol_row,
            text="Vol",
            width=5,
            anchor="w",
            font=(f_body, 8, "bold"),
            fg=t["fg_secondary"],
            bg=t["bg_surface"],
            cursor="hand2",
        )
        self.radio_mute_lbl.pack(side="left")
        self.radio_mute_lbl.bind("<ButtonRelease-1>", lambda _e: self._toggle_radio_mute())

        self.radio_vol_slider = CalmSlider(
            self.radio_vol_row,
            value=self.radio.volume,
            on_change=self._on_radio_volume_change,
            on_release=self._on_radio_volume_commit,
            height=s(16),
            track_height=s(5),
            thumb_radius=s(6),
            outer_bg=t["bg_surface"],
            track_bg=t["track_bg"],
            fill_color=t["accent_primary"],
            thumb_color=t["fg_primary"],
        )
        self.radio_vol_slider.pack(side="left", fill="x", expand=True, padx=(s(6), s(8)))

        self.radio_vol_lbl = tk.Label(
            self.radio_vol_row,
            text=f"{self.radio.effective_volume}%",
            width=4,
            anchor="e",
            font=(f_body, 8),
            fg=t["fg_muted"],
            bg=t["bg_surface"],
        )
        self.radio_vol_lbl.pack(side="right")

        self._refresh_radio_ui()

        # 5.7 Daily Verse & Hadith Card (QuranEnc & HadeethEnc)
        self._daily_verse: Optional[DailyVerse] = None
        self._daily_hadith: Optional[DailyHadith] = None
        self._hadith_expanded = False

        self.daily_card = RoundedFrame(
            self.right_col,
            outer_bg=t["bg_main"],
            fill_bg=t["bg_surface"],
            border_color=t["border_subtle"],
            radius=s(8),
            pad_x=s(14),
            pad_y=s(10),
        )
        self.daily_card.pack(fill="x")
        db = self.daily_card.body

        self.verse_hdr_lbl = tk.Label(
            db,
            text="Verse of the Day",
            font=(f_body, 9, "bold"),
            fg=t["accent_primary"],
            bg=t["bg_surface"],
            anchor="w",
        )
        self.verse_hdr_lbl.pack(fill="x")

        self.verse_ar_lbl = tk.Label(
            db,
            text="",
            font=(f_disp, 11),
            fg=t["fg_primary"],
            bg=t["bg_surface"],
            wraplength=s(360),
            justify="right",
            anchor="e",
        )
        self.verse_ar_lbl.pack(fill="x", pady=(s(4), s(2)))

        self.verse_tr_lbl = tk.Label(
            db,
            text="Loading…",
            font=(f_body, 9),
            fg=t["fg_secondary"],
            bg=t["bg_surface"],
            wraplength=s(360),
            justify="left",
            anchor="w",
        )
        self.verse_tr_lbl.pack(fill="x")

        self.verse_src_lbl = tk.Label(
            db,
            text="",
            font=(f_body, 7),
            fg=t["fg_muted"],
            bg=t["bg_surface"],
            anchor="w",
        )
        self.verse_src_lbl.pack(fill="x", pady=(s(2), s(6)))

        self.daily_div = tk.Frame(db, bg=t["border_subtle"], height=1)
        self.daily_div.pack(fill="x", pady=(0, s(6)))

        hadith_hdr_row = tk.Frame(db, bg=t["bg_surface"])
        hadith_hdr_row.pack(fill="x")
        self.hadith_hdr_row = hadith_hdr_row

        self.hadith_hdr_lbl = tk.Label(
            hadith_hdr_row,
            text="Hadith of the Day",
            font=(f_body, 9, "bold"),
            fg=t["accent_warm"],
            bg=t["bg_surface"],
            anchor="w",
        )
        self.hadith_hdr_lbl.pack(side="left")

        self.hadith_more_btn = SoftButton(
            hadith_hdr_row,
            text="More",
            command=self._toggle_hadith_explanation,
            font=(f_body, 7, "bold"),
            outer_bg=t["bg_surface"],
            bg=t["btn_bg"],
            hover_bg=t["btn_hover"],
            fg=t["btn_fg"],
            border_color=t["border_subtle"],
            padx=s(8),
            pady=s(2),
            radius=s(7),
        )
        self.hadith_more_btn.pack(side="right")

        self.hadith_txt_lbl = tk.Label(
            db,
            text="Loading…",
            font=(f_body, 9),
            fg=t["fg_primary"],
            bg=t["bg_surface"],
            wraplength=s(360),
            justify="left",
            anchor="w",
        )
        self.hadith_txt_lbl.pack(fill="x", pady=(s(3), s(2)))

        self.hadith_meta_lbl = tk.Label(
            db,
            text="",
            font=(f_body, 7),
            fg=t["fg_muted"],
            bg=t["bg_surface"],
            wraplength=s(360),
            justify="left",
            anchor="w",
        )
        self.hadith_meta_lbl.pack(fill="x")

        self.hadith_exp_lbl = tk.Label(
            db,
            text="",
            font=(f_body, 8),
            fg=t["fg_secondary"],
            bg=t["bg_surface"],
            wraplength=s(360),
            justify="left",
            anchor="w",
        )

        self.hadith_src_lbl = tk.Label(
            db,
            text="",
            font=(f_body, 7),
            fg=t["fg_muted"],
            bg=t["bg_surface"],
            anchor="w",
        )
        self.hadith_src_lbl.pack(fill="x", pady=(s(2), 0))

        self._refresh_daily_content_async()

        # 6. Quiet Footer
        self.footer_frame = tk.Frame(self.outer, bg=t["bg_main"])
        self.footer_frame.pack(fill="x", pady=(0, s(2)))

        self.loc_lbl = tk.Label(
            self.footer_frame,
            text="",
            font=(f_body, 8),
            fg=t["fg_muted"],
            bg=t["bg_main"],
            anchor="w",
        )
        self.loc_lbl.pack(side="left")

        self.pin_lbl = tk.Label(
            self.footer_frame,
            text=self._pin_text(),
            font=(f_body, 8),
            fg=t["fg_muted"],
            bg=t["bg_main"],
            cursor="hand2",
        )
        self.pin_lbl.pack(side="right")
        self.pin_lbl.bind("<ButtonRelease-1>", lambda _e: self._toggle_pin())

    def _pin_text(self) -> str:
        return "Pinned" if self.config.get("always_on_top", True) else "Floating"

    def _toggle_pin(self) -> None:
        new_val = not bool(self.config.get("always_on_top", True))
        self.config["always_on_top"] = new_val
        self.root.attributes("-topmost", new_val)
        self.pin_lbl.config(text=self._pin_text())
        self.save_config_cb(self.config)

    def _toggle_language(self) -> None:
        cur = str(self.config.get("language", "en"))
        nxt = "ar" if cur == "en" else "en"
        self.config["language"] = nxt
        self.save_config_cb(self.config)
        self.lang_btn.set_text("EN" if nxt == "ar" else "العربية")
        self._refresh_daily_content_async()

    def _cycle_theme(self) -> None:
        new_key = next_theme_key(self._theme_key)
        self._apply_theme(new_key, persist=True)

    def _apply_theme(self, theme_key: str, persist: bool = False) -> None:
        if theme_key not in THEMES:
            theme_key = DEFAULT_THEME
        self._theme_key = theme_key
        self._theme = get_theme(theme_key)
        t = self._theme

        if persist:
            self.config["theme"] = theme_key
            self.save_config_cb(self.config)

        self.root.configure(bg=t["bg_main"])
        self.outer.configure(bg=t["bg_main"])
        self.header_frame.configure(bg=t["bg_main"])
        self.ctrl_frame.configure(bg=t["bg_main"])
        self.top_div.configure(bg=t["border_subtle"])
        self.columns_frame.configure(bg=t["bg_main"])
        self.left_col.configure(bg=t["bg_main"])
        self.right_col.configure(bg=t["bg_main"])
        self.title_lbl.configure(fg=t["fg_secondary"], bg=t["bg_main"])
        self.subtitle_ar_lbl.configure(fg=t["fg_primary"], bg=t["bg_main"])
        self.emblem_lbl.master.configure(bg=t["bg_main"])

        self.lang_btn.set_colors(t["bg_main"], t["btn_bg"], t["btn_hover"], t["fg_primary"], t["border_subtle"])
        self.theme_btn.set_text(t["short_label"])
        self.theme_btn.set_colors(t["bg_main"], t["btn_bg"], t["btn_hover"], t["fg_secondary"], t["border_subtle"])
        self.settings_btn.set_colors(t["bg_main"], t["btn_bg"], t["btn_hover"], t["btn_fg"], t["border_subtle"])

        for w in (self.clock_section, self.clock_row):
            w.configure(bg=t["bg_main"])
        self.clock_digits_lbl.configure(fg=t["fg_primary"], bg=t["bg_main"])
        self.clock_ampm_lbl.configure(fg=t["fg_secondary"], bg=t["bg_main"])
        self.date_lbl.configure(fg=t["fg_secondary"], bg=t["bg_main"])
        self.hijri_lbl.configure(fg=t["accent_primary"], bg=t["bg_main"])

        self.hero_card.set_colors(t["bg_main"], t["bg_surface"], t["border_subtle"])
        self.hero_top.configure(bg=t["bg_surface"])
        self.hero_mid.configure(bg=t["bg_surface"])
        self.next_badge_lbl.configure(bg=t["bg_surface"])
        self.next_time_lbl.configure(fg=t["fg_secondary"], bg=t["bg_surface"])
        self.next_name_lbl.configure(fg=t["fg_primary"], bg=t["bg_surface"])
        self.countdown_lbl.configure(bg=t["bg_surface"])

        self.schedule_card.set_colors(t["bg_main"], t["bg_surface"], t["border_subtle"])
        self.table_header.configure(bg=t["bg_surface"])
        for lbl in self._header_labels:
            lbl.configure(fg=t["fg_muted"], bg=t["bg_surface"])
        self.table_header_div.configure(bg=t["border_subtle"])
        for div in self._row_dividers:
            div.configure(bg=t["border_subtle"])

        self.footer_frame.configure(bg=t["bg_main"])
        self.loc_lbl.configure(fg=t["fg_muted"], bg=t["bg_main"])
        self.pin_lbl.configure(fg=t["fg_muted"], bg=t["bg_main"])

        self.daily_card.set_colors(t["bg_main"], t["bg_surface"], t["border_subtle"])
        self.hadith_hdr_row.configure(bg=t["bg_surface"])
        self.daily_div.configure(bg=t["border_subtle"])
        self.verse_hdr_lbl.configure(fg=t["accent_primary"], bg=t["bg_surface"])
        self.verse_ar_lbl.configure(fg=t["fg_primary"], bg=t["bg_surface"])
        self.verse_tr_lbl.configure(fg=t["fg_secondary"], bg=t["bg_surface"])
        self.verse_src_lbl.configure(fg=t["fg_muted"], bg=t["bg_surface"])
        self.hadith_hdr_lbl.configure(fg=t["accent_warm"], bg=t["bg_surface"])
        self.hadith_more_btn.set_colors(t["bg_surface"], t["btn_bg"], t["btn_hover"], t["btn_fg"], t["border_subtle"])
        self.hadith_txt_lbl.configure(fg=t["fg_primary"], bg=t["bg_surface"])
        self.hadith_meta_lbl.configure(fg=t["fg_muted"], bg=t["bg_surface"])
        self.hadith_exp_lbl.configure(fg=t["fg_secondary"], bg=t["bg_surface"])
        self.hadith_src_lbl.configure(fg=t["fg_muted"], bg=t["bg_surface"])

        if self._active_alert is not None:
            self._style_inline_alert(self._active_alert)
        else:
            self.inline_alert_card.set_colors(t["bg_main"], t["alert_adhan_bg"], t["alert_adhan_accent"])

        if self._popup is not None and self._popup.winfo_exists():
            self._popup.apply_theme(t)

        self._apply_window_chrome_and_icons()
        now = dt.datetime.now().astimezone()
        self._update_countdown_banner(now)
        self._refresh_row_statuses(now)
        self._refresh_radio_ui()

    def _toggle_quran_radio(self) -> None:
        if self.radio.is_active:
            self.radio_coordinator.on_manual_radio_stop()
            self.radio.stop(wait=False)
        else:
            active_kind = self._active_alert.kind if self._active_alert is not None else None
            self.radio_coordinator.on_manual_radio_play(active_kind, self.beeper.stop)
            self.radio.start()
        self._refresh_radio_ui()

    def _on_radio_state_callback(self, _state: str, _detail: str) -> None:
        if self._closing:
            return
        try:
            self.root.after(0, self._refresh_radio_ui)
        except tk.TclError:
            pass

    def _on_radio_volume_change(self, val: int) -> None:
        clamped = self.radio.set_volume(val, unmute_if_positive=True)
        self.config["radio_volume"] = clamped
        self.config["radio_muted"] = self.radio.muted
        self._refresh_radio_ui()

    def _on_radio_volume_commit(self, val: int) -> None:
        clamped = max(0, min(100, int(val)))
        self.config["radio_volume"] = clamped
        self.config["radio_muted"] = self.radio.muted
        self.save_config_cb(self.config)

    def _toggle_radio_mute(self) -> None:
        muted = self.radio.toggle_mute()
        self.config["radio_muted"] = muted
        self.save_config_cb(self.config)
        self._refresh_radio_ui()

    def _refresh_radio_ui(self) -> None:
        if self._closing:
            return
        t = self._theme
        state = self.radio.state
        detail = self.radio.detail
        is_active = self.radio.is_active

        card_bg = t["bg_elevated"] if is_active else t["bg_surface"]
        card_border = t["border_accent"] if is_active else t["border_subtle"]
        self.radio_card.set_colors(t["bg_main"], card_bg, card_border)
        for frame in (self.radio_top, self.radio_info, self.radio_title_row, self.radio_vol_row):
            frame.configure(bg=card_bg)
        self.radio_title_lbl.configure(fg=t["fg_primary"], bg=card_bg)

        if state == RADIO_STATE_PLAYING:
            pill_txt, pill_bg, pill_fg = "● Live", t["pill_sage_bg"], t["accent_primary"]
            sub_txt, sub_fg = detail, t["fg_secondary"]
        elif state == RADIO_STATE_CONNECTING:
            pill_txt, pill_bg, pill_fg = "Connecting", t["pill_warm_bg"], t["accent_warm"]
            sub_txt, sub_fg = detail, t["fg_secondary"]
        elif state == RADIO_STATE_RECONNECTING:
            pill_txt, pill_bg, pill_fg = "Reconnecting", t["pill_warm_bg"], t["accent_warm"]
            sub_txt, sub_fg = detail, t["fg_secondary"]
        elif state == RADIO_STATE_ERROR:
            pill_txt, pill_bg, pill_fg = "Offline", t["pill_rose_bg"], t["accent_gentle_rose"]
            sub_txt, sub_fg = detail, t["accent_gentle_rose"]
        elif self.radio_coordinator.paused_for_alert:
            pill_txt, pill_bg, pill_fg = "Paused", t["pill_warm_bg"], t["accent_warm"]
            sub_txt, sub_fg = "Paused during prayer reminder", t["fg_secondary"]
        else:
            pill_txt, pill_bg, pill_fg = "Ready", t["pill_muted_bg"], t["fg_muted"]
            sub_txt, sub_fg = self.radio.station_name, t["fg_secondary"]

        self.radio_status_pill.set_state(pill_txt, card_bg, pill_bg, pill_fg)
        self.radio_sub_lbl.configure(text=sub_txt, fg=sub_fg, bg=card_bg)

        if is_active:
            self.radio_play_btn.set_text("■ Stop")
            self.radio_play_btn.set_colors(
                card_bg,
                t["btn_bg"],
                t["btn_hover"],
                t["fg_primary"],
                t["border_accent"],
            )
        else:
            self.radio_play_btn.set_text("▶ Play")
            self.radio_play_btn.set_colors(
                card_bg,
                t["btn_primary_bg"],
                t["btn_primary_hover"],
                t["btn_primary_fg"],
                None,
            )

        is_dim = self.radio.muted or self.radio.volume == 0
        self.radio_mute_lbl.configure(
            text="Muted" if is_dim else "Vol",
            fg=t["accent_gentle_rose"] if is_dim else t["fg_secondary"],
            bg=card_bg,
        )
        slider_fill = t["fg_muted"] if is_dim else t["accent_primary"]
        thumb_col = t["fg_muted"] if is_dim else t["fg_primary"]
        self.radio_vol_slider.set_value(0 if self.radio.muted else self.radio.volume)
        self.radio_vol_slider.set_colors(card_bg, t["track_bg"], slider_fill, thumb_col)
        self.radio_vol_lbl.configure(
            text=f"{self.radio.effective_volume}%",
            fg=t["fg_muted"],
            bg=card_bg,
        )

    def _load_today_schedule(self, boot: bool = False) -> None:
        now = dt.datetime.now().astimezone()
        self._current_schedule = self.schedule_mgr.get_schedule(now.date(), self.config)
        self._tomorrow_schedule = self.schedule_mgr.get_schedule(now.date() + dt.timedelta(days=1), self.config)
        self.state_mgr.ensure_date(now.date())
        if boot:
            grace = int(self.config.get("missed_iqama_grace_minutes", 5))
            self.state_mgr.mark_expired_past_prayers_on_boot(self._current_schedule, now, grace)
        self._render_schedule_rows()

    def _render_schedule_rows(self) -> None:
        if self._current_schedule is None:
            return
        sched = self._current_schedule
        for name in DISPLAY_NAMES:
            w = self.row_widgets[name]
            w["adhan"].config(text=sched.adhan[name].strftime("%I:%M %p").lstrip("0"))
            if name in sched.iqama:
                w["iqama"].config(text=sched.iqama[name].strftime("%I:%M %p").lstrip("0"))
            else:
                w["iqama"].config(text="—")

        city = self.config.get("city", "Riyadh")
        country = self.config.get("country", "")
        loc_str = f"{city}, {country}".strip(", ")
        self.loc_lbl.config(text=f"{loc_str}  ·  {sched.source}")

        if sched.hijri_date:
            self.hijri_lbl.config(text=sched.hijri_date)
            if not self.hijri_lbl.winfo_manager():
                self.hijri_lbl.pack(anchor="w", pady=(self._s(2), 0))
        else:
            if self.hijri_lbl.winfo_manager():
                self.hijri_lbl.pack_forget()
        self._resize_to_fit()

    def _open_active_popup(self) -> None:
        if self._active_alert is None:
            return
        if self._popup is not None and self._popup.winfo_exists():
            self._popup.deiconify()
            self._popup.lift()
            self._popup.focus_force()
            return
        self._popup = CheckInPopup(
            self.root,
            self._active_alert,
            self._handle_checkin,
            theme=self._theme,
            scale=self._scale,
            fonts=self._fonts,
        )

    def _handle_checkin(self, alert: ActiveAlert) -> None:
        if not alert.is_test:
            self.state_mgr.check_in(alert.prayer, alert.kind)
        self._clear_active_alert()
        self._refresh_row_statuses(dt.datetime.now().astimezone())

    def _clear_active_alert(self) -> None:
        self.beeper.stop()
        self._active_alert = None
        if self._popup is not None and self._popup.winfo_exists():
            self._popup.destroy()
        self._popup = None
        if self._inline_visible:
            self.inline_alert_card.pack_forget()
            self._inline_visible = False
            self._resize_to_fit()
        self.radio_coordinator.on_alert_cleared(self.radio)
        self._refresh_radio_ui()

    def _style_inline_alert(self, alert: ActiveAlert) -> None:
        t = self._theme
        if alert.kind == "iqama":
            strip_bg = t["alert_iqama_bg"]
            strip_border = t["alert_iqama_accent"]
            strip_txt = f"{alert.prayer} Iqama — Starting now"
        else:
            strip_bg = t["alert_adhan_bg"]
            strip_border = t["alert_adhan_accent"]
            strip_txt = f"{alert.prayer} Adhan — Time to pray"

        self.inline_alert_card.set_colors(t["bg_main"], strip_bg, strip_border)
        self.inline_alert_lbl.config(text=strip_txt, bg=strip_bg, fg=t["fg_primary"])
        self.inline_ack_btn.set_colors(
            strip_bg,
            t["btn_primary_bg"],
            t["btn_primary_hover"],
            t["btn_primary_fg"],
        )

    def _toggle_hadith_explanation(self) -> None:
        self._hadith_expanded = not self._hadith_expanded
        is_ar = str(self.config.get("language", "en")) == "ar"
        if self._hadith_expanded and self._daily_hadith and self._daily_hadith.explanation:
            self.hadith_exp_lbl.configure(text=self._daily_hadith.explanation)
            self.hadith_exp_lbl.pack(fill="x", pady=(self._s(4), self._s(2)), before=self.hadith_src_lbl)
            self.hadith_more_btn.set_text("إخفاء" if is_ar else "Less")
        else:
            self.hadith_exp_lbl.pack_forget()
            self.hadith_more_btn.set_text("المزيد" if is_ar else "More")
        self._resize_to_fit()

    def _refresh_daily_content_async(self) -> None:
        lang = str(self.config.get("language", "en"))

        def _worker() -> None:
            verse = get_daily_verse(lang=lang)
            hadith = get_daily_hadith(lang=lang)
            if self._closing:
                return
            try:
                self.root.after(0, lambda: self._apply_daily_content(lang, verse, hadith))
            except tk.TclError:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def _apply_daily_content(self, lang: str, verse: DailyVerse, hadith: DailyHadith) -> None:
        if self._closing:
            return
        self._daily_verse = verse
        self._daily_hadith = hadith
        is_ar = lang == "ar"
        justify = "right" if is_ar else "left"
        anchor = "e" if is_ar else "w"

        self.verse_hdr_lbl.configure(text="آية اليوم" if is_ar else "Verse of the Day", anchor=anchor)
        self.verse_ar_lbl.configure(text=f"{verse.arabic_text} ({verse.surah}:{verse.ayah})")
        self.verse_tr_lbl.configure(text=verse.translation_text, justify=justify, anchor=anchor)
        self.verse_src_lbl.configure(text=verse.attribution_line, anchor=anchor)

        self.hadith_hdr_lbl.configure(text="حديث اليوم" if is_ar else "Hadith of the Day")
        self.hadith_txt_lbl.configure(text=hadith.text, justify=justify, anchor=anchor)
        self.hadith_meta_lbl.configure(
            text=f"{hadith.grade} · {hadith.takhrij}",
            justify=justify,
            anchor=anchor,
        )
        self.hadith_src_lbl.configure(text=hadith.attribution_line, anchor=anchor)
        self.hadith_more_btn.set_text(("إخفاء" if self._hadith_expanded else "المزيد") if is_ar else ("Less" if self._hadith_expanded else "More"))
        if self._hadith_expanded:
            self.hadith_exp_lbl.configure(text=hadith.explanation, justify=justify, anchor=anchor)
        self._resize_to_fit()

    def _apply_adhan_voice_config(self) -> None:
        voice = str(self.config.get("adhan_voice", "auto"))
        custom_path = str(self.config.get("adhan_custom_path", "")).strip()
        if voice == "custom" and custom_path:
            self.beeper.set_adhan_audio_path(custom_path)
        else:
            self.beeper.set_adhan_audio_path(None)

    def _trigger_alert_ui_and_sound(self, alert: ActiveAlert, send_toast: bool = True) -> None:
        self._active_alert = alert
        live_adhan = False
        self._apply_adhan_voice_config()
        self._refresh_daily_content_async()
        should_play = self.radio_coordinator.on_alert_triggered(
            alert.kind,
            self.radio,
            live_adhan_matches_city=live_adhan,
        )
        if should_play:
            self.beeper.start(
                mode=alert.kind,
                use_live_radio_for_adhan=live_adhan,
            )
        else:
            self.beeper.stop()

        if send_toast:
            time_str = alert.event_time.strftime("%I:%M %p").lstrip("0")
            if alert.kind == "iqama":
                send_windows_toast(
                    f"{alert.prayer} Iqama Time",
                    f"{alert.prayer} Iqama is starting now ({time_str}).",
                )
            else:
                send_windows_toast(
                    f"{alert.prayer} Prayer Time (Adhan)",
                    f"It is time for {alert.prayer} ({time_str}).",
                )

        self._style_inline_alert(alert)
        if not self._inline_visible:
            self.inline_alert_card.pack(fill="x", pady=(self._s(10), 0), before=self.radio_card)
            self._inline_visible = True
            self._resize_to_fit()

        if self._popup is not None and self._popup.winfo_exists():
            self._popup.destroy()
        self._popup = CheckInPopup(
            self.root,
            alert,
            self._handle_checkin,
            theme=self._theme,
            scale=self._scale,
            fonts=self._fonts,
        )
        self._refresh_radio_ui()

    def _refresh_row_statuses(self, now: dt.datetime) -> None:
        if self._current_schedule is None:
            return
        t = self._theme
        sched = self._current_schedule
        next_event = self._find_next_event(sched, now)
        next_prayer = next_event[0] if next_event else None
        next_kind = next_event[1] if next_event else "Adhan"
        next_target_date = next_event[2].date() if next_event else None

        for name in DISPLAY_NAMES:
            w = self.row_widgets[name]
            is_next = (name == next_prayer) and (next_target_date == sched.date)
            row_bg = t["bg_active_row"] if is_next else t["bg_surface"]

            w["frame"].configure(bg=row_bg)
            bar_color = (
                (t["accent_warm"] if next_kind == "Iqama" else t["accent_primary"])
                if is_next
                else row_bg
            )
            w["bar"].configure(bg=bar_color)
            w["name"].configure(bg=row_bg)
            w["adhan"].configure(bg=row_bg)
            w["iqama"].configure(bg=row_bg)

            if w["is_prayer"]:
                status_text = self.state_mgr.get_prayer_status_label(name)
                is_passed = status_text in ("Passed", "Done", "Checked")
                w["name"].configure(fg=t["fg_secondary"] if is_passed and not is_next else t["fg_primary"])
                w["adhan"].configure(fg=t["fg_muted"] if is_passed and not is_next else t["fg_primary"])
                w["iqama"].configure(fg=t["fg_muted"] if is_passed and not is_next else t["accent_warm"])

                pill_label, bg_key, fg_key = STATUS_PILL_MAP.get(
                    status_text, (status_text, "pill_muted_bg", "fg_secondary")
                )
                if w["pill"] is not None:
                    w["pill"].set_state(pill_label, row_bg, t[bg_key], t[fg_key])
            else:
                # Sunrise row
                sunrise_passed = now > sched.adhan.get("Sunrise", now)
                w["name"].configure(fg=t["fg_muted"])
                w["adhan"].configure(fg=t["fg_muted"])
                w["iqama"].configure(fg=t["fg_muted"])
                if w["pill"] is not None:
                    w["pill"].set_state(
                        "Passed" if sunrise_passed else "Dawn",
                        row_bg,
                        t["pill_muted_bg"],
                        t["fg_muted"] if sunrise_passed else t["accent_dawn"],
                    )

    def _find_next_event(self, sched: DayPrayerSchedule, now: dt.datetime) -> Optional[tuple[str, str, dt.datetime]]:
        events: list[tuple[dt.datetime, str, str]] = []
        for name in PRAYER_NAMES:
            if sched.adhan[name] > now:
                events.append((sched.adhan[name], name, "Adhan"))
            if sched.iqama[name] > now:
                events.append((sched.iqama[name], name, "Iqama"))
        if not events:
            if self._tomorrow_schedule is not None:
                tom_fajr = self._tomorrow_schedule.adhan.get("Fajr")
                if tom_fajr is not None and tom_fajr > now:
                    return "Fajr", "Adhan", tom_fajr
            return None
        events.sort(key=lambda item: item[0])
        target_dt, prayer, kind = events[0]
        return prayer, kind, target_dt

    def _update_countdown_banner(self, now: dt.datetime) -> None:
        if self._current_schedule is None:
            return
        t = self._theme
        sched = self._current_schedule
        nxt = self._find_next_event(sched, now)
        fraction = compute_interval_progress(sched, now, nxt)

        if nxt is not None:
            p_name, kind, target_dt = nxt
            diff = max(0, int((target_dt - now).total_seconds()))
            hrs, rem = divmod(diff, 3600)
            mins, secs = divmod(rem, 60)
            is_tomorrow = target_dt.date() > now.date()
            accent = t["accent_warm"] if kind == "Iqama" else t["accent_primary"]
            badge_text = "Iqama Upcoming" if kind == "Iqama" else ("Fajr Tomorrow" if is_tomorrow else "Next Prayer")
            time_str = target_dt.strftime("%I:%M %p").lstrip("0")
            if is_tomorrow:
                time_str = f"Tomorrow · {time_str}"
            self.next_badge_lbl.config(text=badge_text, fg=accent)
            self.next_time_lbl.config(text=time_str)
            self.next_name_lbl.config(text=f"{p_name} {kind}")
            self.countdown_lbl.config(text=f"{hrs:02d}:{mins:02d}:{secs:02d}", fg=accent)
            self.progress_bar.set_progress(fraction, t["bg_elevated"], t["track_bg"], accent)
        else:
            self.next_badge_lbl.config(text="Restful Evening", fg=t["accent_primary"])
            self.next_time_lbl.config(text="")
            self.next_name_lbl.config(text="All prayers completed")
            self.countdown_lbl.config(text="Fajr Tomorrow", fg=t["accent_primary"])
            self.progress_bar.set_progress(1.0, t["bg_elevated"], t["track_bg"], t["accent_primary"])

    def _tick(self) -> None:
        now = dt.datetime.now().astimezone()

        if self._current_schedule is None or self._current_schedule.date != now.date():
            self._load_today_schedule(boot=False)

        sched = self._current_schedule
        assert sched is not None

        # Update clock and Gregorian date
        self.clock_digits_lbl.config(text=now.strftime("%I:%M:%S").lstrip("0"))
        self.clock_ampm_lbl.config(text=now.strftime("%p"))
        self.date_lbl.config(text=now.strftime("%A, %d %b %Y"))

        self._update_countdown_banner(now)

        # Evaluate alerts
        grace = int(self.config.get("missed_iqama_grace_minutes", 5))
        active, newly_triggered = self.state_mgr.evaluate(sched, now, grace_minutes=grace)

        if newly_triggered:
            self._trigger_alert_ui_and_sound(newly_triggered[-1], send_toast=True)
        elif active is not None and (
            self._active_alert is None
            or (
                not self._active_alert.is_test
                and (self._active_alert.prayer != active.prayer or self._active_alert.kind != active.kind)
            )
        ):
            self._trigger_alert_ui_and_sound(active, send_toast=False)

        self._refresh_row_statuses(now)
        self.root.after(1000, self._tick)

    def _open_settings(self) -> None:
        if self._settings_dlg is not None and self._settings_dlg.winfo_exists():
            self._settings_dlg.lift()
            self._settings_dlg.focus_force()
            return
        self._settings_dlg = SettingsDialog(
            self,
            self.config,
            self.main_script,
            on_save=self._apply_new_config,
            on_test=self._trigger_test_alert,
        )

    def _sync_location_broadcast(self) -> None:
        self._station = resolve_station_for_location(
            str(self.config.get("city", "")),
            str(self.config.get("country", "")),
        )
        self.radio.set_station(self._station.url, self._station.name)
        self.beeper.set_quran_radio_url(
            self._station.url if self._station.supports_live_adhan else None
        )
        self._refresh_radio_ui()

    def _refresh_device_location_async(self) -> None:
        detected = autodetect_location(timeout=4.5)
        if detected is None or self._closing:
            return
        try:
            self.root.after(0, lambda d=detected: self._apply_detected_location(d))
        except tk.TclError:
            pass

    def _apply_detected_location(self, detected: dict) -> None:
        if self._closing or not self.config.get("auto_location", True):
            return
        new_city = str(detected.get("city") or self.config.get("city", "Riyadh"))
        new_country = str(detected.get("country") or self.config.get("country", ""))
        new_lat = float(detected.get("lat", self.config.get("lat", 24.7136)))
        new_lon = float(detected.get("lon", self.config.get("lon", 46.6753)))
        old_lat = float(self.config.get("lat", 0.0))
        old_lon = float(self.config.get("lon", 0.0))

        moved = abs(new_lat - old_lat) > 0.1 or abs(new_lon - old_lon) > 0.1
        city_changed = (
            new_city.strip().lower() != str(self.config.get("city", "")).strip().lower()
            or new_country.strip().lower() != str(self.config.get("country", "")).strip().lower()
        )
        if not moved and not city_changed:
            return

        new_method = str(
            detected.get("method") or recommended_method_for_country(new_country)
        )
        self.config.update(
            {
                "city": new_city,
                "country": new_country,
                "lat": new_lat,
                "lon": new_lon,
                "method": new_method,
            }
        )
        self.save_config_cb(self.config)
        self.schedule_mgr.clear_cache()
        self._load_today_schedule(boot=False)
        self._sync_location_broadcast()
        self._apply_adhan_voice_config()
        self._refresh_daily_content_async()
        now = dt.datetime.now().astimezone()
        self._update_countdown_banner(now)
        self._refresh_row_statuses(now)

    def _apply_new_config(self, new_cfg: dict) -> None:
        self.config = new_cfg
        self.save_config_cb(new_cfg)
        self.root.attributes("-topmost", bool(new_cfg.get("always_on_top", True)))
        self.pin_lbl.config(text=self._pin_text())
        self.schedule_mgr.clear_cache()
        self._load_today_schedule(boot=False)
        self._sync_location_broadcast()
        self._apply_adhan_voice_config()
        self._refresh_daily_content_async()
        new_theme = str(new_cfg.get("theme", self._theme_key))
        if new_theme != self._theme_key:
            self._apply_theme(new_theme, persist=False)
        else:
            now = dt.datetime.now().astimezone()
            self._update_countdown_banner(now)
            self._refresh_row_statuses(now)

    def _trigger_test_alert(self, kind: str) -> None:
        now = dt.datetime.now().astimezone()
        test_alert = ActiveAlert(prayer="Dhuhr", kind=kind, event_time=now, is_test=True)
        self._trigger_alert_ui_and_sound(test_alert, send_toast=True)

    def _quit(self) -> None:
        self._closing = True
        self.beeper.stop()
        self.radio.stop(wait=True)
        self.save_config_cb(self.config)
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()
