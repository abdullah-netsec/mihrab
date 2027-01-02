"""Entry point for the Mihrab Prayer Times & Iqama Widget."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Optional

from alert_state import AlertStateManager
from platform_utils import (
    APP_NAME,
    APP_VERSION,
    acquire_single_instance_lock,
    get_data_dir,
    get_resource_path,
    show_already_running_notice,
)
from prayer_times import PrayerScheduleManager, autodetect_location, calculate_astronomical_times
from ui_theme import THEMES
from ui_widget import PrayerWidgetApp

APP_DIR = get_data_dir()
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
    "auto_location": True,
    "theme": "misty_sage",
    "language": "en",
    "adhan_voice": "default",
    "adhan_custom_path": "",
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
        if detected.get("method"):
            cfg["method"] = str(detected["method"])
    save_config(cfg)
    return cfg


def save_config(cfg: dict) -> None:
    try:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    except OSError:
        pass


def acquire_single_instance_mutex() -> object | None:
    """Prevent multiple simultaneous instances of the widget."""
    return acquire_single_instance_lock()


def _safe_print(text: str) -> None:
    if sys.stdout is not None:
        try:
            print(text, flush=True)
        except OSError:
            pass


def run_smoke_test() -> int:
    """Validate bundled assets, prayer math, and themes for CI/release verification."""
    adhan_asset = get_resource_path("assets", "adhan.mp3")
    if not adhan_asset.is_file():
        raise FileNotFoundError(f"Missing bundled Adhan audio: {adhan_asset}")

    times = calculate_astronomical_times(
        dt.date(2026, 11, 27),
        lat=24.7136,
        lon=46.6753,
        tz_offset_hours=3.0,
        method_key="umm_al_qura",
        asr_madhhab="standard",
    )
    if not (times["Fajr"] < times["Sunrise"] < times["Dhuhr"] < times["Asr"] < times["Maghrib"] < times["Isha"]):
        raise AssertionError("Astronomical prayer order check failed")

    for required_theme in ("misty_sage", "warm_linen", "twilight_mist"):
        if required_theme not in THEMES:
            raise AssertionError(f"Missing theme: {required_theme}")

    _safe_print("OK")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="mihrab", add_help=False)
    parser.add_argument("--version", action="store_true")
    parser.add_argument("--smoke-test", action="store_true")
    args, _unknown = parser.parse_known_args(argv)

    if args.version:
        _safe_print(f"{APP_NAME} {APP_VERSION}")
        return 0

    if args.smoke_test:
        return run_smoke_test()

    mutex = acquire_single_instance_mutex()
    if mutex is None:
        show_already_running_notice()
        return 0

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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
