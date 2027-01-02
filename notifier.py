"""Cross-platform notifications, Adhan playback, and repeating alert engine."""

from __future__ import annotations

import ctypes
import math
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import wave
from pathlib import Path
from typing import Any, Optional

try:
    import winsound
except ImportError:  # pragma: no cover - non-Windows platforms
    winsound = None  # type: ignore[assignment]

from platform_utils import (
    APP_NAME,
    IS_MACOS,
    IS_WINDOWS,
    get_resource_path,
    subprocess_extra_kwargs,
)
from quran_radio import (
    RIYADH_QURAN_RADIO_URL,
    _terminate_proc,
    launch_stream_backend,
    resolve_stream_url,
)

DEFAULT_ADHAN_AUDIO_PATH = get_resource_path("assets", "adhan.mp3")

CHIME_PATTERNS: dict[str, tuple[list[tuple[int, int]], float]] = {
    "iqama": ([(523, 220), (659, 320)], 0.08),
    "adhan": ([(440, 220), (587, 300)], 0.08),
}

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


def _applescript_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def _ensure_chime_wav(mode: str) -> Path:
    """Generate (and cache in temp) a gentle sine-wave WAV chime for POSIX playback."""
    key = mode if mode in CHIME_PATTERNS else "adhan"
    out_path = Path(tempfile.gettempdir()) / f"mihrab_chime_{key}.wav"
    if out_path.is_file() and out_path.stat().st_size > 44:
        return out_path

    notes, gap_sec = CHIME_PATTERNS[key]
    sample_rate = 44100
    amplitude = 9500
    fade_samples = int(sample_rate * 0.018)
    gap_samples = int(sample_rate * gap_sec)

    frames = bytearray()
    for idx, (freq, dur_ms) in enumerate(notes):
        n_samples = max(1, int(sample_rate * (dur_ms / 1000.0)))
        for i in range(n_samples):
            t = i / sample_rate
            env = math.exp(-3.5 * t)
            if i < fade_samples:
                env *= i / fade_samples
            elif i > n_samples - fade_samples:
                env *= max(0.0, (n_samples - i) / fade_samples)
            val = int(amplitude * env * math.sin(2.0 * math.pi * freq * t))
            frames.extend(struct.pack("<h", val))
        if idx < len(notes) - 1 and gap_samples > 0:
            frames.extend(b"\x00\x00" * gap_samples)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))
    return out_path


def _build_posix_file_cmd(path: Path, is_wav: bool) -> Optional[list[str]]:
    p = str(path)
    if IS_MACOS:
        afplay = shutil.which("afplay")
        return [afplay, p] if afplay else None

    if is_wav:
        candidates = [
            ("paplay", lambda b: [b, p]),
            ("pw-play", lambda b: [b, p]),
            ("aplay", lambda b: [b, "-q", p]),
            ("ffplay", lambda b: [b, "-nodisp", "-autoexit", "-loglevel", "quiet", p]),
            ("mpv", lambda b: [b, "--no-video", "--really-quiet", p]),
        ]
    else:
        candidates = [
            ("mpv", lambda b: [b, "--no-video", "--really-quiet", p]),
            ("ffplay", lambda b: [b, "-nodisp", "-autoexit", "-loglevel", "quiet", p]),
            ("cvlc", lambda b: [b, "--play-and-exit", "--intf", "dummy", "--quiet", p]),
            ("mpg123", lambda b: [b, "-q", p]),
            ("gst-play-1.0", lambda b: [b, "--quiet", "--no-interactive", p]),
            ("paplay", lambda b: [b, p]),
        ]

    for binary, builder in candidates:
        found = shutil.which(binary)
        if found:
            return builder(found)
    return None


def _play_posix_file(path: Path, stop_ev: threading.Event, is_wav: bool = False) -> bool:
    cmd = _build_posix_file_cmd(path, is_wav=is_wav)
    if cmd is None:
        return False
    proc: Optional[subprocess.Popen[bytes]] = None
    try:
        proc = subprocess.Popen(
            cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        while not stop_ev.is_set():
            if proc.poll() is not None:
                return True
            stop_ev.wait(0.1)
        return True
    except Exception:
        return False
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=1.0)
            except subprocess.TimeoutExpired:
                proc.kill()


