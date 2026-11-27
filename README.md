# Mihrab (مِحراب)

A calm, lightweight Windows desktop widget for Islamic prayer times, Iqama countdowns & check-in alerts, and live Holy Quran Radio.

## Features

- **Prayer Times & Hijri Date**: Syncs daily schedules and Hijri dates via the [Aladhan API](https://aladhan.com/) (cached locally in `cache.json`) with automatic offline astronomical calculation fallback (`prayer_times.py`).
  - **10 Calculation Methods**: Umm Al-Qura (Makkah), Muslim World League, Egyptian General Authority of Survey, ISNA, Karachi, Kuwait, Qatar, Dubai (UAE), Singapore (MUIS), and Diyanet (Turkey).
  - **Madhhab & Offsets**: Standard (Shafi'i/Maliki/Hanbali) or Hanafi Asr calculation, plus per-prayer minute adjustments.
  - **Location**: IP auto-detection on first run or city/country search via OpenStreetMap Nominatim (with manual lat/lon support).
- **Adhan, Iqama & Check-In Alerts**:
  - Configurable Iqama delays per prayer, configurable missed-Iqama grace period, and repeatable alert chimes.
  - Plays live Riyadh Holy Quran Radio or local Adhan audio (`assets/adhan.mp3`) on Adhan, escalating through Iqama and missed-Iqama reminders with native Windows 10/11 Toast notifications and check-in popups (`notifier.py`, `alert_state.py`).
- **Live Holy Quran Radio**:
  - Built-in background streamer for Riyadh Holy Quran Radio (`quran_radio.py`) with Play/Stop control, live volume slider, mute toggle, and automatic reconnection.
  - Coordinates smoothly with prayer alerts: reuses an already-audible radio stream during Adhan, and pauses radio during Iqama or missed-Iqama alerts before resuming afterward.
- **Calm Desktop Design**:
  - Three WCAG-AA contrast-checked themes (**Misty Sage**, **Warm Linen**, **Twilight Mist**) with Windows 11 DWM chrome (`ui_theme.py`, `ui_widget.py`).
  - Always-on-Top pin toggle, single-instance guard, and optional **Start with Windows** integration.

## Requirements

- **OS**: Windows 10 or Windows 11
- **Python**: Python 3.10+ (standard library only; optional `Pillow` package enables enhanced antialiased rounded corners and icons)

## Quick Start

```bash
git clone https://github.com/abdullah-netsec/mihrab.git
cd mihrab
python main.py
```

Or double-click `Launch Prayer Widget.bat` to launch without a console window (`pyw` / `pythonw`).

On first launch, `config.json`, `cache.json`, and `state.json` are generated automatically in the app directory to store your local preferences, cached schedules, and daily check-in state.

## Running Tests

```bash
python -m unittest discover -p "test_*.py" -v
```

## Project Structure

- `main.py` — Application entry point, configuration loading, and single-instance mutex guard
- `ui_widget.py` — Main desktop widget, check-in alert popup, and settings window
- `ui_theme.py` — Themes (`Misty Sage`, `Warm Linen`, `Twilight Mist`), custom Tkinter widgets, and Windows DWM chrome
- `prayer_times.py` — Aladhan API client, offline astronomical prayer-time calculator, caching, and geocoding
- `alert_state.py` — Daily prayer/Iqama check-in state machine and alert evaluator
- `notifier.py` — Windows Toast notifications, Adhan audio playback (MCI), and alert chime controller
- `quran_radio.py` — Live Riyadh Holy Quran Radio streaming controller and alert coordinator
- `assets/adhan.mp3` — Local Adhan fallback audio
- `test_prayer_widget.py` — Unit tests for prayer times, alert state machine, themes, and Quran radio coordination
- `Launch Prayer Widget.bat` — Portable Windows launcher
