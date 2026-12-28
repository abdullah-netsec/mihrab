"""Daily prayer/Iqama check-in state machine and alert evaluator."""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

from prayer_times import PRAYER_NAMES, DayPrayerSchedule


@dataclass
class ActiveAlert:
    """Represents the highest-priority unacknowledged alert."""

    prayer: str
    kind: str  # "adhan" | "iqama"
    event_time: dt.datetime
    is_test: bool = False


class AlertStateManager:
    """Tracks daily Adhan/Iqama alerts and acknowledgements."""

    def __init__(self, state_path: Path):
        self.state_path = state_path
        self.date_str: str = ""
        self.prayers: Dict[str, dict] = {}
        self._load()

    def _empty_day(self) -> Dict[str, dict]:
        return {
            name: {
                "adhan_triggered": False,
                "adhan_checked_in": False,
                "iqama_triggered": False,
                "iqama_checked_in": False,
                "expired_on_boot": False,
            }
            for name in PRAYER_NAMES
        }

    def _load(self) -> None:
        if self.state_path.exists():
            try:
                data = json.loads(self.state_path.read_text(encoding="utf-8"))
                self.date_str = data.get("date", "")
                self.prayers = data.get("prayers", {})
            except (json.JSONDecodeError, OSError):
                self.date_str = ""
                self.prayers = {}
        self._sanitize_untriggered_expired()

    def _sanitize_untriggered_expired(self) -> None:
        sanitized = False
        for st in self.prayers.values():
            if (
                st.get("expired_on_boot")
                and not st.get("adhan_triggered")
                and not st.get("iqama_triggered")
                and (
                    st.get("adhan_checked_in")
                    or st.get("iqama_checked_in")
                )
            ):
                st["adhan_checked_in"] = False
                st["iqama_checked_in"] = False
                sanitized = True
        if sanitized:
            self.save()

    def save(self) -> None:
        try:
            self.state_path.write_text(
                json.dumps({"date": self.date_str, "prayers": self.prayers}, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass

    def ensure_date(self, date: dt.date) -> None:
        iso = date.isoformat()
        if self.date_str != iso or not self.prayers:
            self.date_str = iso
            self.prayers = self._empty_day()
            self.save()
        else:
            for name in PRAYER_NAMES:
                if name not in self.prayers:
                    self.prayers[name] = self._empty_day()[name]

    def mark_expired_past_prayers_on_boot(
        self,
        schedule: DayPrayerSchedule,
        now: dt.datetime,
        grace_minutes: int = 5,
    ) -> None:
        """Avoid alarming for prayers that already passed before the app started."""
        self.ensure_date(schedule.date)
        changed = False
        for name in PRAYER_NAMES:
            st = self.prayers[name]
            if st.get("adhan_triggered") or st.get("iqama_triggered"):
                continue
            iqama_end = schedule.iqama[name] + dt.timedelta(minutes=max(1, grace_minutes) + 15)
            if now > iqama_end:
                st["expired_on_boot"] = True
                changed = True
        if changed:
            self.save()

    def evaluate(
        self,
        schedule: DayPrayerSchedule,
        now: dt.datetime,
        grace_minutes: int = 5,
    ) -> tuple[Optional[ActiveAlert], list[ActiveAlert]]:
        """
        Update state for `now` and return:
          (active_alert, newly_triggered_alerts)
        Only triggers Adhan and Iqama — no missed-Iqama escalation.
        """
        self.ensure_date(schedule.date)
        newly_triggered: list[ActiveAlert] = []
        changed = False
        iqama_window = dt.timedelta(minutes=max(1, grace_minutes) + 10)

        for name in PRAYER_NAMES:
            st = self.prayers[name]
            if st.get("expired_on_boot"):
                continue

            adhan_t = schedule.adhan[name]
            iqama_t = schedule.iqama[name]

            # 1. Adhan window
            if now >= adhan_t and not st.get("adhan_triggered"):
                st["adhan_triggered"] = True
                changed = True
                if now < iqama_t and not st.get("adhan_checked_in"):
                    newly_triggered.append(ActiveAlert(name, "adhan", adhan_t))

            # 2. Iqama window
            if now >= iqama_t and not st.get("iqama_triggered"):
                st["iqama_triggered"] = True
                changed = True
                if now < iqama_t + iqama_window and not st.get("iqama_checked_in"):
                    newly_triggered.append(ActiveAlert(name, "iqama", iqama_t))

        if changed:
            self.save()

        active = self.get_active_alert(schedule, now=now)
        return active, newly_triggered

    def get_active_alert(
        self,
        schedule: DayPrayerSchedule,
        now: Optional[dt.datetime] = None,
    ) -> Optional[ActiveAlert]:
        """Return the most recent active Adhan or Iqama alert, if any."""
        self.ensure_date(schedule.date)
        for name in reversed(PRAYER_NAMES):
            st = self.prayers[name]
            if st.get("expired_on_boot"):
                continue
            if st.get("iqama_triggered") and not st.get("iqama_checked_in"):
                # Auto-expire banner once the prayer window is well past
                if now is None or now <= schedule.iqama[name] + dt.timedelta(minutes=20):
                    return ActiveAlert(name, "iqama", schedule.iqama[name])
            if st.get("adhan_triggered") and not st.get("adhan_checked_in") and not st.get("iqama_triggered"):
                return ActiveAlert(name, "adhan", schedule.adhan[name])
        return None

    def check_in(self, prayer: str, kind: str) -> bool:
        """Mark an Adhan or Iqama alert as acknowledged."""
        if prayer not in self.prayers:
            return False
        st = self.prayers[prayer]
        if kind == "adhan":
            if not st.get("adhan_triggered"):
                return False
            st["adhan_checked_in"] = True
        elif kind == "iqama":
            if not st.get("iqama_triggered"):
                return False
            st["adhan_checked_in"] = True
            st["iqama_checked_in"] = True
        else:
            return False
        self.save()
        return True

    def get_prayer_status_label(self, prayer: str) -> str:
        """Return short UI status for a prayer row."""
        st = self.prayers.get(prayer, {})
        if st.get("iqama_checked_in"):
            return "Done"
        if st.get("iqama_triggered"):
            return "Iqama"
        if st.get("adhan_checked_in"):
            return "Adhan OK"
        if st.get("adhan_triggered"):
            return "Adhan"
        if st.get("expired_on_boot"):
            return "Passed"
        return "Upcoming"
