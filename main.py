"""Entry point for the Windows Prayer Times & Iqama Widget."""

from __future__ import annotations

import ctypes
import json
from pathlib import Path

from alert_state import AlertStateManager
from prayer_times import PrayerScheduleManager, autodetect_location
from ui_widget import PrayerWidgetApp

APP_DIR = Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / "config.json"
CACHE_PATH = APP_DIR / "cache.json"
STATE_PATH = APP_DIR / "state.json"

DEFAULT_CONFIG = {
    "city": "Riyadh",
    "country": "Saudi Arabia",
    "lat": 24.7136,
    "lon": 46.6753,
    "method": "umm_al_qura",
    "madhhab": "standard",
    "use_aladhan_api": True,
    "iqama_minutes": {
        "Fajr": 20,
        "Dhuhr": 15,
        "Asr": 15,
        "Maghrib": 5,
        "Isha": 15,
    },
    "adjustments": {
        "Fajr": 0,
        "Sunrise": 0,
        "Dhuhr": 0,
        "Asr": 0,
        "Maghrib": 0,
        "Isha": 0,
    },
    "beep_interval_sec": 3.0,
    "missed_iqama_grace_minutes": 5,
    "always_on_top": True,
    "theme": "misty_sage",
    "radio_volume": 75,
    "radio_muted": False,
    "window_x": None,
    "window_y": None,
}


def load_or_create_config() -> dict:
    if CONFIG_PATH.exists():
        try:
            loaded = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            merged = dict(DEFAULT_CONFIG)
            merged.update(loaded)
            return merged
        except (json.JSONDecodeError, OSError):
            pass

    cfg = dict(DEFAULT_CONFIG)
    detected = autodetect_location()
    if detected is not None:
        cfg["city"] = detected["city"] or cfg["city"]
        cfg["country"] = detected["country"] or cfg["country"]
        cfg["lat"] = detected["lat"]
        cfg["lon"] = detected["lon"]
    save_config(cfg)
    return cfg


def save_config(cfg: dict) -> None:
    try:
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    except OSError:
        pass


def acquire_single_instance_mutex() -> object | None:
    """Prevent multiple simultaneous instances of the widget on Windows."""
    kernel32 = ctypes.windll.kernel32
    mutex = kernel32.CreateMutexW(None, False, "Global\\WindowsPrayerWidgetMutex_v1")
    last_err = kernel32.GetLastError()
    if last_err == 183:  # ERROR_ALREADY_EXISTS
        return None
    return mutex


def main() -> None:
    mutex = acquire_single_instance_mutex()
    if mutex is None:
        ctypes.windll.user32.MessageBoxW(
            0,
            "Windows Prayer Widget is already running.",
            "Prayer Widget",
            0x40,
        )
        return

    config = load_or_create_config()
    schedule_mgr = PrayerScheduleManager(CACHE_PATH)
    state_mgr = AlertStateManager(STATE_PATH)

    app = PrayerWidgetApp(
        config=config,
        save_config_cb=save_config,
        schedule_mgr=schedule_mgr,
        state_mgr=state_mgr,
        main_script=Path(__file__).resolve(),
    )
    app.run()


if __name__ == "__main__":
    main()
