<div align="center">

# ☾ Mihrab · مِحراب

**Win32-native desktop prayer schedule, Iqama check-in state machine, and live Holy Quran Radio for Windows 10 & 11.**

[![Python](https://img.shields.io/badge/Python-3.10%2B-86B8A2?style=for-the-badge&logo=python&logoColor=181F1D&labelColor=202926)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Windows-10%20%2F%2011-90B7C7?style=for-the-badge&logo=windows11&logoColor=1B1E26&labelColor=232732)](#installation--startup)
[![Dependencies](https://img.shields.io/badge/Runtime-Pure%20Stdlib%20(Pillow%20Opt.)-D6B889?style=for-the-badge&labelColor=202926)](#requirements)
[![Themes](https://img.shields.io/badge/Contrast-WCAG%20AA%20Verified-86B8A2?style=for-the-badge&labelColor=202926)](#screenshots)
[![Tests](https://img.shields.io/badge/Unit%20Tests-17%20Passing-76A891?style=for-the-badge&labelColor=202926)](#testing)

[Screenshots](#-screenshots) · [Architecture](#-architecture) · [Startup & Auto-Boot](#-installation--startup) · [Audio & Radio](#-audio--radio-coordination) · [Configuration](#-technical-reference) · [Testing](#-testing)

</div>

---

## 📸 Screenshots

### Theme Gallery

Three WCAG-AA contrast-checked palettes with native Windows 11 DWM titlebar tinting, rounded window corners, and 4× supersampled card rendering.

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
      <img src="docs/screenshots/settings-dialog.png" alt="Mihrab Settings dialog with themes, location, calculation methods, Iqama delays, and Windows startup toggle" />
      <br />
      <sub><b>Settings &amp; Startup Control</b> — Location lookup, 10 calculation methods, per-prayer Iqama/offsets, and <code>Start with Windows</code></sub>
    </td>
    <td align="center" width="46%">
      <img src="docs/screenshots/alert-popup.png" alt="Mihrab Always-on-Top Check-In Alert Popup for Maghrib Adhan" />
      <br />
      <sub><b>Always-on-Top Check-In Alert</b> — Escalating Adhan, Iqama, and Missed-Iqama check-in popup</sub>
    </td>
  </tr>
</table>

---

## ⚡ Core Engineering

- **Hybrid Prayer Engine (`prayer_times.py`)** — Syncs daily schedules and Hijri dates from the Aladhan API into a bounded 14-day local cache (`cache.json`), with automatic offline astronomical calculation across **10 calculation methods** and **Standard / Hanafi** Asr madhhab.
- **Live Holy Quran Radio (`quran_radio.py`)** — Streams Riyadh Holy Quran Radio (`stream.radiojar.com/0tpy1h0kxtzuv`) through a hidden PowerShell `WMPlayer.OCX` COM host controlled via stdin IPC (`VOL:<0..100>` / `QUIT`), complete with mute state, live slider sync, and exponential-backoff auto-reconnect (`2s → 4s → 8s`).
- **Escalating Alert State Machine (`alert_state.py`, `notifier.py`)** — Tracks per-prayer check-in states (`Adhan → Iqama → Missed Iqama`) persisted in `state.json`, firing WinRT Windows 10/11 Toast notifications (`scenario="alarm"`), live stream / WinMM MCI `assets/adhan.mp3` playback, and `winsound.Beep` chimes until checked in.
- **Native Windows 11 Craft (`ui_theme.py`, `main.py`)** — Applies `dwmapi.DwmSetWindowAttribute` dark mode, rounded corners, and custom caption/border colors, enables DPI awareness, guards against duplicate launches with kernel mutex `Global\WindowsPrayerWidgetMutex_v1`, and validates every theme against WCAG AA contrast ratios (`>= 4.5:1`).

---

## 🏗 Architecture

```mermaid
flowchart TD
    Entry["main.py (Single-Instance Mutex + Config Bootstrap)"] --> App["PrayerWidgetApp (Tkinter + Win11 DWM Chrome)"]
    App --> Sched["PrayerScheduleManager (prayer_times.py)"]
    Sched -->|Online| Aladhan["Aladhan REST API"]
    Sched -->|14-Day Bound| Cache["cache.json"]
    Sched -->|Offline Fallback| Astro["Astronomical Solver (10 Methods)"]

    App -->|1s Tick| State["AlertStateManager (alert_state.py + state.json)"]
    State -->|ActiveAlert| Coord["RadioAlertCoordinator (quran_radio.py)"]

    Coord -->|Live Stream / Pause & Resume| Radio["QuranRadioPlayer (Hidden PowerShell + WMPlayer.OCX IPC)"]
    Coord -->|Escalated Audio| Notif["BeepAlarmController + WinRT Toast (notifier.py)"]
    Notif -->|Adhan Fallback| MCI["WinMM MCI (assets/adhan.mp3) -> winsound.Beep"]
```

---

## 🚀 Installation & Startup

### Requirements

- **OS:** Windows 10 or Windows 11
- **Python:** Python `3.10+` (uses Python standard library only)
- **Optional UI Polish:** `Pillow` enables 4× supersampled antialiased rounded cards, crescent emblem, and theme swatches (automatically falls back to native Tk if omitted):

```powershell
pip install pillow
```

### Quick Start

```powershell
git clone https://github.com/abdullah-netsec/mihrab.git
cd mihrab
python main.py
```

#### Silent Windowless Launch (No Console Window)

- Double-click **`Launch Prayer Widget.bat`**, which resolves Python cleanly via `PATH` without any hardcoded user paths:
  1. `pyw "%~dp0main.py"` (Python Launcher, windowless)
  2. `pythonw "%~dp0main.py"` (if `pyw` is unavailable)
  3. `python "%~dp0main.py"` (console fallback)
- Or run directly from a terminal:

```powershell
pyw main.py
```

### First-Run Bootstrapping

On initial launch, Mihrab creates its local runtime state in the repository directory (ignored by Git via `.gitignore`):

| File | Purpose | Behavior on Boot |
| :--- | :--- | :--- |
| `config.json` | City, coordinates, method, theme, Iqama delays, volume | Auto-detects approximate city & coordinates via `ip-api.com` if missing (defaults to Riyadh if offline). |
| `cache.json` | Cached Aladhan prayer times & Hijri dates | Keeps up to the latest 14 `date\|lat\|lon\|method\|madhhab` entries. |
| `state.json` | Daily Adhan / Iqama / Missed check-in flags | Resets on date rollover; prayers whose `iqama + grace + 30 min` window has already passed are marked `expired_on_boot` to avoid stale alarms. |

### Auto-Start with Windows

#### Option A — Built-in Registry Toggle (Recommended)

1. Click **Settings** in the top-right corner of the widget.
2. Under **Alerts & Behavior**, check **Start with Windows**.
3. Click **Save & Apply**.

Mihrab writes the standard per-user Windows Run entry directly through `winreg` (no administrator privileges required):

```text
Registry Key : HKCU\Software\Microsoft\Windows\CurrentVersion\Run
Value Name   : WindowsPrayerWidget
Value Data   : "<path-to-pythonw.exe>" "<path-to-mihrab>\main.py"
```

Verify or remove the startup entry from PowerShell at any time:

```powershell
# Inspect current startup registration
Get-ItemProperty -Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run" -Name "WindowsPrayerWidget"

# Remove manually if needed
Remove-ItemProperty -Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run" -Name "WindowsPrayerWidget"
```

#### Option B — Windows Startup Folder

1. Right-click **`Launch Prayer Widget.bat`** → **Create shortcut**.
2. Press `Win + R`, enter `shell:startup`, and press **Enter**.
3. Move the shortcut into the opened Startup folder.

#### Single-Instance Guard

Launching Mihrab manually while an auto-started instance is already running will not spawn a duplicate window — `acquire_single_instance_mutex()` acquires `Global\WindowsPrayerWidgetMutex_v1` via `kernel32.CreateMutexW` and displays an informational prompt if active.

---

## 📻 Audio & Radio Coordination

`RadioAlertCoordinator` prevents audio collisions between live Quran Radio and time-critical prayer alerts:

| Trigger Event | Live Radio State | Coordinator Action | Alert Audio Pipeline |
| :--- | :--- | :--- | :--- |
| **Adhan** | Playing & Audible (`vol > 0`, unmuted) | Reuses active live radio stream | No duplicate stream or chime launched |
| **Adhan** | Stopped or Muted | Pauses radio if active (remembers state) | Live Quran stream → `assets/adhan.mp3` (MCI) → 2-note chime |
| **Iqama** | Any active stream | Pauses radio (resumes after check-in) | Rising 3-note chime until checked in |
| **Missed Iqama** | Any active stream | Pauses radio (resumes after ack) | Urgent alternating chime (`0.55×` interval) until acknowledged |
| **Manual ▶ Play** | Active `Adhan` alert | Stops alert beeper & marks radio reused | Resumes continuous live radio stream |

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
<summary><b>Win32 &amp; Windows 11 DWM Internals</b></summary>

- **DWM Window Chrome (`ui_theme.py`):** Sets `DWMWA_USE_IMMERSIVE_DARK_MODE` (`20`), `DWMWA_WINDOW_CORNER_PREFERENCE = DWMWCP_ROUND` (`33 → 2`), `DWMWA_BORDER_COLOR` (`34`), `DWMWA_CAPTION_COLOR` (`35`), and `DWMWA_TEXT_COLOR` (`36`) via `dwmapi.DwmSetWindowAttribute`.
- **DPI & Typography:** Calls `shcore.SetProcessDpiAwareness(1)` (falling back to `user32.SetProcessDPIAware()`) and resolves `Segoe UI Variable Display`, `Segoe UI Variable Text`, and `Cascadia Mono` with clean fallbacks.
- **Native Toasts & Audio:** Fires Windows 10/11 WinRT XML toasts asynchronously under `"Windows Prayer Widget"` (`scenario="alarm"` for Iqama/Missed Iqama) and plays `assets/adhan.mp3` via `winmm.mciSendStringW`.

</details>

---

## 📁 Project Structure

```text
mihrab/
├── main.py                     # Entry point, config bootstrap, single-instance Win32 mutex
├── ui_widget.py                # Main widget, CheckInPopup, SettingsDialog, Windows startup hook
├── ui_theme.py                 # Themes (WCAG AA), 4x Pillow widgets, Win11 DWM chrome, CalmSlider
├── prayer_times.py             # Aladhan API sync, 14-day cache, astronomical solver, Nominatim geocoding
├── alert_state.py              # Daily Adhan / Iqama / Missed-Iqama state machine & boot expiration
├── notifier.py                 # WinRT Toast notifications, WinMM MCI Adhan player, chime controller
├── quran_radio.py              # Riyadh Quran Radio streamer (WMPlayer.OCX IPC) & alert coordinator
├── test_prayer_widget.py       # Unit test suite (17 tests across 6 test classes)
├── Launch Prayer Widget.bat    # Portable console-free launcher (pyw -> pythonw -> python)
├── assets/
│   └── adhan.mp3               # Local Adhan fallback audio
└── docs/
    └── screenshots/            # Verified Windows 11 UI captures
```

---

## 🧪 Testing

Run the full unit test suite (covers astronomical solver, Aladhan offsets, alert state machine, WCAG-AA theme contrast, slider pixel mapping, Quran radio session lifecycle/reconnects, and alert coordination):

```powershell
python -m unittest discover -p "test_*.py" -v
```
