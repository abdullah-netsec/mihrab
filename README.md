<div align="center">

# ☾ Mihrab · مِحراب

**Calm, native-feeling Islamic prayer times, Iqama check-in state machine, and live Holy Quran Radio — built for Windows, macOS, Linux & Android.**

[![Platforms](https://img.shields.io/badge/Platforms-Windows%20·%20macOS%20·%20Linux%20·%20Android-86B8A2?style=for-the-badge&labelColor=202926)](https://github.com/abdullah-netsec/mihrab/releases)
[![Desktop](https://img.shields.io/badge/Desktop-Python%203.10%2B%20(Tkinter)-90B7C7?style=for-the-badge&logo=python&logoColor=1B1E26&labelColor=232732)](#running-from-source-desktop)
[![Android](https://img.shields.io/badge/Android-Kotlin%20·%20Jetpack%20Compose-D6B889?style=for-the-badge&logo=android&logoColor=181F1D&labelColor=202926)](#android-apk)
[![Themes](https://img.shields.io/badge/Themes-WCAG%20AA%20Verified-86B8A2?style=for-the-badge&labelColor=202926)](#-screenshots)
[![Tests](https://img.shields.io/badge/Tests-24%20Desktop%20%2B%205%20Android-76A891?style=for-the-badge&labelColor=202926)](#-testing)

[Downloads](#-downloads) · [Screenshots](#-screenshots) · [Platform Matrix](#-cross-platform-engine-matrix) · [Architecture](#-architecture) · [Startup & Auto-Boot](#-startup--auto-start) · [Audio & Radio](#-audio--radio-coordination) · [Build Locally](#-building-release-packages-locally) · [Reference](#-technical-reference)

</div>

---

## 📦 Downloads

Pre-built multi-OS binaries and signed APKs are published automatically via GitHub Actions on every release tag with `SHA256SUMS.txt` verification on **[GitHub Releases](https://github.com/abdullah-netsec/mihrab/releases)**.

| Platform | Release Artifacts | Install & First-Launch Notes |
| :--- | :--- | :--- |
| **Windows (x64)** | `Mihrab-<version>-windows-x64-setup.exe`<br>`Mihrab-<version>-windows-x64.exe`<br>`Mihrab-<version>-windows-x64.zip` | Per-user installer with Desktop & Start Menu icon (recommended), or standalone portable `.exe` / `.zip` with an in-app **Create Desktop Icon** button in **Settings** — zero Python installation required. |
| **macOS (Apple Silicon)** | `Mihrab-<version>-macos-arm64.dmg`<br>`Mihrab-<version>-macos-arm64.zip` | Drag `Mihrab.app` to Applications. Right-click → **Open** on first launch if Gatekeeper prompts for unsigned apps. Includes native `AVFoundation` audio helper. |
| **Linux (x86_64)** | `Mihrab-<version>-linux-x86_64.AppImage`<br>`Mihrab-<version>-linux-x86_64.tar.gz` | Run AppImage (`chmod +x`) or extract tarball and run `install.sh` (installs binary, icon, and `.desktop` launcher). Install `mpv` or `ffmpeg` for streaming/Adhan and `libnotify-bin` for desktop notifications. |
| **Android (8.0+ / API 26+)** | `Mihrab-<version>-android.apk` | Native Kotlin + Jetpack Compose Material 3 app with exact prayer alarms, boot recovery, foreground live Quran Radio service, and bundled Adhan audio. |

---

## 📸 Screenshots

### Theme Gallery

Three WCAG-AA contrast-checked palettes (`>= 4.5:1`) with shared color parity across **Desktop** (`ui_theme.py`, 4× supersampled antialiased cards + Win11 DWM chrome) and **Android** (`MihrabTheme.kt`).

<table>
  <tr>
    <td align="center" width="33.3%">
      <img src="docs/screenshots/widget-misty-sage.png" alt="Mihrab Misty Sage theme with Live Quran Radio" />
      <br />
      <sub><b>Misty Sage</b> — Live Quran Radio (<code>● Live</code>)</sub>
    </td>
    <td align="center" width="33.3%">
      <img src="docs/screenshots/widget-warm-linen.png" alt="Mihrab Warm Linen daylight theme" />
      <br />
      <sub><b>Warm Linen</b> — Daylight Mode</sub>
    </td>
    <td align="center" width="33.3%">
      <img src="docs/screenshots/widget-twilight-mist.png" alt="Mihrab Twilight Mist midnight theme" />
      <br />
      <sub><b>Twilight Mist</b> — Midnight Slate</sub>
    </td>
  </tr>
</table>

### Controls & Check-In Reminders

<table>
  <tr>
    <td align="center" width="54%">
      <img src="docs/screenshots/settings-dialog.png" alt="Mihrab Settings dialog with themes, location, calculation methods, Iqama delays, and OS autostart toggle" />
      <br />
      <sub><b>Settings &amp; OS Autostart</b> — Location lookup, 10 calculation methods, per-prayer Iqama/offsets, and native login autostart</sub>
    </td>
    <td align="center" width="46%">
      <img src="docs/screenshots/alert-popup.png" alt="Mihrab Always-on-Top Check-In Alert Popup for Maghrib Adhan" />
      <br />
      <sub><b>Always-on-Top Check-In Alert</b> — Escalating Adhan, Iqama, and Missed-Iqama check-in prompt</sub>
    </td>
  </tr>
</table>

---

## 🖥 Cross-Platform Engine Matrix

| Subsystem | Windows | macOS | Linux | Android |
| :--- | :--- | :--- | :--- | :--- |
| **UI & Chrome** | Tkinter + Win11 DWM (`ctypes`) | Tkinter + Native `.app` bundle | Tkinter + AppImage / `.desktop` | Native Kotlin + Jetpack Compose |
| **Live Quran Radio** | Hidden PowerShell `WMPlayer.OCX` stdin IPC | Swift `AVFoundation` binary (`mihrab-audio`) | `mpv` Unix socket IPC (`cvlc` / `ffplay` / `gst-play-1.0` fallback) | Foreground `QuranRadioService` (`mediaPlayback`) |
| **Adhan & Chimes** | WinMM MCI `adhan.mp3` + `winsound.Beep` | `afplay` (`adhan.mp3` + synthesized 44.1 kHz WAV chimes) | `mpv` / `ffplay` / `paplay` / `pw-play` / `aplay` + WAV chimes | Bundled `res/raw/adhan.mp3` + `PrayerAlertController` |
| **Notifications** | WinRT XML Toast (`scenario="alarm"`) | Native `osascript` notification | `notify-send` (`critical` / `normal`) | Android Notification Channels + `PrayerAlarmReceiver` |
| **Single-Instance** | `kernel32.CreateMutexW` (`Global\WindowsPrayerWidgetMutex_v1`) | `fcntl.flock` (`mihrab.lock`) | `fcntl.flock` (`mihrab.lock`) | `launchMode="singleTop"` |
| **Login / Boot Auto-Start** | `HKCU\...\Run\Mihrab` | `~/Library/LaunchAgents/com.mihrab.app.plist` | `~/.config/autostart/mihrab.desktop` | `BootReceiver` (`BOOT_COMPLETED`, `TIME_SET`, `TIMEZONE_CHANGED`) |

---

## 🏗 Architecture

```mermaid
flowchart TD
    subgraph Desktop["Desktop App (Windows · macOS · Linux)"]
        Entry["main.py (CLI Flags, Single-Instance Lock, Data Dir)"] --> App["PrayerWidgetApp (ui_widget.py + ui_theme.py)"]
        Entry --> Plat["platform_utils.py (Win32 / LaunchAgents / XDG Autostart)"]
        App --> Sched["PrayerScheduleManager (prayer_times.py)"]
        Sched -->|Online| Aladhan["Aladhan API + Nominatim"]
        Sched -->|14-Day Bound| Cache["cache.json"]
        Sched -->|Offline Fallback| Astro["Astronomical Solver (10 Methods)"]
        App -->|1s Tick| State["AlertStateManager (alert_state.py + state.json)"]
        State -->|ActiveAlert| Coord["RadioAlertCoordinator (quran_radio.py)"]
        Coord -->|Stream / Pause & Resume| Radio["QuranRadioPlayer (WMPlayer.OCX / AVFoundation / mpv IPC)"]
        Coord -->|Audio + OS Toast| Notif["BeepAlarmController + send_notification (notifier.py)"]
    end

    subgraph Android["Android App (Kotlin + Jetpack Compose)"]
        Act["MainActivity.kt (MainScreen + SettingsScreen + MihrabTheme)"] --> Repo["PrayerRepository.kt + PrayerCalculator.kt"]
        Act --> AState["AlertStateManager.kt"]
        Boot["BootReceiver.kt + PrayerAlarmScheduler.kt"] --> Recv["PrayerAlarmReceiver.kt"]
        Recv --> AlertCtrl["PrayerAlertController.kt (res/raw/adhan.mp3)"]
        Act --> RadioSvc["QuranRadioService.kt (Foreground MediaPlayback)"]
    end
```

---

## 🚀 Startup & Auto-Start

### Running from Source (Desktop)

- **Requirements:** Python `3.10+` (`tkinter`), optional `Pillow>=10.0.0` (4× supersampled rounded cards & icons; bundled automatically in releases).
- **Linux Extras:** Install `python3-tk` plus `mpv` or `ffmpeg` (radio & Adhan playback) and `libnotify-bin` (desktop notifications).

```bash
git clone https://github.com/abdullah-netsec/mihrab.git
cd mihrab
pip install -r requirements.txt
python main.py
```

#### CLI Flags & Silent Windows Launch

- **Version & Smoke Test:**
  ```bash
  python main.py --version      # Prints: Mihrab 1.0.2
  python main.py --smoke-test   # Verifies bundled adhan.mp3, prayer math ordering, and themes -> OK
  ```
- **Windows Windowless Launch:** Double-click **`Launch Prayer Widget.bat`** (portable `PATH` resolver: `pyw` → `pythonw` → `python`, zero hardcoded paths) or run `pyw main.py`.

### Runtime Data Directories & Boot Protection

When running from source, `config.json`, `cache.json`, and `state.json` live in the repository root (ignored by `.gitignore`). Packaged/frozen builds store user data in standard per-OS locations via `platform_utils.get_data_dir()`:

| Mode / OS | Config, Cache & State Directory |
| :--- | :--- |
| **Source Checkout** | `<repo-root>/` |
| **Windows (Frozen)** | `%APPDATA%\Mihrab\` |
| **macOS (Frozen)** | `~/Library/Application Support/Mihrab/` |
| **Linux (Frozen)** | `$XDG_CONFIG_HOME/mihrab/` (defaults to `~/.config/mihrab/`) |

On first boot (and at startup when **Use device location & regional broadcast automatically** is enabled), Mihrab detects your device coordinates and city via the OS location service (Windows Location Service / Android `LocationManager`, falling back to IP geolocation APIs and defaulting to Riyadh if offline), auto-selects the regional calculation method and Holy Quran Radio broadcast, caches up to 14 `date|lat|lon|method|madhhab` schedule entries in `cache.json`, and marks any prayer whose `iqama + grace + 30 min` window has already elapsed as `expired_on_boot` so stale alarms never fire after startup. Check-in completion is popup-only (triggered alerts only) and daily timing rolls cleanly into tomorrow's Fajr after Isha.

### Auto-Start on Login / Boot

Open **Settings** → **Alerts & Behavior** → toggle the OS autostart checkbox → **Save & Apply** (`set_autostart()` in `platform_utils.py`):

<details>
<summary><b>Windows — Registry Key (<code>Start with Windows</code>) &amp; Startup Folder</b></summary>

- **Registry Key:** `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`
- **Value Name:** `Mihrab` (automatically cleans up legacy `WindowsPrayerWidget` entries)
- **Value Data:** `"<path-to-pythonw.exe>" "<path-to-main.py>"` (or `"<path-to-Mihrab.exe>"` in frozen builds)

```powershell
# Inspect Windows autostart registration
Get-ItemProperty -Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run" -Name "Mihrab"

# Remove manually if needed
Remove-ItemProperty -Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run" -Name "Mihrab"
```

*Alternative:* Press `Win + R`, run `shell:startup`, and place a shortcut to **`Launch Prayer Widget.bat`**.

</details>

<details>
<summary><b>macOS — LaunchAgent (<code>Start at Login</code>)</b></summary>

Writes a standard user LaunchAgent plist at `~/Library/LaunchAgents/com.mihrab.app.plist` with `RunAtLoad = true` and `KeepAlive = false`:

```bash
# Inspect or unload LaunchAgent
cat ~/Library/LaunchAgents/com.mihrab.app.plist
launchctl unload ~/Library/LaunchAgents/com.mihrab.app.plist
```

</details>

<details>
<summary><b>Linux — XDG Autostart Entry (<code>Start on Login</code>)</b></summary>

Writes `$XDG_CONFIG_HOME/autostart/mihrab.desktop` (default `~/.config/autostart/mihrab.desktop`) with `X-GNOME-Autostart-enabled=true`, automatically targeting `$APPIMAGE`, the frozen binary, or the Python entrypoint:

```bash
cat ~/.config/autostart/mihrab.desktop
```

</details>

<details>
<summary><b>Android — Automatic Exact-Alarm Recovery</b></summary>

Handled automatically via `BootReceiver.kt` listening for `BOOT_COMPLETED`, `TIME_SET`, and `TIMEZONE_CHANGED`, rescheduling upcoming Adhan/Iqama triggers through `PrayerAlarmScheduler` (`SCHEDULE_EXACT_ALARM`).

</details>

---

## 📻 Audio & Radio Coordination

`RadioAlertCoordinator` automatically selects the regional Holy Quran Radio broadcast (`resolve_station_for_location` / `BroadcastDirectory`: **Riyadh**, **Makkah**, **Cairo**, **Sharjah**, **Algiers**, **Islamabad**, **Turkey**, with Makkah as the global fallback; exponential-backoff auto-reconnect `2s → 4s → 8s`) and coordinates it with time-critical prayer alerts. Live radio is used for Adhan only when the station broadcasts that city's live Adhan; for other cities, radio pauses cleanly during Adhan so bundled `assets/adhan.mp3` plays at the exact local prayer time and resumes automatically after check-in:

| Trigger Event | Live Radio State | Coordinator Action | Alert Audio Pipeline |
| :--- | :--- | :--- | :--- |
| **Adhan** | Playing & Audible (`vol > 0`, unmuted), city matches station live Adhan | Reuses active live radio stream | No duplicate stream or chime launched |
| **Adhan** | Stopped/Muted or city differs from station live Adhan | Pauses radio if active (remembers state) | City-matched live stream (if supported) or bundled `assets/adhan.mp3` → 2-note chime |
| **Iqama** | Any active stream | Pauses radio (resumes after check-in) | Rising 3-note chime until checked in |
| **Missed Iqama** | Any active stream | Pauses radio (resumes after ack) | Urgent alternating chime (`0.55×` interval) until acknowledged |
| **Manual ▶ Play** | Active `Adhan` alert | Stops alert beeper & marks radio reused | Resumes continuous live radio stream |

---

## 🛠 Building Release Packages Locally

### Desktop (`Windows`, `macOS`, `Linux`)

```bash
pip install -r requirements-build.txt
python scripts/build_desktop.py --version v1.0.2
```

`scripts/build_desktop.py` generates platform icons (`scripts/generate_icons.py`), compiles `scripts/macos_audio_helper.swift` on macOS, builds PyInstaller binaries, compiles `scripts/mihrab_installer.iss` via Inno Setup on Windows, runs `--smoke-test`, and outputs platform packages into `release/`.

### Android APK

Requires **JDK 17**, **Android SDK (API 35)**, and **Gradle 8.9+**:

```bash
gradle -p android testDebugUnitTest assembleRelease -PversionName=1.0.2
```

Outputs `android/app/build/outputs/apk/release/app-release.apk` (supports optional signing via `MIHRAB_KEYSTORE_PATH`, `MIHRAB_KEYSTORE_PASSWORD`, `MIHRAB_KEY_ALIAS`, `MIHRAB_KEY_PASSWORD`). Pushing any `v*` tag triggers [`.github/workflows/release.yml`](.github/workflows/release.yml) to build and publish all 4 platform artifacts.

---

## 🔧 Technical Reference

<details>
<summary><b>Supported Calculation Methods (10 Built-In)</b></summary>

| Key | Aladhan ID | Authority / Method | Fajr Angle | Isha Spec | Maghrib Spec |
| :--- | :---: | :--- | :---: | :---: | :---: |
| `umm_al_qura` | `4` | Umm Al-Qura University, Makkah | `18.5°` | `90m` | `0m` |
| `mwl` | `3` | Muslim World League | `18.0°` | `17.0°` | `0m` |
| `egyptian` | `5` | Egyptian General Authority of Survey | `19.5°` | `17.5°` | `0m` |
| `isna` | `2` | Islamic Society of North America (ISNA) | `15.0°` | `15.0°` | `0m` |
| `karachi` | `1` | University of Islamic Sciences, Karachi | `18.0°` | `18.0°` | `0m` |
| `kuwait` | `9` | Kuwait | `18.0°` | `17.5°` | `0m` |
| `qatar` | `10` | Qatar | `18.0°` | `90m` | `0m` |
| `dubai` | `16` | Dubai (UAE) | `18.2°` | `18.2°` | `3m` |
| `singapore` | `11` | Majlis Ugama Islam Singapura | `20.0°` | `18.0°` | `0m` |
| `turkey` | `13` | Diyanet Isleri Baskanligi, Turkey | `18.0°` | `17.0°` | `0m` |

</details>

<details>
<summary><b>Configuration Schema (<code>config.json</code> defaults)</b></summary>

```json
{
  "city": "Riyadh",
  "country": "Saudi Arabia",
  "lat": 24.7136,
  "lon": 46.6753,
  "auto_location": true,
  "method": "umm_al_qura",
  "madhhab": "standard",
  "use_aladhan_api": true,
  "iqama_minutes": {
    "Fajr": 20,
    "Dhuhr": 15,
    "Asr": 15,
    "Maghrib": 5,
    "Isha": 15
  },
  "adjustments": {
    "Fajr": 0,
    "Sunrise": 0,
    "Dhuhr": 0,
    "Asr": 0,
    "Maghrib": 0,
    "Isha": 0
  },
  "beep_interval_sec": 3.0,
  "missed_iqama_grace_minutes": 5,
  "always_on_top": true,
  "theme": "misty_sage",
  "radio_volume": 75,
  "radio_muted": false,
  "window_x": null,
  "window_y": null
}
```

</details>

<details>
<summary><b>Win32 DWM &amp; Cross-Platform Audio Internals</b></summary>

- **Windows 11 DWM Chrome (`ui_theme.py`):** Sets `DWMWA_USE_IMMERSIVE_DARK_MODE` (`20`), `DWMWA_WINDOW_CORNER_PREFERENCE = DWMWCP_ROUND` (`33 → 2`), `DWMWA_BORDER_COLOR` (`34`), `DWMWA_CAPTION_COLOR` (`35`), and `DWMWA_TEXT_COLOR` (`36`) via `dwmapi.DwmSetWindowAttribute`, with `shcore.SetProcessDpiAwareness(1)` scaling.
- **macOS Native Streaming (`scripts/macos_audio_helper.swift`):** Compiles to `mihrab-audio` using `AVFoundation.AVPlayer` with stdin commands (`VOL:<0..100>` / `QUIT`) and stdout playback/stall events (`PLAYING` / `TIMEOUT` / `STALLED` / `ENDED:`).
- **POSIX Chime Synthesis (`notifier.py`):** Generates and caches 44.1 kHz 16-bit mono WAV chimes (`_ensure_chime_wav`) with linear attack/release envelopes for `afplay`, `paplay`, `pw-play`, `aplay`, `ffplay`, or `mpv`.

</details>

---

## 📁 Project Structure

```text
mihrab/
├── main.py                         # Desktop entrypoint, --version/--smoke-test CLI, config bootstrap
├── platform_utils.py               # Windows/macOS/Linux data dirs, locking, subprocess flags & autostart
├── ui_widget.py                    # Main widget, CheckInPopup, SettingsDialog & theme controller
├── ui_theme.py                     # WCAG-AA palettes, 4x Pillow widgets, CalmSlider & OS chrome
├── prayer_times.py                 # Aladhan API sync, 14-day cache, astronomical solver & Nominatim
├── alert_state.py                  # Daily Adhan / Iqama / Missed-Iqama state machine & boot expiration
├── notifier.py                     # WinRT/osascript/notify-send toasts, Adhan playback & WAV chimes
├── quran_radio.py                  # Cross-platform regional Quran Radio controller & alert coordinator
├── scripts/
│   ├── build_desktop.py            # Multi-OS PyInstaller packager (.exe/.zip/.dmg/.AppImage/.tar.gz)
│   ├── mihrab_installer.iss        # Windows Inno Setup 6 installer script (Desktop + Start Menu icons)
│   ├── generate_icons.py           # Generates .ico, .icns, .png & Android mipmap launcher icons
│   └── macos_audio_helper.swift    # Native macOS AVFoundation stream helper
├── android/                        # Native Kotlin + Jetpack Compose Android app & Gradle project
├── .github/workflows/release.yml   # Multi-OS CI build, APK signing/verification & GitHub Release workflow
├── assets/                         # Bundled adhan.mp3 & generated desktop icons (.ico/.icns/.png)
├── docs/screenshots/               # Verified UI captures across themes, Settings & Check-In popup
├── Launch Prayer Widget.bat        # Portable console-free Windows launcher (pyw -> pythonw -> python)
├── requirements.txt                # Runtime dependency (Pillow>=10.0.0 optional)
├── requirements-build.txt          # Build dependencies (Pillow + PyInstaller)
└── test_prayer_widget.py           # Desktop unit test suite (24 tests across 7 test classes)
```

---

## 🧪 Testing

### Desktop Unit Tests & Smoke Check

```bash
python -m unittest discover -p "test_*.py" -v   # 24 tests across 7 classes
python main.py --smoke-test                     # Asset, astronomical math & theme verification
```

### Android Unit Tests

```bash
gradle -p android testDebugUnitTest               # 5 JUnit tests in PrayerCoreTest.kt
```
