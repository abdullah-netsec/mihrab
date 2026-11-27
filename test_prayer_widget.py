"""Unit tests for prayer time accuracy and Adhan/Iqama/Missed-Iqama alert state."""

from __future__ import annotations

import datetime as dt
import io
import json
import queue
import tempfile
import threading
import time
import tkinter as tk
import unittest
import wave
from contextlib import redirect_stdout
from pathlib import Path

from alert_state import AlertStateManager
from main import DEFAULT_CONFIG, main as app_main, run_smoke_test
from notifier import _ensure_chime_wav
from platform_utils import (
    APP_NAME,
    APP_VERSION,
    IS_WINDOWS,
    get_data_dir,
    get_resource_path,
    startup_label,
    subprocess_creationflags,
)
from prayer_times import (
    PRAYER_NAMES,
    DayPrayerSchedule,
    PrayerScheduleManager,
    calculate_astronomical_times,
    recommended_method_for_country,
)
from quran_radio import (
    RADIO_STATE_CONNECTING,
    RADIO_STATE_ERROR,
    RADIO_STATE_PLAYING,
    RADIO_STATE_RECONNECTING,
    RADIO_STATE_STOPPED,
    QuranRadioPlayer,
    RadioAlertCoordinator,
    resolve_station_for_location,
)
from ui_theme import (
    DEFAULT_THEME,
    THEME_ORDER,
    THEMES,
    CalmSlider,
    hex_to_colorref,
    next_theme_key,
    wcag_contrast_ratio,
)
from ui_widget import compute_interval_progress


class TestPrayerTimes(unittest.TestCase):
    def test_astronomical_order_and_hanafi(self) -> None:
        d = dt.date(2026, 11, 27)
        tz = dt.timezone(dt.timedelta(hours=3))
        std = calculate_astronomical_times(
            d, lat=24.7136, lon=46.6753, tz_offset_hours=3.0, method_key="umm_al_qura", asr_madhhab="standard", tz=tz
        )
        hanafi = calculate_astronomical_times(
            d, lat=24.7136, lon=46.6753, tz_offset_hours=3.0, method_key="umm_al_qura", asr_madhhab="hanafi", tz=tz
        )

        self.assertLess(std["Fajr"], std["Sunrise"])
        self.assertLess(std["Sunrise"], std["Dhuhr"])
        self.assertLess(std["Dhuhr"], std["Asr"])
        self.assertLess(std["Asr"], std["Maghrib"])
        self.assertLess(std["Maghrib"], std["Isha"])
        # Umm al-Qura Isha is 90 minutes after Maghrib
        self.assertEqual((std["Isha"] - std["Maghrib"]).total_seconds(), 90 * 60)
        # Hanafi Asr is later than Standard Asr
        self.assertGreater(hanafi["Asr"], std["Asr"])

    def test_schedule_manager_iqama_and_offsets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mgr = PrayerScheduleManager(Path(tmp) / "cache.json")
            cfg = {
                "lat": 24.7136,
                "lon": 46.6753,
                "method": "umm_al_qura",
                "madhhab": "standard",
                "use_aladhan_api": False,
                "iqama_minutes": {"Fajr": 25, "Dhuhr": 15, "Asr": 15, "Maghrib": 5, "Isha": 15},
                "adjustments": {"Fajr": 2, "Sunrise": 0, "Dhuhr": -1, "Asr": 0, "Maghrib": 0, "Isha": 0},
            }
            sched = mgr.get_schedule(dt.date(2026, 11, 27), cfg)
            self.assertEqual((sched.iqama["Fajr"] - sched.adhan["Fajr"]).total_seconds(), 25 * 60)
            self.assertEqual((sched.iqama["Maghrib"] - sched.adhan["Maghrib"]).total_seconds(), 5 * 60)


