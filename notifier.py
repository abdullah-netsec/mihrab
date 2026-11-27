"""Windows Toast notification and repeating beep alert engine."""

from __future__ import annotations

import ctypes
import subprocess
import threading
import time
import urllib.request
import winsound
from pathlib import Path
from typing import Optional

from quran_radio import RIYADH_QURAN_RADIO_URL

DEFAULT_ADHAN_AUDIO_PATH = Path(__file__).resolve().parent / "assets" / "adhan.mp3"

try:
    CREATE_NO_WINDOW = subprocess.CREATE_NO_WINDOW
except AttributeError:
    CREATE_NO_WINDOW = 0x08000000


def _xml_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def send_windows_toast(title: str, message: str, urgent: bool = False) -> None:
    """Send a native Windows 10/11 toast notification asynchronously."""
    safe_title = _xml_escape(title)
    safe_msg = _xml_escape(message)
    scenario = ' scenario="alarm"' if urgent else ""

    ps_script = f"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml(@"
<toast{scenario}>
  <visual>
    <binding template="ToastGeneric">
      <text>{safe_title}</text>
      <text>{safe_msg}</text>
    </binding>
  </visual>
  <audio silent="true"/>
</toast>
"@)
$notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("Windows Prayer Widget")
$notifier.Show([Windows.UI.Notifications.ToastNotification]::new($xml))
"""

    def _run() -> None:
        try:
            subprocess.run(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
                creationflags=CREATE_NO_WINDOW,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=8,
                check=False,
            )
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()


class BeepAlarmController:
    """Plays Adhan audio or repeating alert tones in a background thread until stopped."""

    def __init__(
        self,
        adhan_audio_path: Optional[Path] = None,
        quran_radio_url: Optional[str] = RIYADH_QURAN_RADIO_URL,
    ) -> None:
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._active_mode: Optional[str] = None
        self._radio_proc: Optional[subprocess.Popen[str]] = None
        self._adhan_audio_path = adhan_audio_path or DEFAULT_ADHAN_AUDIO_PATH
        self._quran_radio_url = quran_radio_url

    @property
    def is_beeping(self) -> bool:
        return self._thread is not None and self._thread.is_alive() and not self._stop_event.is_set()

    def start(self, mode: str = "adhan", interval_sec: float = 3.0) -> None:
        """Start (or escalate) repeating beeps for `mode` ('adhan', 'iqama', 'missed_iqama')."""
        with self._lock:
            if self.is_beeping and self._active_mode == mode:
                return
            self.stop_locked()
            self._active_mode = mode
            self._stop_event = threading.Event()
            stop_ev = self._stop_event
            self._thread = threading.Thread(
                target=self._beep_loop,
                args=(mode, max(1.0, float(interval_sec)), stop_ev),
                daemon=True,
            )
            self._thread.start()

    def stop(self) -> None:
        """Stop any active repeating beep loop."""
        with self._lock:
            self.stop_locked()

    def stop_locked(self) -> None:
        self._stop_event.set()
        self._active_mode = None
        proc = self._radio_proc
        self._radio_proc = None
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
            except Exception:
                pass

    def _play_pattern(self, mode: str, stop_ev: threading.Event) -> None:
        try:
            if mode == "missed_iqama":
                # Urgent alternating alarm
                for freq, dur in [(1650, 180), (950, 180), (1650, 180), (950, 180), (1800, 260)]:
                    if stop_ev.is_set():
                        return
                    winsound.Beep(freq, dur)
                    time.sleep(0.06)
            elif mode == "iqama":
                # Distinct rising 3-note Iqama chime
                for freq, dur in [(988, 160), (1319, 160), (1568, 240)]:
                    if stop_ev.is_set():
                        return
                    winsound.Beep(freq, dur)
                    time.sleep(0.07)
            else:
                # Pleasant 2-note Adhan chime
                for freq, dur in [(880, 180), (1175, 260)]:
                    if stop_ev.is_set():
                        return
                    winsound.Beep(freq, dur)
                    time.sleep(0.08)
        except RuntimeError:
            # Fallback if hardware beep is unavailable
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)

    def _play_live_quran_radio(self, stop_ev: threading.Event) -> bool:
        """Stream live Riyadh Quran Radio (Saudi Quran Radio) until stopped."""
        if not self._quran_radio_url:
            return False

        try:
            req = urllib.request.Request(self._quran_radio_url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                stream_url = resp.geturl()
        except Exception:
            return False

        if stop_ev.is_set():
            return True

        safe_url = stream_url.replace("'", "''")
        ps_script = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "$w = New-Object -ComObject WMPlayer.OCX; "
            f"$w.URL = '{safe_url}'; "
            "$w.controls.play(); "
            "for ($i = 0; $i -lt 50; $i++) { "
            "  [System.Windows.Forms.Application]::DoEvents(); "
            "  if ($w.playState -eq 3) { break }; "
            "  Start-Sleep -Milliseconds 150 "
            "}; "
            "if ($w.playState -ne 3 -and $w.playState -ne 6) { "
            "  $w.controls.stop(); $w.close(); exit 2 "
            "}; "
            "Write-Output 'PLAYING'; "
            "[Console]::Out.Flush(); "
            "while ($w.playState -eq 3 -or $w.playState -eq 6 -or $w.playState -eq 9) { "
            "  [System.Windows.Forms.Application]::DoEvents(); "
            "  Start-Sleep -Milliseconds 200 "
            "}; "
            "$w.controls.stop(); $w.close()"
        )

        proc: Optional[subprocess.Popen[str]] = None
        try:
            proc = subprocess.Popen(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
                creationflags=CREATE_NO_WINDOW,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            with self._lock:
                if stop_ev.is_set():
                    proc.terminate()
                    return True
                self._radio_proc = proc
            # Wait up to ~9s for 'PLAYING' confirmation before falling back
            deadline = time.monotonic() + 9.0
            started = False
            while not stop_ev.is_set():
                if proc.poll() is not None:
                    return started
                if not started and proc.stdout is not None:
                    line = proc.stdout.readline().strip()
                    if line == "PLAYING":
                        started = True
                        break
                if time.monotonic() > deadline:
                    return False
                stop_ev.wait(0.1)

            while not stop_ev.is_set() and proc.poll() is None:
                stop_ev.wait(0.25)
            return True
        except Exception:
            return False
        finally:
            with self._lock:
                if self._radio_proc is proc:
                    self._radio_proc = None
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()

    def _play_adhan_audio(self, stop_ev: threading.Event) -> bool:
        """Play the Adhan audio file via Windows MCI until finished or stopped."""
        if not self._adhan_audio_path.is_file():
            return False

        alias = f"prayer_adhan_{threading.get_ident()}_{int(time.monotonic() * 1000)}"
        path_str = str(self._adhan_audio_path.resolve())
        try:
            winmm = ctypes.windll.winmm
            buf = ctypes.create_unicode_buffer(128)
            if winmm.mciSendStringW(f'open "{path_str}" type mpegvideo alias {alias}', buf, 127, 0) != 0:
                return False
            try:
                if winmm.mciSendStringW(f"play {alias}", buf, 127, 0) != 0:
                    return False
                while not stop_ev.is_set():
                    if stop_ev.wait(0.25):
                        break
                    if winmm.mciSendStringW(f"status {alias} mode", buf, 127, 0) != 0:
                        break
                    if buf.value.strip().lower() != "playing":
                        break
                return True
            finally:
                winmm.mciSendStringW(f"stop {alias}", buf, 127, 0)
                winmm.mciSendStringW(f"close {alias}", buf, 127, 0)
        except Exception:
            return False

    def _beep_loop(self, mode: str, interval_sec: float, stop_ev: threading.Event) -> None:
        if mode == "adhan":
            if self._play_live_quran_radio(stop_ev):
                return
            if self._play_adhan_audio(stop_ev):
                return
        effective_interval = max(1.2, interval_sec * 0.55) if mode == "missed_iqama" else interval_sec
        while not stop_ev.is_set():
            self._play_pattern(mode, stop_ev)
            if stop_ev.wait(effective_interval):
                break
