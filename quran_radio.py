"""Live Riyadh Quran Radio streaming controller and prayer-alert coordinator."""

from __future__ import annotations

import json
import os
import queue
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

from platform_utils import IS_LINUX, IS_MACOS, IS_WINDOWS, get_resource_path, subprocess_extra_kwargs

RIYADH_QURAN_RADIO_URL = "https://stream.radiojar.com/0tpy1h0kxtzuv"
MAKKAH_QURAN_RADIO_URL = "https://stream.radiojar.com/4wqre23fytzuv"
RADIO_STATION_NAME = "Riyadh · Holy Quran Radio"


@dataclass(frozen=True)
class BroadcastStation:
    """Regional Holy Quran Radio station resolved from device location."""

    key: str
    name: str
    url: str
    supports_live_adhan: bool = False


@dataclass(frozen=True)
class _StationRule:
    key: str
    name: str
    url: str
    countries: frozenset[str]
    city_matches: frozenset[str]
    live_adhan_cities: frozenset[str]


_STATION_RULES: tuple[_StationRule, ...] = (
    _StationRule(
        key="makkah",
        name="Makkah · Holy Quran Radio",
        url=MAKKAH_QURAN_RADIO_URL,
        countries=frozenset(),
        city_matches=frozenset({"makkah", "mecca", "مكة", "jeddah", "جدة", "taif", "madinah", "medina", "المدينة"}),
        live_adhan_cities=frozenset({"makkah", "mecca", "مكة"}),
    ),
    _StationRule(
        key="riyadh",
        name="Riyadh · Holy Quran Radio",
        url=RIYADH_QURAN_RADIO_URL,
        countries=frozenset({"saudi arabia", "sa", "ksa", "السعودية", "المملكة العربية السعودية"}),
        city_matches=frozenset({"riyadh", "ar riyad", "الرياض", "diriyah", "al kharj"}),
        live_adhan_cities=frozenset({"riyadh", "ar riyad", "الرياض", "diriyah", "al kharj"}),
    ),
    _StationRule(
        key="cairo",
        name="Cairo · Holy Quran Radio",
        url="https://stream.radiojar.com/8s5u5tpdtwzuv",
        countries=frozenset({"egypt", "eg", "مصر"}),
        city_matches=frozenset({"cairo", "al qahirah", "giza", "القاهرة", "الجيزة", "helwan", "new cairo", "6th of october", "alexandria"}),
        live_adhan_cities=frozenset({"cairo", "al qahirah", "giza", "القاهرة", "الجيزة", "helwan", "new cairo", "6th of october"}),
    ),
    _StationRule(
        key="sharjah",
        name="Sharjah · Holy Quran Radio",
        url="https://l3.itworkscdn.net/smcquranlive/quranradiolive/icecast.audio",
        countries=frozenset({"united arab emirates", "uae", "ae", "الإمارات"}),
        city_matches=frozenset({"sharjah", "dubai", "abu dhabi", "ajman", "umm al quwain", "الشارقة", "دبي", "عجمان"}),
        live_adhan_cities=frozenset({"sharjah", "dubai", "ajman", "umm al quwain", "الشارقة", "دبي", "عجمان"}),
    ),
    _StationRule(
        key="algiers",
        name="Algiers · Holy Quran Radio",
        url="https://webradio1.tda.dz:8001/Coran_64K.mp3",
        countries=frozenset({"algeria", "dz", "الجزائر"}),
        city_matches=frozenset({"algiers", "alger", "الجزائر"}),
        live_adhan_cities=frozenset({"algiers", "alger", "الجزائر"}),
    ),
    _StationRule(
        key="islamabad",
        name="Islamabad · Soutul Quran Radio",
        url="https://whmsonic.radio.gov.pk:7002/stream?type=http&nocache=12",
        countries=frozenset({"pakistan", "pk"}),
        city_matches=frozenset({"islamabad", "rawalpindi", "lahore", "karachi"}),
        live_adhan_cities=frozenset({"islamabad", "rawalpindi"}),
    ),
    _StationRule(
        key="turkey",
        name="Turkey · Radyo Kuran",
        url="https://anadolu.liderhost.com.tr:8555/stream",
        countries=frozenset({"turkey", "türkiye", "turkiye", "tr"}),
        city_matches=frozenset({"istanbul", "ankara", "bursa", "izmir", "konya"}),
        live_adhan_cities=frozenset({"istanbul", "ankara", "bursa", "izmir"}),
    ),
)


