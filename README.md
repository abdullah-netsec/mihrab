# Mihrab (مِحراب)

A calm, lightweight companion for Islamic prayer times, Iqama countdowns & check-in alerts, and live Holy Quran Radio — available across **Windows**, **macOS**, **Linux**, and **Android**.

## Downloads

Download the latest multi-OS builds from [GitHub Releases](https://github.com/abdullah-netsec/mihrab/releases):

- **Windows (x64)**: `Mihrab-<version>-windows-x64.exe` (or `.zip`)
- **macOS (Apple Silicon)**: `Mihrab-<version>-macos-arm64.dmg` (or `.zip`) — drag `Mihrab.app` to Applications; right-click → **Open** on first launch if Gatekeeper prompts for unsigned apps
- **Linux (x86_64)**: `Mihrab-<version>-linux-x86_64.AppImage` or `Mihrab-<version>-linux-x86_64.tar.gz` (includes `install.sh` and `.desktop` launcher; install `mpv` or `ffmpeg` for audio streaming & Adhan playback, and `libnotify-bin` for desktop notifications)
- **Android (APK, Android 8.0+)**: `Mihrab-<version>-android.apk` — native Kotlin/Jetpack Compose app with background prayer alarms, foreground live Quran Radio service, bundled Adhan audio, and full theme/settings parity

## Features

- **Prayer Times & Hijri Date**: Syncs daily schedules and Hijri dates via the [Aladhan API](https://aladhan.com/) (cached locally) with automatic offline Jean Meeus astronomical calculation fallback (`prayer_times.py` / `PrayerCalculator.kt`).
  - **10 Calculation Methods**: Umm Al-Qura (Makkah), Muslim World League, Egyptian General Authority of Survey, ISNA, Karachi, Kuwait, Qatar, Dubai (UAE), Singapore (MUIS), and Diyanet (Turkey).
  - **Madhhab & Offsets**: Standard (Shafi'i/Maliki/Hanbali) or Hanafi Asr calculation, plus per-prayer minute adjustments.
  - **Location**: IP auto-detection on first run or city/country search via OpenStreetMap Nominatim (with manual lat/lon support).
- **Adhan, Iqama & Check-In Alerts**:
  - Configurable Iqama delays per prayer, configurable missed-Iqama grace period, and repeatable alert chimes.
  - Plays live Riyadh Holy Quran Radio or bundled Adhan audio (`assets/adhan.mp3` / `res/raw/adhan.mp3`) on Adhan, escalating through Iqama and missed-Iqama reminders with native OS notifications and check-in prompts.
- **Live Holy Quran Radio**:
  - Background streamer for Riyadh Holy Quran Radio (`quran_radio.py` / `QuranRadioService.kt`) with Play/Stop control, live volume slider, mute toggle, and automatic reconnection.
  - Coordinates smoothly with prayer alerts: reuses an already-audible radio stream during Adhan, and pauses radio during Iqama or missed-Iqama alerts before resuming afterward.
- **Calm Multi-Theme Design**:
  - Three WCAG-AA contrast-checked themes (**Misty Sage**, **Warm Linen**, **Twilight Mist**).
  - Desktop widget supports Always-on-Top pin toggle, single-instance guard, and OS login autostart (Windows Registry, macOS LaunchAgent, Linux XDG Autostart).

## Running from Source (Desktop)

- **Requirements**: Python 3.10+ (`tkinter`), optional `Pillow>=10.0.0` (bundled in builds; enables antialiased rounded corners and icons). On Linux, install `python3-tk` and optionally `mpv` or `ffmpeg`.

```bash
git clone https://github.com/abdullah-netsec/mihrab.git
cd mihrab
pip install -r requirements.txt
python main.py
```

On Windows, you can also double-click `Launch Prayer Widget.bat`.

## Building Release Packages Locally

### Desktop (Windows, macOS, Linux)

```bash
pip install -r requirements-build.txt
python scripts/build_desktop.py --version v1.0.0
```

Outputs are created in `release/`.

### Android APK

Requires JDK 17, Android SDK (API 35), and Gradle 8.9+:

```bash
gradle -p android testDebugUnitTest assembleRelease -PversionName=1.0.0
```

## Running Tests

Desktop unit tests:

```bash
python -m unittest discover -p "test_*.py" -v
```

Android unit tests:

```bash
gradle -p android testDebugUnitTest
```

## Project Structure

- `main.py` — Desktop entry point, CLI `--version` / `--smoke-test` flags, configuration loading, and single-instance guard
- `platform_utils.py` — Cross-platform OS paths, single-instance locking, subprocess guards, and autostart integration
- `ui_widget.py` — Main desktop widget, check-in alert popup, and settings dialog
- `ui_theme.py` — Themes (`Misty Sage`, `Warm Linen`, `Twilight Mist`), custom Tkinter widgets, and OS font/chrome helpers
- `prayer_times.py` — Aladhan API client, offline astronomical prayer-time calculator, caching, and geocoding
- `alert_state.py` — Daily prayer/Iqama check-in state machine and alert evaluator
- `notifier.py` — Cross-platform notifications (`powershell` WinRT toast / `osascript` / `notify-send`), Adhan playback, and chimes
- `quran_radio.py` — Live Riyadh Holy Quran Radio streaming controller and alert coordinator
- `scripts/generate_icons.py` — Generates `.ico`, `.icns`, `.png`, and Android `mipmap-*` icons
- `scripts/build_desktop.py` — Builds and packages PyInstaller binaries, `.dmg`, `.AppImage`, `.tar.gz`, and `.zip`
- `scripts/macos_audio_helper.swift` — Native `AVFoundation` audio streaming helper for macOS
- `android/` — Native Kotlin + Jetpack Compose Android application & Gradle project
- `.github/workflows/release.yml` — Automated multi-OS build and GitHub Release workflow
- `test_prayer_widget.py` — Desktop unit test suite