class TestAlertStateMachine(unittest.TestCase):
    def _make_schedule(self, d: dt.date) -> DayPrayerSchedule:
        tz = dt.timezone(dt.timedelta(hours=3))
        adhan = {
            "Fajr": dt.datetime(d.year, d.month, d.day, 5, 0, tzinfo=tz),
            "Sunrise": dt.datetime(d.year, d.month, d.day, 6, 20, tzinfo=tz),
            "Dhuhr": dt.datetime(d.year, d.month, d.day, 12, 0, tzinfo=tz),
            "Asr": dt.datetime(d.year, d.month, d.day, 15, 0, tzinfo=tz),
            "Maghrib": dt.datetime(d.year, d.month, d.day, 17, 15, tzinfo=tz),
            "Isha": dt.datetime(d.year, d.month, d.day, 18, 45, tzinfo=tz),
        }
        iqama = {name: adhan[name] + dt.timedelta(minutes=15) for name in PRAYER_NAMES}
        return DayPrayerSchedule(date=d, adhan=adhan, iqama=iqama)

    def test_adhan_iqama_and_missed_iqama_flow(self) -> None:
        d = dt.date(2026, 11, 27)
        tz = dt.timezone(dt.timedelta(hours=3))
        sched = self._make_schedule(d)

        with tempfile.TemporaryDirectory() as tmp:
            sm = AlertStateManager(Path(tmp) / "state.json")
            sm.mark_expired_past_prayers_on_boot(sched, dt.datetime(2026, 11, 27, 12, 1, tzinfo=tz), grace_minutes=5)

            # At 12:01 -> Dhuhr Adhan triggers
            active, newly = sm.evaluate(sched, dt.datetime(2026, 11, 27, 12, 1, tzinfo=tz), grace_minutes=5)
            self.assertIsNotNone(active)
            assert active is not None
            self.assertEqual((active.prayer, active.kind), ("Dhuhr", "adhan"))
            self.assertEqual(len(newly), 1)

            # User checks in for Adhan -> active clears
            sm.check_in("Dhuhr", "adhan")
            active, newly = sm.evaluate(sched, dt.datetime(2026, 11, 27, 12, 5, tzinfo=tz), grace_minutes=5)
            self.assertIsNone(active)

            # At 12:15 -> Dhuhr Iqama triggers
            active, newly = sm.evaluate(sched, dt.datetime(2026, 11, 27, 12, 15, tzinfo=tz), grace_minutes=5)
            self.assertIsNotNone(active)
            assert active is not None
            self.assertEqual((active.prayer, active.kind), ("Dhuhr", "iqama"))
            self.assertEqual(len(newly), 1)

            # User does NOT check in for Iqama -> at 12:21 (past 5 min grace), Missed Iqama triggers
            active, newly = sm.evaluate(sched, dt.datetime(2026, 11, 27, 12, 21, tzinfo=tz), grace_minutes=5)
            self.assertIsNotNone(active)
            assert active is not None
            self.assertEqual((active.prayer, active.kind), ("Dhuhr", "missed_iqama"))
            self.assertEqual(sm.get_prayer_status_label("Dhuhr"), "MISSED!")

            # Acknowledge missed Iqama -> clears active alert
            sm.check_in("Dhuhr", "missed_iqama")
            active, _ = sm.evaluate(sched, dt.datetime(2026, 11, 27, 12, 22, tzinfo=tz), grace_minutes=5)
            self.assertIsNone(active)
            self.assertEqual(sm.get_prayer_status_label("Dhuhr"), "Missed (Ack)")

    def test_boot_expiration_skips_old_prayers(self) -> None:
        d = dt.date(2026, 11, 27)
        tz = dt.timezone(dt.timedelta(hours=3))
        sched = self._make_schedule(d)

        with tempfile.TemporaryDirectory() as tmp:
            sm = AlertStateManager(Path(tmp) / "state.json")
            boot_now = dt.datetime(2026, 11, 27, 19, 40, tzinfo=tz)
            sm.mark_expired_past_prayers_on_boot(sched, boot_now, grace_minutes=5)
            active, newly = sm.evaluate(sched, boot_now, grace_minutes=5)
            self.assertIsNone(active)
            self.assertEqual(newly, [])
            self.assertEqual(sm.get_prayer_status_label("Fajr"), "Passed")

    def test_premature_checkin_ignored_and_boot_expired_sanitized(self) -> None:
        d = dt.date(2026, 11, 27)
        tz = dt.timezone(dt.timedelta(hours=3))
        sched = self._make_schedule(d)

        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "state.json"
            sm = AlertStateManager(state_path)
            sm.ensure_date(d)
            # Untriggered prayer cannot be checked in prematurely
            self.assertFalse(sm.check_in("Fajr", "adhan"))
            self.assertFalse(sm.check_in("Fajr", "iqama"))
            self.assertFalse(sm.check_in("Fajr", "missed_iqama"))
            self.assertEqual(sm.get_prayer_status_label("Fajr"), "Upcoming")

            # Stale manually-checked state on expired_on_boot prayer is sanitized on load
            sm.mark_expired_past_prayers_on_boot(sched, dt.datetime(2026, 11, 27, 19, 40, tzinfo=tz), grace_minutes=5)
            raw = json.loads(state_path.read_text(encoding="utf-8"))
            raw["prayers"]["Fajr"]["adhan_checked_in"] = True
            raw["prayers"]["Fajr"]["iqama_checked_in"] = True
            raw["prayers"]["Fajr"]["missed_iqama_ack"] = True
            state_path.write_text(json.dumps(raw, indent=2), encoding="utf-8")

            reloaded = AlertStateManager(state_path)
            self.assertEqual(reloaded.get_prayer_status_label("Fajr"), "Passed")
            self.assertFalse(reloaded.prayers["Fajr"]["iqama_checked_in"])
            self.assertFalse(reloaded.prayers["Fajr"]["missed_iqama_ack"])