def resolve_station_for_location(city: str, country: str = "") -> BroadcastStation:
    """Resolve the best live Quran Radio station & live-Adhan match for a city/country."""
    city_l = (city or "").strip().lower()
    country_l = (country or "").strip().lower()

    if city_l:
        for rule in _STATION_RULES:
            if city_l in rule.city_matches or city_l in rule.live_adhan_cities:
                return BroadcastStation(
                    key=rule.key,
                    name=rule.name,
                    url=rule.url,
                    supports_live_adhan=city_l in rule.live_adhan_cities,
                )

    if country_l:
        for rule in _STATION_RULES:
            if country_l in rule.countries:
                return BroadcastStation(
                    key=rule.key,
                    name=rule.name,
                    url=rule.url,
                    supports_live_adhan=bool(city_l and city_l in rule.live_adhan_cities),
                )

    return BroadcastStation(
        key="makkah",
        name="Makkah · Holy Quran Radio",
        url=MAKKAH_QURAN_RADIO_URL,
        supports_live_adhan=False,
    )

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
        "$sr = New-Object System.IO.StreamReader([Console]::OpenStandardInput()); "
        "$readTask = $sr.ReadLineAsync(); "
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
        "    $readTask = $sr.ReadLineAsync() "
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
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        **subprocess_extra_kwargs(),
    )


class _QueueStdout:
    """Line-iterable stdout adapter backed by a thread-safe queue."""

    def __init__(self, q: "queue.Queue[Optional[str]]") -> None:
        self._q = q

    def __iter__(self) -> "_QueueStdout":
        return self

    def __next__(self) -> str:
        item = self._q.get()
        if item is None:
            raise StopIteration
        return item

    def readline(self) -> str:
        item = self._q.get()
        if item is None:
            return ""
        return item


class _CommandStdin:
    """Line-buffered stdin adapter dispatching VOL:<n> and QUIT commands."""

    def __init__(
        self,
        on_volume: Callable[[int], None],
        on_quit: Callable[[], None],
    ) -> None:
        self._on_volume = on_volume
        self._on_quit = on_quit
        self._buf = ""
        self._closed = False
        self._lock = threading.Lock()

    def write(self, data: str) -> int:
        with self._lock:
            if self._closed:
                return 0
            self._buf += data
            while "\n" in self._buf:
                line, self._buf = self._buf.split("\n", 1)
                cmd = line.strip()
                if cmd == "QUIT":
                    self._on_quit()
                elif cmd.startswith("VOL:"):
                    try:
                        vol = max(0, min(100, int(cmd[4:])))
                    except ValueError:
                        vol = None
                    if vol is not None:
                        self._on_volume(vol)
        return len(data)

    def flush(self) -> None:
        pass

    def close(self) -> None:
        with self._lock:
            self._closed = True