def send_notification(title: str, message: str, urgent: bool = False) -> None:
    """Send a native desktop notification asynchronously on Windows, macOS, or Linux."""
    if IS_WINDOWS:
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
$notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("Mihrab")
$notifier.Show([Windows.UI.Notifications.ToastNotification]::new($xml))
"""
        cmd = ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script]
    elif IS_MACOS:
        safe_title = _applescript_escape(title)
        safe_msg = _applescript_escape(message)
        osa = f'display notification "{safe_msg}" with title "{safe_title}"'
        cmd = ["osascript", "-e", osa]
    else:
        notify_bin = shutil.which("notify-send")
        if not notify_bin:
            return
        urgency = "critical" if urgent else "normal"
        cmd = [notify_bin, "-a", APP_NAME, "-u", urgency, title, message]

    def _run() -> None:
        try:
            subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=8,
                check=False,
                **subprocess_extra_kwargs(),
            )
        except Exception:
            pass

    threading.Thread(target=_run, daemon=True).start()


send_windows_toast = send_notification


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
        self._radio_proc: Optional[Any] = None
        self._adhan_audio_path = adhan_audio_path or DEFAULT_ADHAN_AUDIO_PATH
        self._quran_radio_url = quran_radio_url

    @property
    def is_beeping(self) -> bool:
        return self._thread is not None and self._thread.is_alive() and not self._stop_event.is_set()

    def set_quran_radio_url(self, quran_radio_url: Optional[str]) -> None:
        """Update the live Quran Radio URL used when city Adhan matches the broadcast."""
        with self._lock:
            self._quran_radio_url = quran_radio_url

    def set_adhan_audio_path(self, audio_path: Optional[str | Path]) -> None:
        """Set a custom Adhan audio file path, or None/empty to restore the bundled default."""
        with self._lock:
            if audio_path:
                p = Path(audio_path)
                self._adhan_audio_path = p if p.is_file() else DEFAULT_ADHAN_AUDIO_PATH
            else:
                self._adhan_audio_path = DEFAULT_ADHAN_AUDIO_PATH

    def start(
        self,
        mode: str = "adhan",
        interval_sec: float = 3.0,
        use_live_radio_for_adhan: bool = True,
    ) -> None:
        """Start (or escalate) repeating alerts for `mode` ('adhan', 'iqama', 'missed_iqama')."""
        with self._lock:
            if self.is_beeping and self._active_mode == mode:
                return
            self.stop_locked()
            self._active_mode = mode
            self._stop_event = threading.Event()
            stop_ev = self._stop_event
            self._thread = threading.Thread(
                target=self._beep_loop,
                args=(mode, max(1.0, float(interval_sec)), stop_ev, bool(use_live_radio_for_adhan)),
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
        if IS_WINDOWS and winsound is not None:
            try:
                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass
        proc = self._radio_proc
        self._radio_proc = None
        if proc is not None and proc.poll() is None:
            _terminate_proc(proc, graceful_timeout=0.5)

    def _play_pattern(self, mode: str, stop_ev: threading.Event) -> None:
        """Play a single soft harmonic WAV chime (never harsh PC speaker beeps)."""
        if stop_ev.is_set():
            return
        try:
            wav_path = _ensure_chime_wav(mode)
        except Exception:
            return

        if IS_WINDOWS and winsound is not None:
            try:
                winsound.PlaySound(str(wav_path), winsound.SND_FILENAME | winsound.SND_ASYNC)
                stop_ev.wait(0.8)
                if stop_ev.is_set():
                    winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass
            return

        try:
            _play_posix_file(wav_path, stop_ev, is_wav=True)
        except Exception:
            pass

    def _play_live_quran_radio(self, stop_ev: threading.Event) -> bool:
        """Stream live regional Quran Radio until stopped."""
        with self._lock:
            radio_url = self._quran_radio_url
        if not radio_url:
            return False

        try:
            stream_url = resolve_stream_url(radio_url, timeout=8.0)
        except Exception:
            return False

        if stop_ev.is_set():
            return True

        proc: Optional[Any] = None
        try:
            proc = launch_stream_backend(stream_url, initial_volume=100)
            with self._lock:
                if stop_ev.is_set():
                    _terminate_proc(proc, graceful_timeout=0.5)
                    return True
                self._radio_proc = proc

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
                    if line in ("NO_PLAYER", "TIMEOUT", "STALLED") or line.startswith("ENDED:"):
                        return False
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
                _terminate_proc(proc, graceful_timeout=0.5)

    def _play_adhan_audio(self, stop_ev: threading.Event) -> bool:
        """Play the Adhan audio file until finished or stopped."""
        if not self._adhan_audio_path.is_file():
            return False

        if not IS_WINDOWS:
            return _play_posix_file(self._adhan_audio_path, stop_ev, is_wav=False)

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

    def _beep_loop(
        self,
        mode: str,
        interval_sec: float,
        stop_ev: threading.Event,
        use_live_radio_for_adhan: bool = True,
    ) -> None:
        """Play Adhan audio or a single gentle Iqama chime once — never repeating beeps."""
        del interval_sec  # Kept in signature for compatibility; repeating beeps removed.
        if mode == "adhan":
            if use_live_radio_for_adhan and self._play_live_quran_radio(stop_ev):
                return
            if self._play_adhan_audio(stop_ev):
                return
        # Single gentle chime once for Iqama (or fallback if Adhan audio unavailable)
        self._play_pattern(mode, stop_ev)