class TestThemeAndProgress(unittest.TestCase):
    def test_themes_complete_and_wcag_aa_contrast(self) -> None:
        required_keys = set(THEMES[DEFAULT_THEME].keys())
        self.assertEqual(set(THEME_ORDER), set(THEMES.keys()))
        for name, theme in THEMES.items():
            self.assertEqual(set(theme.keys()), required_keys, f"Missing keys in {name}")
            for fg_key in (
                "fg_primary",
                "fg_secondary",
                "fg_muted",
                "accent_primary",
                "accent_warm",
                "accent_gentle_rose",
            ):
                ratio = wcag_contrast_ratio(theme[fg_key], theme["bg_surface"])
                self.assertGreaterEqual(ratio, 4.5, f"{name}.{fg_key} on bg_surface={ratio:.2f}")
            self.assertGreaterEqual(
                wcag_contrast_ratio(theme["btn_primary_fg"], theme["btn_primary_bg"]),
                4.5,
                f"{name} primary button contrast",
            )
            for bg_key, acc_key in (
                ("alert_adhan_bg", "alert_adhan_accent"),
                ("alert_iqama_bg", "alert_iqama_accent"),
                ("alert_missed_bg", "alert_missed_accent"),
            ):
                self.assertGreaterEqual(wcag_contrast_ratio(theme["fg_primary"], theme[bg_key]), 4.5)
                self.assertGreaterEqual(wcag_contrast_ratio(theme[acc_key], theme[bg_key]), 4.5)

        self.assertEqual(next_theme_key("misty_sage"), "warm_linen")
        self.assertEqual(next_theme_key("warm_linen"), "twilight_mist")
        self.assertEqual(next_theme_key("twilight_mist"), "misty_sage")
        self.assertEqual(hex_to_colorref("#181F1D"), 0x001D1F18)

    def test_compute_interval_progress_bounds(self) -> None:
        d = dt.date(2026, 11, 27)
        tz = dt.timezone(dt.timedelta(hours=3))
        adhan = {
            "Fajr": dt.datetime(d.year, d.month, d.day, 5, 0, tzinfo=tz),
            "Sunrise": dt.datetime(d.year, d.month, d.day, 6, 20, tzinfo=tz),
            "Dhuhr": dt.datetime(d.year, d.month, d.day, 12, 0, tzinfo=tz),
            "Asr": dt.datetime(d.year, d.month, d.day, 15, 0, tzinfo=tz),
            "Maghrib": dt.datetime(d.year, d.month, d.day, 17, 15, tzinfo=tz),
            "Isha": dt.datetime(d.year, d.month, d.day, 18, 45, tzinfo=tz),
        }
        iqama = {name: adhan[name] + dt.timedelta(minutes=20) for name in PRAYER_NAMES}
        sched = DayPrayerSchedule(date=d, adhan=adhan, iqama=iqama)

        # Pre-Fajr (2:30 AM -> halfway between 00:00 and 05:00)
        p_pre = compute_interval_progress(
            sched, dt.datetime(2026, 11, 27, 2, 30, tzinfo=tz), ("Fajr", "Adhan", adhan["Fajr"])
        )
        self.assertAlmostEqual(p_pre, 0.5, places=3)

        # Halfway through Dhuhr Iqama (12:10 between 12:00 and 12:20)
        p_iq = compute_interval_progress(
            sched, dt.datetime(2026, 11, 27, 12, 10, tzinfo=tz), ("Dhuhr", "Iqama", iqama["Dhuhr"])
        )
        self.assertAlmostEqual(p_iq, 0.5, places=3)

        # Between Sunrise (6:20) and Dhuhr Adhan (12:00)
        p_mid = compute_interval_progress(
            sched, dt.datetime(2026, 11, 27, 9, 10, tzinfo=tz), ("Dhuhr", "Adhan", adhan["Dhuhr"])
        )
        self.assertGreater(p_mid, 0.4)
        self.assertLess(p_mid, 0.6)

        # Post-Isha counting down to tomorrow's Fajr Adhan
        tomorrow_fajr = dt.datetime(2026, 11, 28, 5, 5, tzinfo=tz)
        p_overnight = compute_interval_progress(
            sched,
            dt.datetime(2026, 11, 27, 21, 0, tzinfo=tz),
            ("Fajr", "Adhan", tomorrow_fajr),
        )
        self.assertGreater(p_overnight, 0.1)
        self.assertLess(p_overnight, 0.4)

        # Post-Isha (next_event is None) -> 1.0
        self.assertEqual(
            compute_interval_progress(sched, dt.datetime(2026, 11, 27, 20, 0, tzinfo=tz), None),
            1.0,
        )