class _ExternalStreamProc:
    """Duck-typed Popen-compatible stream host for Linux/macOS external players."""

    def __init__(self, stream_url: str, initial_volume: int) -> None:
        self._out_q: "queue.Queue[Optional[str]]" = queue.Queue()
        self._stop_ev = threading.Event()
        self._proc: Optional[subprocess.Popen[Any]] = None
        self._backend: str = ""
        self._tmpdir: Optional[str] = None
        self._sock_path: Optional[Path] = None
        self._closed_out = False
        self._lock = threading.Lock()

        self.stdin = _CommandStdin(self._set_volume, self.terminate)
        self.stdout = _QueueStdout(self._out_q)

        vol = max(0, min(100, int(initial_volume)))
        self._launch(stream_url, vol)

    def _emit(self, line: str) -> None:
        self._out_q.put(line)

    def _close_output(self) -> None:
        with self._lock:
            if not self._closed_out:
                self._closed_out = True
                self._out_q.put(None)

    def _launch(self, stream_url: str, vol: int) -> None:
        mpv = shutil.which("mpv")
        if mpv:
            self._backend = "mpv"
            self._tmpdir = tempfile.mkdtemp(prefix="mihrab_mpv_")
            self._sock_path = Path(self._tmpdir) / "mpv.sock"
            cmd = [
                mpv,
                "--no-video",
                "--no-terminal",
                "--really-quiet",
                f"--volume={vol}",
                f"--mute={'yes' if vol == 0 else 'no'}",
                f"--input-ipc-server={self._sock_path}",
                stream_url,
            ]
            self._proc = subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            threading.Thread(target=self._monitor_mpv, daemon=True).start()
            return

        cvlc = shutil.which("cvlc")
        if cvlc:
            self._backend = "cvlc"
            self._proc = subprocess.Popen(
                [cvlc, "--intf", "rc", "--no-video", "--quiet", stream_url],
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            self._set_volume(vol)
            threading.Thread(target=self._monitor_generic, daemon=True).start()
            return

        ffplay = shutil.which("ffplay")
        if ffplay:
            self._backend = "ffplay"
            self._proc = subprocess.Popen(
                [ffplay, "-nodisp", "-autoexit", "-loglevel", "error", "-volume", str(vol), stream_url],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            threading.Thread(target=self._monitor_generic, daemon=True).start()
            return

        gst = shutil.which("gst-play-1.0")
        if gst:
            self._backend = "gst"
            self._proc = subprocess.Popen(
                [gst, "--quiet", "--no-interactive", f"--volume={vol / 100.0:.2f}", stream_url],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            threading.Thread(target=self._monitor_generic, daemon=True).start()
            return

        self._emit("NO_PLAYER\n")
        self._close_output()

    def _mpv_ipc(self, payload: dict[str, Any]) -> Optional[dict[str, Any]]:
        if not self._sock_path or not self._sock_path.exists() or not hasattr(socket, "AF_UNIX"):
            return None
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
                sock.settimeout(1.0)
                sock.connect(str(self._sock_path))
                sock.sendall((json.dumps(payload) + "\n").encode("utf-8"))
                data = sock.recv(4096).decode("utf-8", errors="ignore").splitlines()
                if data:
                    return json.loads(data[0])
        except Exception:
            return None
        return None

    def _monitor_mpv(self) -> None:
        proc = self._proc
        if proc is None:
            self._close_output()
            return
        deadline = time.monotonic() + 12.0
        started = False
        try:
            while not self._stop_ev.is_set() and proc.poll() is None:
                if not started:
                    res = self._mpv_ipc({"command": ["get_property", "core-idle"]})
                    if res is not None and res.get("error") == "success" and res.get("data") is False:
                        started = True
                        self._emit("PLAYING\n")
                    elif time.monotonic() > deadline:
                        self._emit("TIMEOUT\n")
                        self.terminate()
                        return
                time.sleep(0.15)
            if not self._stop_ev.is_set():
                code = proc.poll()
                self._emit(f"ENDED:{code if code is not None else 1}\n")
        finally:
            self._cleanup_tmpdir()
            self._close_output()

    def _monitor_generic(self) -> None:
        proc = self._proc
        if proc is None:
            self._close_output()
            return
        try:
            if not self._stop_ev.wait(0.9) and proc.poll() is None:
                self._emit("PLAYING\n")
            while not self._stop_ev.is_set() and proc.poll() is None:
                self._stop_ev.wait(0.2)
            if not self._stop_ev.is_set():
                code = proc.poll()
                self._emit(f"ENDED:{code if code is not None else 1}\n")
        finally:
            self._close_output()

    def _set_volume(self, vol: int) -> None:
        if self._backend == "mpv":
            self._mpv_ipc({"command": ["set_property", "volume", vol]})
            self._mpv_ipc({"command": ["set_property", "mute", vol == 0]})
        elif self._backend == "cvlc" and self._proc is not None and self._proc.stdin is not None:
            try:
                vlc_vol = max(0, min(256, int(round(vol * 2.56))))
                self._proc.stdin.write(f"volume {vlc_vol}\n")
                self._proc.stdin.flush()
            except Exception:
                pass

    def _cleanup_tmpdir(self) -> None:
        if self._tmpdir:
            shutil.rmtree(self._tmpdir, ignore_errors=True)
            self._tmpdir = None

    def poll(self) -> Optional[int]:
        if self._proc is None:
            return 0
        return self._proc.poll()

    def wait(self, timeout: Optional[float] = None) -> int:
        if self._proc is None:
            return 0
        return self._proc.wait(timeout=timeout)

    def terminate(self) -> None:
        self._stop_ev.set()
        proc = self._proc
        if proc is not None and proc.poll() is None:
            if self._backend == "mpv":
                self._mpv_ipc({"command": ["quit"]})
            elif self._backend == "cvlc" and proc.stdin is not None:
                try:
                    proc.stdin.write("quit\n")
                    proc.stdin.flush()
                except Exception:
                    pass
            try:
                proc.terminate()
            except Exception:
                pass
        self._cleanup_tmpdir()
        self._close_output()

    def kill(self) -> None:
        self._stop_ev.set()
        proc = self._proc
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass
        self._cleanup_tmpdir()
        self._close_output()


def _build_stream_cmd(resolved_url: str, initial_volume: int) -> list[str]:
    """Build the command list for the current platform's primary stream backend."""
    vol = max(0, min(100, int(initial_volume)))
    if IS_WINDOWS:
        ps_script = _build_wmp_ps_script(resolved_url, vol)
        return [
            "powershell",
            "-NoProfile",
            "-WindowStyle",
            "Hidden",
            "-Command",
            ps_script,
        ]
    if IS_MACOS:
        helper = get_resource_path("assets", "mihrab-audio")
        if helper.is_file():
            return [str(helper), resolved_url, str(vol)]
    return ["mihrab-external-stream", resolved_url, str(vol)]


def launch_stream_backend(resolved_url: str, initial_volume: int = 100) -> Any:
    """Launch the native or external stream playback backend for the current OS."""
    vol = max(0, min(100, int(initial_volume)))
    if IS_WINDOWS:
        return _default_proc_factory(_build_stream_cmd(resolved_url, vol))

    if IS_MACOS:
        helper = get_resource_path("assets", "mihrab-audio")
        if helper.is_file():
            try:
                if not os.access(helper, os.X_OK):
                    helper.chmod(helper.stat().st_mode | 0o755)
            except OSError:
                pass
            return _default_proc_factory([str(helper), resolved_url, str(vol)])

    return _ExternalStreamProc(resolved_url, vol)


def _send_proc_cmd(proc: Optional[Any], line: str, close_stdin: bool = False) -> None:
    if proc is None or getattr(proc, "stdin", None) is None:
        return
    try:
        proc.stdin.write(line)
        proc.stdin.flush()
        if close_stdin:
            proc.stdin.close()
    except Exception:
        pass


def _terminate_proc(proc: Optional[Any], graceful_timeout: float = 1.5) -> None:
    if proc is None:
        return
    try:
        if proc.poll() is None:
            _send_proc_cmd(proc, "QUIT\n", close_stdin=True)
            try:
                proc.wait(timeout=graceful_timeout)
            except Exception:
                proc.terminate()
                try:
                    proc.wait(timeout=0.5)
                except Exception:
                    proc.kill()
        elif getattr(proc, "stdin", None) is not None:
            try:
                proc.stdin.close()
            except Exception:
                pass
    except Exception:
        pass


class QuranRadioPlayer:
    """Streams live Quran Radio in the background with live volume, mute, and auto-reconnect."""

    def __init__(
        self,
        stream_url: str = RIYADH_QURAN_RADIO_URL,
        volume: int = 75,
        muted: bool = False,
        on_state_change: Optional[Callable[[str, str], None]] = None,
        url_resolver: Optional[Callable[[str], str]] = None,
        proc_factory: Optional[Callable[[list[str]], Any]] = None,
        reconnect_delays: tuple[float, ...] = (2.0, 4.0, 8.0),
        station_name: str = RADIO_STATION_NAME,
    ) -> None:
        self._lock = threading.Lock()
        self._stream_url = stream_url
        self._station_name = station_name or RADIO_STATION_NAME
        self._volume = max(0, min(100, int(volume)))
        self._muted = bool(muted)
        self._on_state_change = on_state_change
        self._url_resolver = url_resolver or resolve_stream_url
        self._custom_proc_factory = proc_factory
        self._proc_factory = proc_factory or _default_proc_factory
        self._reconnect_delays = tuple(reconnect_delays)

        self._session_id = 0
        self._stop_event = threading.Event()
        self._proc: Optional[Any] = None
        self._thread: Optional[threading.Thread] = None
        self._state = RADIO_STATE_STOPPED
        self._detail = self._station_name

    @property
    def station_name(self) -> str:
        with self._lock:
            return self._station_name

    def set_station(self, stream_url: str, station_name: str) -> None:
        """Update target stream URL/name and smoothly switch if currently active."""
        restart_needed = False
        emit_pair: Optional[tuple[str, str]] = None
        new_name = station_name or RADIO_STATION_NAME
        with self._lock:
            url_changed = stream_url != self._stream_url
            name_changed = new_name != self._station_name
            if not url_changed and not name_changed:
                return
            self._stream_url = stream_url
            self._station_name = new_name
            if self._state in (
                RADIO_STATE_CONNECTING,
                RADIO_STATE_PLAYING,
                RADIO_STATE_RECONNECTING,
            ):
                restart_needed = url_changed
                if not url_changed and self._state == RADIO_STATE_PLAYING:
                    self._detail = new_name
                    emit_pair = (self._state, self._detail)
            else:
                self._detail = new_name
                emit_pair = (self._state, self._detail)
        if emit_pair is not None:
            self._emit_state(*emit_pair)
        if restart_needed:
            self.stop(wait=True)
            self.start()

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
            self._detail = f"Connecting to {self._station_name}…"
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
            if self._state != RADIO_STATE_STOPPED or self._detail != self._station_name:
                self._state = RADIO_STATE_STOPPED
                self._detail = self._station_name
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
                target_url = self._stream_url
                station_label = self._station_name

            try:
                resolved_url = self._url_resolver(target_url)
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

            proc: Optional[Any] = None
            try:
                if self._custom_proc_factory is not None:
                    proc = self._custom_proc_factory(_build_stream_cmd(resolved_url, init_vol))
                else:
                    proc = launch_stream_backend(resolved_url, init_vol)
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

            no_player = False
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
                                station_label,
                            ):
                                break
                            # Sync volume in case user dragged the slider while connecting
                            _send_proc_cmd(proc, f"VOL:{self.effective_volume}\n")
                        elif line == "NO_PLAYER":
                            no_player = True
                            break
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

            if no_player:
                err_msg = (
                    "Install mpv or ffmpeg to stream radio"
                    if IS_LINUX
                    else "No compatible audio player found"
                )
                self._set_state_for_session(session_id, RADIO_STATE_ERROR, err_msg)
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

    def on_alert_triggered(
        self,
        alert_kind: str,
        radio: QuranRadioPlayer,
        live_adhan_matches_city: bool = True,
    ) -> bool:
        """Handle a prayer alert; return True if BeepAlarmController should start."""
        if alert_kind == "adhan":
            if live_adhan_matches_city and radio.is_audible:
                # User is already listening live to this city's broadcast; do not launch a duplicate stream.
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
