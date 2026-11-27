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
    kind: str  # "adhan" | "iqama" | "missed_iqama"
    event_time: dt.datetime
    is_test: bool = False


class AlertStateManager:
    """Tracks daily Adhan/Iqama check-ins and determines active alerts."""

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
                "missed_iqama_triggered": False,
                "missed_iqama_ack": False,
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
                and not st.get("missed_iqama_triggered")
                and (
                    st.get("adhan_checked_in")
                    or st.get("iqama_checked_in")
                    or st.get("missed_iqama_ack")
                )
            ):
                st["adhan_checked_in"] = False
                st["iqama_checked_in"] = False
                st["missed_iqama_ack"] = False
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
        grace_minutes: int,
    ) -> None:
        """Avoid alarming for prayers that ended long before the app started."""
        self.ensure_date(schedule.date)
        changed = False
        for name in PRAYER_NAMES:
            st = self.prayers[name]
            if st["adhan_triggered"] or st["iqama_triggered"] or st["missed_iqama_triggered"]:
                continue
            iqama_end = schedule.iqama[name] + dt.timedelta(minutes=grace_minutes + 30)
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
          (active_alert_needing_checkin, newly_triggered_alerts)
        """
        self.ensure_date(schedule.date)
        newly_triggered: list[ActiveAlert] = []
        changed = False

        for name in PRAYER_NAMES:
            st = self.prayers[name]
            if st.get("expired_on_boot"):
                continue

            adhan_t = schedule.adhan[name]
            iqama_t = schedule.iqama[name]
            missed_t = iqama_t + dt.timedelta(minutes=max(1, grace_minutes))

            # 1. Adhan window
            if now >= adhan_t and not st["adhan_triggered"]:
                st["adhan_triggered"] = True
                changed = True
                if now < iqama_t and not st["adhan_checked_in"]:
                    newly_triggered.append(ActiveAlert(name, "adhan", adhan_t))

            # 2. Iqama window
            if now >= iqama_t and not st["iqama_triggered"]:
                st["iqama_triggered"] = True
                changed = True
                if now < missed_t and not st["iqama_checked_in"]:
                    newly_triggered.append(ActiveAlert(name, "iqama", iqama_t))

            # 3. Missed Iqama window
            if now >= missed_t and not st["iqama_checked_in"] and not st["missed_iqama_triggered"]:
                st["missed_iqama_triggered"] = True
                changed = True
                if not st["missed_iqama_ack"]:
                    newly_triggered.append(ActiveAlert(name, "missed_iqama", iqama_t))

        if changed:
            self.save()

        active = self.get_active_alert(schedule)
        return active, newly_triggered

    def get_active_alert(self, schedule: DayPrayerSchedule) -> Optional[ActiveAlert]:
        """Return the most urgent unacknowledged alert, if any."""
        self.ensure_date(schedule.date)
        # Priority: missed_iqama > iqama > adhan (check latest prayer first)
        for name in reversed(PRAYER_NAMES):
            st = self.prayers[name]
            if st.get("expired_on_boot"):
                continue
            if st["missed_iqama_triggered"] and not st["missed_iqama_ack"] and not st["iqama_checked_in"]:
                return ActiveAlert(name, "missed_iqama", schedule.iqama[name])
            if st["iqama_triggered"] and not st["iqama_checked_in"] and not st["missed_iqama_ack"]:
                return ActiveAlert(name, "iqama", schedule.iqama[name])
            if st["adhan_triggered"] and not st["adhan_checked_in"] and not st["iqama_triggered"]:
                return ActiveAlert(name, "adhan", schedule.adhan[name])
        return None

    def check_in(self, prayer: str, kind: str) -> bool:
        """Mark an alert as seen/checked in only if that alert phase has triggered."""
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
        elif kind == "missed_iqama":
            if not st.get("missed_iqama_triggered"):
                return False
            st["adhan_checked_in"] = True
            st["missed_iqama_ack"] = True
        else:
            return False
        self.save()
        return True

    def get_prayer_status_label(self, prayer: str) -> str:
        """Return short UI status for a prayer row."""
        st = self.prayers.get(prayer, {})
        if st.get("iqama_checked_in"):
            return "Checked"
        if st.get("missed_iqama_triggered") and not st.get("missed_iqama_ack"):
            return "MISSED!"
        if st.get("missed_iqama_ack"):
            return "Missed (Ack)"
        if st.get("iqama_triggered"):
            return "Iqama!"
        if st.get("adhan_checked_in"):
            return "Adhan OK"
        if st.get("adhan_triggered"):
            return "Adhan!"
        if st.get("expired_on_boot"):
            return "Passed"
        return "Upcoming"