class _FakeStdin:
    def __init__(self, on_quit) -> None:
        self.commands: list[str] = []
        self._buf = ""
        self._on_quit = on_quit
        self.closed = False

    def write(self, data: str) -> int:
        if self.closed:
            raise ValueError("I/O operation on closed file")
        self._buf += data
        while "\n" in self._buf:
            line, self._buf = self._buf.split("\n", 1)
            self.commands.append(line)
            if line == "QUIT":
                self._on_quit()
        return len(data)

    def flush(self) -> None:
        pass

    def close(self) -> None:
        self.closed = True


class _FakeStdout:
    def __init__(self, q: "queue.Queue[str | None]") -> None:
        self._q = q

    def __iter__(self):
        return self

    def __next__(self) -> str:
        item = self._q.get()
        if item is None:
            raise StopIteration
        return item


class _FakePopen:
    def __init__(self) -> None:
        self._out_q: "queue.Queue[str | None]" = queue.Queue()
        self._done = threading.Event()
        self.stdin = _FakeStdin(self.finish)
        self.stdout = _FakeStdout(self._out_q)

    def emit(self, line: str) -> None:
        self._out_q.put(line)

    def finish(self) -> None:
        if not self._done.is_set():
            self._done.set()
            self._out_q.put(None)

    def poll(self):
        return 0 if self._done.is_set() else None

    def wait(self, timeout=None) -> int:
        if not self._done.wait(timeout=timeout):
            raise TimeoutError("Timed out waiting for fake process")
        return 0

    def terminate(self) -> None:
        self.finish()

    def kill(self) -> None:
        self.finish()


