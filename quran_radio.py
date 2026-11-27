"""Live Riyadh Quran Radio streaming controller and prayer-alert coordinator."""

from __future__ import annotations

import subprocess
import threading
import urllib.request
from typing import Callable, Optional

RIYADH_QURAN_RADIO_URL = "https://stream.radiojar.com/0tpy1h0kxtzuv"
RADIO_STATION_NAME = "Riyadh · Holy Quran Radio"

RADIO_STATE_STOPPED = "stopped"
RADIO_STATE_CONNECTING = "connecting"
RADIO_STATE_PLAYING = "playing"
RADIO_STATE_RECONNECTING = "reconnecting"
RADIO_STATE_ERROR = "error"

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)


def resolve_stream_url(url: str, timeout: float = 8.0) -> str:
    """Resolve HTTP redirects on the stream endpoint to obtain a playable media URL."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return str(resp.geturl())


def _build_wmp_ps_script(stream_url: str, initial_volume: int) -> str:
    """Build a hidden PowerShell WMPlayer.OCX host controlled via stdin commands."""
    safe_url = stream_url.replace("'", "''")
    vol = max(0, min(100, int(initial_volume)))
    return (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$w = New-Object -ComObject WMPlayer.OCX; "
        f"$v = {vol}; "
        "$w.settings.volume = $v; "
        "$w.settings.mute = ($v -eq 0); "
        f"$w.URL = '{safe_url}'; "
        "$w.controls.play(); "
        "$readTask = [Console]::In.ReadLineAsync(); "
        "$connectDeadline = [DateTime]::UtcNow.AddSeconds(12); "
        "$started = $false; "
        "$stallSince = $null; "
        "while ($true) { "
        "  [System.Windows.Forms.Application]::DoEvents(); "
        "  if ($readTask.IsCompleted) { "
        "    if ($readTask.IsFaulted) { break }; "
        "    $cmd = $readTask.Result; "
        "    if ($null -eq $cmd -or $cmd -eq 'QUIT') { break }; "
        "    if ($cmd.StartsWith('VOL:')) { "
        "      $parsed = 0; "
        "      if ([int]::TryParse($cmd.Substring(4), [ref]$parsed)) { "
        "        $v = [Math]::Max(0, [Math]::Min(100, $parsed)); "
        "        $w.settings.volume = $v; "
        "        $w.settings.mute = ($v -eq 0) "
        "      } "
        "    }; "
        "    $readTask = [Console]::In.ReadLineAsync() "
        "  }; "
        "  $ps = $w.playState; "
        "  if (-not $started) { "
        "    if ($ps -eq 3) { "
        "      $started = $true; "
        "      $stallSince = $null; "
        "      Write-Output 'PLAYING'; "
        "      [Console]::Out.Flush() "
        "    } elseif ([DateTime]::UtcNow -gt $connectDeadline) { "
        "      Write-Output 'TIMEOUT'; "
        "      [Console]::Out.Flush(); "
        "      break "
        "    } "
        "  } else { "
        "    if ($ps -eq 3) { "
        "      $stallSince = $null "
        "    } elseif ($ps -eq 6 -or $ps -eq 9) { "
        "      if ($null -eq $stallSince) { "
        "        $stallSince = [DateTime]::UtcNow "
        "      } elseif (([DateTime]::UtcNow - $stallSince).TotalSeconds -gt 15) { "
        "        Write-Output 'STALLED'; "
        "        [Console]::Out.Flush(); "
        "        break "
        "      } "
        "    } else { "
        "      Write-Output ('ENDED:' + $ps); "
        "      [Console]::Out.Flush(); "
        "      break "
        "    } "
        "  }; "
        "  Start-Sleep -Milliseconds 100 "
        "}; "
        "$w.controls.stop(); "
        "$w.close()"
    )


def _default_proc_factory(cmd: list[str]) -> subprocess.Popen[str]:
    return subprocess.Popen(
        cmd,
        creationflags=CREATE_NO_WINDOW,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )


def _send_proc_cmd(proc: Optional[subprocess.Popen[str]], line: str, close_stdin: bool = False) -> None:
    if proc is None or proc.stdin is None:
        return
    try:
        proc.stdin.write(line)
        proc.stdin.flush()
        if close_stdin:
            proc.stdin.close()
    except Exception:
        pass


def _terminate_proc(proc: Optional[subprocess.Popen[str]], graceful_timeout: float = 1.5) -> None:
    if proc is None:
        return
    try:
        if proc.poll() is None:
            _send_proc_cmd(proc, "QUIT\n", close_stdin=True)
            try:
                proc.wait(timeout=graceful_timeout)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    proc.kill()
        elif proc.stdin is not None:
            try:
                proc.stdin.close()
            except Exception:
                pass
    except Exception:
        pass


class QuranRadioPlayer:
    """Streams live Riyadh Quran Radio in the background with live volume, mute, and auto-reconnect."""

    def __init__(
        self,
        stream_url: str = RIYADH_QURAN_RADIO_URL,
        volume: int = 75,
        muted: bool = False,
        on_state_change: Optional[Callable[[str, str], None]] = None,
        url_resolver: Optional[Callable[[str], str]] = None,
        proc_factory: Optional[Callable[[list[str]], subprocess.Popen[str]]] = None,
        reconnect_delays: tuple[float, ...] = (2.0, 4.0, 8.0),
    ) -> None:
        self._lock = threading.Lock()
        self._stream_url = stream_url
        self._volume = max(0, min(100, int(volume)))
        self._muted = bool(muted)
        self._on_state_change = on_state_change
        self._url_resolver = url_resolver or resolve_stream_url
        self._proc_factory = proc_factory or _default_proc_factory
        self._reconnect_delays = tuple(reconnect_delays)

        self._session_id = 0
        self._stop_event = threading.Event()
        self._proc: Optional[subprocess.Popen[str]] = None
        self._thread: Optional[threading.Thread] = None
        self._state = RADIO_STATE_STOPPED
        self._detail = RADIO_STATION_NAME

    @property
    def state(self) -> str:
        with self._lock:
            return self._state

    @property
    def detail(self) -> str:
        with self._lock:
            return self._detail

    @property
    def volume(self) -> int:
        with self._lock:
            return self._volume

    @property
    def muted(self) -> bool:
        with self._lock:
            return self._muted

    @property
    def effective_volume(self) -> int:
        with self._lock:
            return 0 if self._muted else self._volume

    @property
    def is_active(self) -> bool:
        with self._lock:
            return self._state in (
                RADIO_STATE_CONNECTING,
                RADIO_STATE_PLAYING,
                RADIO_STATE_RECONNECTING,
            )

    @property
    def is_playing(self) -> bool:
        with self._lock:
            return self._state == RADIO_STATE_PLAYING

    @property
    def is_audible(self) -> bool:
        with self._lock:
            return self._state == RADIO_STATE_PLAYING and (0 if self._muted else self._volume) > 0

    def _emit_state(self, state: str, detail: str) -> None:
        cb = self._on_state_change
        if cb is not None:
            try:
                cb(state, detail)
            except Exception:
                pass

    def _set_state_for_session(self, session_id: int, state: str, detail: str) -> bool:
        changed = False
        with self._lock:
            if session_id != self._session_id:
                return False
            if self._state != state or self._detail != detail:
                self._state = state
                self._detail = detail
                changed = True
        if changed:
            self._emit_state(state, detail)
        return True

    def start(self) -> None:
        """Start streaming live Quran Radio in a background thread."""
        emit_pair: Optional[tuple[str, str]] = None
        with self._lock:
            if self._state in (
                RADIO_STATE_CONNECTING,
                RADIO_STATE_PLAYING,
                RADIO_STATE_RECONNECTING,
            ):
                return
            self._session_id += 1
            session_id = self._session_id
            self._stop_event = threading.Event()
            stop_ev = self._stop_event
            self._state = RADIO_STATE_CONNECTING
            self._detail = "Connecting to Riyadh broadcast…"
            emit_pair = (self._state, self._detail)
            thread = threading.Thread(
                target=self._stream_loop,
                args=(session_id, stop_ev),
                daemon=True,
            )
            self._thread = thread
        self._emit_state(*emit_pair)
        thread.start()

    def stop(self, wait: bool = False) -> None:
        """Stop streaming cleanly without blocking the UI thread unless wait=True."""
        emit_pair: Optional[tuple[str, str]] = None
        with self._lock:
            self._session_id += 1
            self._stop_event.set()
            proc = self._proc
            self._proc = None
            thread = self._thread
            self._thread = None
            if self._state != RADIO_STATE_STOPPED or self._detail != RADIO_STATION_NAME:
                self._state = RADIO_STATE_STOPPED
                self._detail = RADIO_STATION_NAME
                emit_pair = (self._state, self._detail)

        if emit_pair is not None:
            self._emit_state(*emit_pair)

        if proc is not None:
            if wait:
                _terminate_proc(proc, graceful_timeout=1.5)
            else:
                _send_proc_cmd(proc, "QUIT\n", close_stdin=True)
                threading.Thread(
                    target=_terminate_proc,
                    args=(proc, 0.6),
                    daemon=True,
                ).start()

        if wait and thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.5)

    def toggle(self) -> bool:
        """Toggle playback on or off; returns True if playback was started."""
        if self.is_active:
            self.stop(wait=False)
            return False
        self.start()
        return True

    def set_volume(self, volume: int, unmute_if_positive: bool = True) -> int:
        """Set playback volume (0..100) and update the active stream if running."""
        clamped = max(0, min(100, int(volume)))
        with self._lock:
            self._volume = clamped
            if unmute_if_positive and clamped > 0 and self._muted:
                self._muted = False
            eff = 0 if self._muted else self._volume
            proc = self._proc
        _send_proc_cmd(proc, f"VOL:{eff}\n")
        return clamped

    def set_muted(self, muted: bool) -> bool:
        """Mute or unmute playback while preserving the stored volume level."""
        with self._lock:
            self._muted = bool(muted)
            eff = 0 if self._muted else self._volume
            proc = self._proc
            state = self._muted
        _send_proc_cmd(proc, f"VOL:{eff}\n")
        return state

    def toggle_mute(self) -> bool:
        """Toggle mute state and return the new muted flag."""
        with self._lock:
            target = not self._muted
        return self.set_muted(target)

    def _stream_loop(self, session_id: int, stop_ev: threading.Event) -> None:
        ever_played = False
        retry_idx = 0

        while not stop_ev.is_set():
            with self._lock:
                if session_id != self._session_id:
                    return
                init_vol = 0 if self._muted else self._volume

            try:
                resolved_url = self._url_resolver(self._stream_url)
            except Exception:
                resolved_url = ""

            if stop_ev.is_set():
                return

            if not resolved_url:
                if not ever_played or retry_idx >= len(self._reconnect_delays):
                    self._set_state_for_session(
                        session_id,
                        RADIO_STATE_ERROR,
                        "Could not connect · click Play to retry",
                    )
                    return
                delay = self._reconnect_delays[retry_idx]
                retry_idx += 1
                if not self._set_state_for_session(
                    session_id,
                    RADIO_STATE_RECONNECTING,
                    "Reconnecting to stream…",
                ):
                    return
                if stop_ev.wait(delay):
                    return
                continue

            ps_script = _build_wmp_ps_script(resolved_url, init_vol)
            cmd = [
                "powershell",
                "-NoProfile",
                "-WindowStyle",
                "Hidden",
                "-Command",
                ps_script,
            ]

            proc: Optional[subprocess.Popen[str]] = None
            try:
                proc = self._proc_factory(cmd)
            except Exception:
                proc = None

            if proc is None:
                if not ever_played or retry_idx >= len(self._reconnect_delays):
                    self._set_state_for_session(
                        session_id,
                        RADIO_STATE_ERROR,
                        "Could not connect · click Play to retry",
                    )
                    return
                delay = self._reconnect_delays[retry_idx]
                retry_idx += 1
                if not self._set_state_for_session(
                    session_id,
                    RADIO_STATE_RECONNECTING,
                    "Reconnecting to stream…",
                ):
                    return
                if stop_ev.wait(delay):
                    return
                continue

            with self._lock:
                if stop_ev.is_set() or session_id != self._session_id:
                    should_abort = True
                else:
                    self._proc = proc
                    should_abort = False

            if should_abort:
                _terminate_proc(proc, graceful_timeout=0.5)
                return

            try:
                stdout = proc.stdout
                if stdout is not None:
                    for raw_line in stdout:
                        if stop_ev.is_set():
                            break
                        line = raw_line.strip()
                        if not line:
                            continue
                        if line == "PLAYING":
                            ever_played = True
                            retry_idx = 0
                            if not self._set_state_for_session(
                                session_id,
                                RADIO_STATE_PLAYING,
                                RADIO_STATION_NAME,
                            ):
                                break
                            # Sync volume in case user dragged the slider while connecting
                            _send_proc_cmd(proc, f"VOL:{self.effective_volume}\n")
                        elif line in ("TIMEOUT", "STALLED") or line.startswith("ENDED:"):
                            break
            except Exception:
                pass
            finally:
                with self._lock:
                    if self._proc is proc:
                        self._proc = None
                _terminate_proc(proc, graceful_timeout=0.5)

            if stop_ev.is_set():
                return
            with self._lock:
                if session_id != self._session_id:
                    return

            if ever_played and retry_idx < len(self._reconnect_delays):
                delay = self._reconnect_delays[retry_idx]
                retry_idx += 1
                if not self._set_state_for_session(
                    session_id,
                    RADIO_STATE_RECONNECTING,
                    "Reconnecting to stream…",
                ):
                    return
                if stop_ev.wait(delay):
                    return
                continue

            self._set_state_for_session(
                session_id,
                RADIO_STATE_ERROR,
                "Could not connect · click Play to retry",
            )
            return


class RadioAlertCoordinator:
    """Coordinates live Quran Radio playback with Adhan, Iqama, and Missed-Iqama alerts."""

    def __init__(self) -> None:
        self.paused_for_alert: bool = False
        self.adhan_reused_radio: bool = False

    def on_alert_triggered(self, alert_kind: str, radio: QuranRadioPlayer) -> bool:
        """Handle a prayer alert; return True if BeepAlarmController should start."""
        if alert_kind == "adhan":
            if radio.is_audible:
                # User is already listening live; do not launch a duplicate stream.
                self.adhan_reused_radio = True
                return False
            self.adhan_reused_radio = False
            if radio.is_active:
                self.paused_for_alert = True
                radio.stop(wait=False)
            return True

        # Iqama or Missed Iqama needs the chime without radio audio competing.
        self.adhan_reused_radio = False
        if radio.is_active:
            self.paused_for_alert = True
            radio.stop(wait=False)
        return True

    def on_alert_cleared(self, radio: QuranRadioPlayer) -> bool:
        """Clear alert state and auto-resume radio if paused for the alert."""
        self.adhan_reused_radio = False
        if self.paused_for_alert:
            self.paused_for_alert = False
            radio.start()
            return True
        return False

    def on_manual_radio_play(
        self,
        active_alert_kind: Optional[str],
        stop_beeper_cb: Callable[[], None],
    ) -> None:
        """Handle manual Play while an alert may be active."""
        self.paused_for_alert = False
        if active_alert_kind == "adhan":
            stop_beeper_cb()
            self.adhan_reused_radio = True

    def on_manual_radio_stop(self) -> None:
        """Clear coordinator pause flags when the user explicitly stops the radio."""
        self.paused_for_alert = False
        self.adhan_reused_radio = False