def _wait_until(predicate, timeout: float = 2.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


class TestQuranRadioPlayer(unittest.TestCase):
    def test_volume_clamping_and_mute_state(self) -> None:
        player = QuranRadioPlayer(volume=120, muted=False)
        self.assertEqual(player.volume, 100)
        self.assertEqual(player.effective_volume, 100)

        self.assertEqual(player.set_volume(-5), 0)
        self.assertEqual(player.volume, 0)
        self.assertEqual(player.effective_volume, 0)

        self.assertEqual(player.set_volume(65), 65)
        self.assertTrue(player.set_muted(True))
        self.assertEqual(player.volume, 65)
        self.assertEqual(player.effective_volume, 0)

        # Raising volume above 0 unmutes automatically when unmute_if_positive=True
        self.assertEqual(player.set_volume(80), 80)
        self.assertFalse(player.muted)
        self.assertEqual(player.effective_volume, 80)

    def test_lifecycle_volume_mute_and_stop(self) -> None:
        procs: list[_FakePopen] = []
        states: list[str] = []

        def factory(_cmd):
            p = _FakePopen()
            procs.append(p)
            p.emit("PLAYING\n")
            return p

        player = QuranRadioPlayer(
            volume=70,
            on_state_change=lambda st, _d: states.append(st),
            url_resolver=lambda u: u,
            proc_factory=factory,
        )
        player.start()
        self.assertTrue(_wait_until(lambda: player.state == RADIO_STATE_PLAYING))
        self.assertTrue(player.is_active)
        self.assertTrue(player.is_audible)

        player.set_volume(40)
        self.assertIn("VOL:40", procs[0].stdin.commands)

        self.assertTrue(player.toggle_mute())
        self.assertIn("VOL:0", procs[0].stdin.commands)
        self.assertFalse(player.is_audible)

        self.assertFalse(player.toggle_mute())
        self.assertEqual(procs[0].stdin.commands[-1], "VOL:40")

        player.stop(wait=True)
        self.assertEqual(player.state, RADIO_STATE_STOPPED)
        self.assertIn("QUIT", procs[0].stdin.commands)
        self.assertIn(RADIO_STATE_CONNECTING, states)
        self.assertIn(RADIO_STATE_PLAYING, states)

    def test_mid_stream_drop_reconnects_with_fresh_url(self) -> None:
        resolved_calls: list[int] = []
        procs: list[_FakePopen] = []
        states: list[str] = []

        def resolver(_u):
            resolved_calls.append(1)
            return f"http://stream.local/session/{len(resolved_calls)}"

        def factory(_cmd):
            p = _FakePopen()
            procs.append(p)
            if len(procs) == 1:
                p.emit("PLAYING\n")
                p.emit("ENDED:1\n")
            else:
                p.emit("PLAYING\n")
            return p

        player = QuranRadioPlayer(
            on_state_change=lambda st, _d: states.append(st),
            url_resolver=resolver,
            proc_factory=factory,
            reconnect_delays=(0.02, 0.02),
        )
        try:
            player.start()
            self.assertTrue(_wait_until(lambda: len(procs) >= 2 and player.state == RADIO_STATE_PLAYING))
            self.assertGreaterEqual(len(resolved_calls), 2)
            self.assertIn(RADIO_STATE_RECONNECTING, states)
        finally:
            player.stop(wait=True)

    def test_url_resolver_failure_sets_error_state(self) -> None:
        def failing_resolver(_u):
            raise OSError("network unreachable")

        player = QuranRadioPlayer(url_resolver=failing_resolver)
        player.start()
        self.assertTrue(_wait_until(lambda: player.state == RADIO_STATE_ERROR))
        self.assertFalse(player.is_active)

    def test_rapid_restart_ignores_stale_session(self) -> None:
        procs: list[_FakePopen] = []
        resolve_gate = threading.Event()
        calls = 0

        def resolver(_u):
            nonlocal calls
            calls += 1
            if calls == 1:
                resolve_gate.wait(timeout=1.0)
            return f"http://stream.local/{calls}"

        def factory(_cmd):
            p = _FakePopen()
            procs.append(p)
            p.emit("PLAYING\n")
            return p

        player = QuranRadioPlayer(url_resolver=resolver, proc_factory=factory)
        try:
            player.start()
            player.stop(wait=False)
            player.start()
            self.assertTrue(_wait_until(lambda: player.state == RADIO_STATE_PLAYING))
            resolve_gate.set()
            time.sleep(0.05)
            self.assertEqual(player.state, RADIO_STATE_PLAYING)
            self.assertEqual(len(procs), 1)
        finally:
            resolve_gate.set()
            player.stop(wait=True)

    def test_set_station_updates_name_and_url(self) -> None:
        player = QuranRadioPlayer()
        player.set_station("https://stream.radiojar.com/8s5u5tpdtwzuv", "Cairo · Holy Quran Radio")
        self.assertEqual(player.station_name, "Cairo · Holy Quran Radio")
        self.assertEqual(player.detail, "Cairo · Holy Quran Radio")

    def test_location_broadcast_and_method_resolution(self) -> None:
        riyadh = resolve_station_for_location("Riyadh", "Saudi Arabia")
        self.assertEqual(riyadh.key, "riyadh")
        self.assertTrue(riyadh.supports_live_adhan)

        makkah = resolve_station_for_location("Makkah", "Saudi Arabia")
        self.assertEqual(makkah.key, "makkah")
        self.assertTrue(makkah.supports_live_adhan)

        jeddah = resolve_station_for_location("Jeddah", "Saudi Arabia")
        self.assertEqual(jeddah.key, "makkah")
        self.assertFalse(jeddah.supports_live_adhan)

        cairo = resolve_station_for_location("Cairo", "Egypt")
        self.assertEqual(cairo.key, "cairo")
        self.assertTrue(cairo.supports_live_adhan)

        dubai = resolve_station_for_location("Dubai", "United Arab Emirates")
        self.assertEqual(dubai.key, "sharjah")
        self.assertTrue(dubai.supports_live_adhan)

        london = resolve_station_for_location("London", "United Kingdom")
        self.assertEqual(london.key, "makkah")
        self.assertFalse(london.supports_live_adhan)

        self.assertEqual(recommended_method_for_country("Saudi Arabia"), "umm_al_qura")
        self.assertEqual(recommended_method_for_country("Egypt"), "egyptian")
        self.assertEqual(recommended_method_for_country("United Arab Emirates"), "dubai")
        self.assertEqual(recommended_method_for_country("United States"), "isna")
        self.assertEqual(recommended_method_for_country("Turkey"), "turkey")
        self.assertEqual(recommended_method_for_country("Pakistan"), "karachi")
        self.assertEqual(recommended_method_for_country("United Kingdom"), "mwl")


class TestRadioAlertCoordinator(unittest.TestCase):
    def _make_playing_radio(self, muted: bool = False) -> QuranRadioPlayer:
        def factory(_cmd):
            p = _FakePopen()
            p.emit("PLAYING\n")
            return p

        radio = QuranRadioPlayer(
            volume=75,
            muted=muted,
            url_resolver=lambda u: u,
            proc_factory=factory,
        )
        radio.start()
        self.assertTrue(_wait_until(lambda: radio.state == RADIO_STATE_PLAYING))
        return radio

    def test_adhan_reuses_audible_radio(self) -> None:
        radio = self._make_playing_radio(muted=False)
        coord = RadioAlertCoordinator()
        try:
            should_beep = coord.on_alert_triggered("adhan", radio)
            self.assertFalse(should_beep)
            self.assertTrue(coord.adhan_reused_radio)
            self.assertFalse(coord.paused_for_alert)
            self.assertTrue(radio.is_active)

            resumed = coord.on_alert_cleared(radio)
            self.assertFalse(resumed)
            self.assertTrue(radio.is_active)
        finally:
            radio.stop(wait=True)

    def test_adhan_pauses_muted_radio_and_resumes(self) -> None:
        radio = self._make_playing_radio(muted=True)
        coord = RadioAlertCoordinator()
        try:
            should_beep = coord.on_alert_triggered("adhan", radio)
            self.assertTrue(should_beep)
            self.assertTrue(coord.paused_for_alert)
            self.assertEqual(radio.state, RADIO_STATE_STOPPED)

            resumed = coord.on_alert_cleared(radio)
            self.assertTrue(resumed)
            self.assertTrue(_wait_until(lambda: radio.state == RADIO_STATE_PLAYING))
        finally:
            radio.stop(wait=True)

    def test_iqama_escalation_pauses_and_resumes(self) -> None:
        radio = self._make_playing_radio(muted=False)
        coord = RadioAlertCoordinator()
        try:
            self.assertTrue(coord.on_alert_triggered("iqama", radio))
            self.assertTrue(coord.paused_for_alert)
            self.assertEqual(radio.state, RADIO_STATE_STOPPED)

            # Escalation to missed_iqama must keep paused_for_alert set
            self.assertTrue(coord.on_alert_triggered("missed_iqama", radio))
            self.assertTrue(coord.paused_for_alert)

            self.assertTrue(coord.on_alert_cleared(radio))
            self.assertFalse(coord.paused_for_alert)
            self.assertTrue(_wait_until(lambda: radio.state == RADIO_STATE_PLAYING))
        finally:
            radio.stop(wait=True)

    def test_manual_play_during_adhan_stops_beeper(self) -> None:
        coord = RadioAlertCoordinator()
        coord.paused_for_alert = True
        stopped = []
        coord.on_manual_radio_play("adhan", lambda: stopped.append(True))
        self.assertEqual(stopped, [True])
        self.assertFalse(coord.paused_for_alert)
        self.assertTrue(coord.adhan_reused_radio)

    def test_adhan_non_local_broadcast_pauses_and_resumes(self) -> None:
        radio = self._make_playing_radio(muted=False)
        coord = RadioAlertCoordinator()
        try:
            should_beep = coord.on_alert_triggered("adhan", radio, live_adhan_matches_city=False)
            self.assertTrue(should_beep)
            self.assertFalse(coord.adhan_reused_radio)
            self.assertTrue(coord.paused_for_alert)
            self.assertEqual(radio.state, RADIO_STATE_STOPPED)

            self.assertTrue(coord.on_alert_cleared(radio))
            self.assertTrue(_wait_until(lambda: radio.state == RADIO_STATE_PLAYING))
        finally:
            radio.stop(wait=True)


class TestConfigAndSlider(unittest.TestCase):
    def test_default_config_has_radio_defaults(self) -> None:
        self.assertIn("radio_volume", DEFAULT_CONFIG)
        self.assertIn("radio_muted", DEFAULT_CONFIG)
        self.assertIsInstance(DEFAULT_CONFIG["radio_volume"], int)
        self.assertGreaterEqual(DEFAULT_CONFIG["radio_volume"], 0)
        self.assertLessEqual(DEFAULT_CONFIG["radio_volume"], 100)
        self.assertIs(DEFAULT_CONFIG["radio_muted"], False)

    def test_calm_slider_pixel_mapping_and_clamping(self) -> None:
        try:
            root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk display unavailable: {exc}")
            return
        root.withdraw()
        try:
            slider = CalmSlider(root, value=75, thumb_radius=6)
            pad = 7
            width = 114  # span = 114 - 14 = 100px
            self.assertEqual(slider._x_to_value(0, width=width), 0)
            self.assertEqual(slider._x_to_value(pad, width=width), 0)
            self.assertEqual(slider._x_to_value(pad + 50, width=width), 50)
            self.assertEqual(slider._x_to_value(width - pad, width=width), 100)
            self.assertEqual(slider._x_to_value(width + 20, width=width), 100)

            slider.set_value(-15)
            self.assertEqual(slider.value, 0)
            slider.set_value(180)
            self.assertEqual(slider.value, 100)
        finally:
            root.destroy()


class TestCrossPlatformHelpers(unittest.TestCase):
    def test_platform_utils_paths_and_flags(self) -> None:
        adhan = get_resource_path("assets", "adhan.mp3")
        self.assertTrue(adhan.is_file(), f"Missing asset at {adhan}")
        self.assertTrue(get_data_dir().exists())
        if IS_WINDOWS:
            self.assertNotEqual(subprocess_creationflags(), 0)
        else:
            self.assertEqual(subprocess_creationflags(), 0)
        self.assertIn(startup_label(), ("Start with Windows", "Start at Login", "Start on Login"))

    def test_chime_wav_synthesis(self) -> None:
        for mode in ("adhan", "iqama", "missed_iqama"):
            wav_path = _ensure_chime_wav(mode)
            self.assertTrue(wav_path.is_file())
            self.assertGreater(wav_path.stat().st_size, 44)
            with wave.open(str(wav_path), "rb") as wf:
                self.assertEqual(wf.getnchannels(), 1)
                self.assertEqual(wf.getsampwidth(), 2)
                self.assertEqual(wf.getframerate(), 44100)
                self.assertGreater(wf.getnframes(), 0)

    def test_main_cli_version_and_smoke_test(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = app_main(["--version"])
        self.assertEqual(rc, 0)
        self.assertIn(f"{APP_NAME} {APP_VERSION}", buf.getvalue())

        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = run_smoke_test()
        self.assertEqual(rc2, 0)
        self.assertIn("OK", buf2.getvalue())


if __name__ == "__main__":
    unittest.main()
