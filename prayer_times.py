"""Accurate Islamic prayer time calculation and Aladhan API sync module."""

from __future__ import annotations

import datetime as dt
import json
import math
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from platform_utils import IS_WINDOWS, subprocess_extra_kwargs

PRAYER_NAMES = ["Fajr", "Dhuhr", "Asr", "Maghrib", "Isha"]
DISPLAY_NAMES = ["Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"]

# Calculation methods: (id_for_aladhan, label, fajr_angle, isha_param, maghrib_param)
# isha_param: float = angle in degrees, str ending in 'm' = minutes after Maghrib
CALCULATION_METHODS: Dict[str, dict] = {
    "umm_al_qura": {
        "aladhan_id": 4,
        "name": "Umm Al-Qura University, Makkah",
        "fajr_angle": 18.5,
        "isha": "90m",
        "maghrib": "0m",
    },
    "mwl": {
        "aladhan_id": 3,
        "name": "Muslim World League",
        "fajr_angle": 18.0,
        "isha": 17.0,
        "maghrib": "0m",
    },
    "egyptian": {
        "aladhan_id": 5,
        "name": "Egyptian General Authority of Survey",
        "fajr_angle": 19.5,
        "isha": 17.5,
        "maghrib": "0m",
    },
    "isna": {
        "aladhan_id": 2,
        "name": "Islamic Society of North America (ISNA)",
        "fajr_angle": 15.0,
        "isha": 15.0,
        "maghrib": "0m",
    },
    "karachi": {
        "aladhan_id": 1,
        "name": "University of Islamic Sciences, Karachi",
        "fajr_angle": 18.0,
        "isha": 18.0,
        "maghrib": "0m",
    },
    "kuwait": {
        "aladhan_id": 9,
        "name": "Kuwait",
        "fajr_angle": 18.0,
        "isha": 17.5,
        "maghrib": "0m",
    },
    "qatar": {
        "aladhan_id": 10,
        "name": "Qatar",
        "fajr_angle": 18.0,
        "isha": "90m",
        "maghrib": "0m",
    },
    "dubai": {
        "aladhan_id": 16,
        "name": "Dubai (UAE)",
        "fajr_angle": 18.2,
        "isha": 18.2,
        "maghrib": "3m",
    },
    "singapore": {
        "aladhan_id": 11,
        "name": "Majlis Ugama Islam Singapura",
        "fajr_angle": 20.0,
        "isha": 18.0,
        "maghrib": "0m",
    },
    "turkey": {
        "aladhan_id": 13,
        "name": "Diyanet Isleri Baskanligi, Turkey",
        "fajr_angle": 18.0,
        "isha": 17.0,
        "maghrib": "0m",
    },
}


@dataclass
class DayPrayerSchedule:
    """Prayer and Iqama schedule for a single calendar date."""

    date: dt.date
    adhan: Dict[str, dt.datetime]
    iqama: Dict[str, dt.datetime]
    hijri_date: str = ""
    source: str = "Astronomical"


def _dtr(deg: float) -> float:
    return math.radians(deg)


def _rtd(rad: float) -> float:
    return math.degrees(rad)


def _fix_angle(angle: float) -> float:
    return angle - 360.0 * math.floor(angle / 360.0)


def _fix_hour(hour: float) -> float:
    return hour - 24.0 * math.floor(hour / 24.0)


def _julian_date(year: int, month: int, day: int) -> float:
    if month <= 2:
        year -= 1
        month += 12
    a = math.floor(year / 100)
    b = 2 - a + math.floor(a / 4)
    return (
        math.floor(365.25 * (year + 4716))
        + math.floor(30.6001 * (month + 1))
        + day
        + b
        - 1524.5
    )


def _sun_position(jd: float) -> Tuple[float, float]:
    """Return (declination_deg, equation_of_time_hours) for Julian Date jd."""
    d = jd - 2451545.0
    g = _fix_angle(357.529 + 0.98560028 * d)
    q = _fix_angle(280.459 + 0.98564736 * d)
    l_sun = _fix_angle(q + 1.915 * math.sin(_dtr(g)) + 0.020 * math.sin(_dtr(2 * g)))

    e = 23.439 - 0.00000036 * d
    ra = _rtd(math.atan2(math.cos(_dtr(e)) * math.sin(_dtr(l_sun)), math.cos(_dtr(l_sun)))) / 15.0
    ra = _fix_hour(ra)
    eq_t = q / 15.0 - ra
    decl = _rtd(math.asin(math.sin(_dtr(e)) * math.sin(_dtr(l_sun))))
    return decl, eq_t


def _mid_day(jd: float, lon: float, tz_offset: float) -> float:
    _, eq_t = _sun_position(jd + 0.5 - tz_offset / 24.0)
    return _fix_hour(12.0 - eq_t - lon / 15.0 + tz_offset)


def _sun_angle_time(
    jd: float,
    lat: float,
    lon: float,
    tz_offset: float,
    angle: float,
    after_noon: bool,
) -> Optional[float]:
    """Compute fractional local hour when sun reaches `angle` degrees below horizon."""
    noon = _mid_day(jd, lon, tz_offset)
    decl, _ = _sun_position(jd + 0.5 - tz_offset / 24.0)
    num = -math.sin(_dtr(angle)) - math.sin(_dtr(decl)) * math.sin(_dtr(lat))
    den = math.cos(_dtr(decl)) * math.cos(_dtr(lat))
    if abs(den) < 1e-10:
        return None
    cos_ha = num / den
    if cos_ha < -1.0 or cos_ha > 1.0:
        return None
    ha = _rtd(math.acos(cos_ha)) / 15.0
    return noon + ha if after_noon else noon - ha


def _asr_time(
    jd: float,
    lat: float,
    lon: float,
    tz_offset: float,
    factor: int,
) -> Optional[float]:
    """Compute Asr time (factor=1 for Shafi/Maliki/Hanbali, 2 for Hanafi)."""
    noon = _mid_day(jd, lon, tz_offset)
    decl, _ = _sun_position(jd + 0.5 - tz_offset / 24.0)
    angle = -_rtd(math.atan(1.0 / (factor + math.tan(abs(_dtr(lat - decl))))))
    return _sun_angle_time(jd, lat, lon, tz_offset, angle, after_noon=True)


def _hours_to_datetime(date: dt.date, hours: float, tz: dt.tzinfo) -> dt.datetime:
    total_seconds = round(hours * 3600)
    base = dt.datetime(date.year, date.month, date.day, 0, 0, 0, tzinfo=tz)
    return base + dt.timedelta(seconds=total_seconds)


def calculate_astronomical_times(
    date: dt.date,
    lat: float,
    lon: float,
    tz_offset_hours: float,
    method_key: str = "umm_al_qura",
    asr_madhhab: str = "standard",
    tz: Optional[dt.tzinfo] = None,
) -> Dict[str, dt.datetime]:
    """Calculate accurate prayer times using Jean Meeus solar position equations."""
    method = CALCULATION_METHODS.get(method_key, CALCULATION_METHODS["umm_al_qura"])
    jd = _julian_date(date.year, date.month, date.day)
    local_tz = tz or dt.timezone(dt.timedelta(hours=tz_offset_hours))

    # Refine each time with 1 iteration using approximate time for higher precision
    sunrise_h = _sun_angle_time(jd, lat, lon, tz_offset_hours, 0.833, after_noon=False)
    sunset_h = _sun_angle_time(jd, lat, lon, tz_offset_hours, 0.833, after_noon=True)
    dhuhr_h = _mid_day(jd, lon, tz_offset_hours)
    asr_factor = 2 if asr_madhhab.lower() == "hanafi" else 1
    asr_h = _asr_time(jd, lat, lon, tz_offset_hours, asr_factor)
    fajr_h = _sun_angle_time(jd, lat, lon, tz_offset_hours, method["fajr_angle"], after_noon=False)

    # High-latitude fallback (Night Portion / 1/7th rule) if sun doesn't reach angle
    if sunrise_h is not None and sunset_h is not None:
        night = _fix_hour(sunrise_h - sunset_h)
        if fajr_h is None:
            fajr_h = sunrise_h - (method["fajr_angle"] / 60.0) * night

    maghrib_param = method.get("maghrib", "0m")
    if isinstance(maghrib_param, str) and maghrib_param.endswith("m"):
        maghrib_h = (sunset_h or dhuhr_h + 6.0) + float(maghrib_param[:-1]) / 60.0
    else:
        maghrib_h = _sun_angle_time(jd, lat, lon, tz_offset_hours, float(maghrib_param), after_noon=True)

    isha_param = method["isha"]
    if isinstance(isha_param, str) and isha_param.endswith("m"):
        isha_h = maghrib_h + float(isha_param[:-1]) / 60.0
    else:
        isha_h = _sun_angle_time(jd, lat, lon, tz_offset_hours, float(isha_param), after_noon=True)
        if isha_h is None and sunrise_h is not None and sunset_h is not None:
            night = _fix_hour(sunrise_h - sunset_h)
            isha_h = sunset_h + (float(isha_param) / 60.0) * night

    raw_hours = {
        "Fajr": fajr_h if fajr_h is not None else 5.0,
        "Sunrise": sunrise_h if sunrise_h is not None else 6.0,
        "Dhuhr": dhuhr_h,
        "Asr": asr_h if asr_h is not None else dhuhr_h + 3.5,
        "Maghrib": maghrib_h,
        "Isha": isha_h if isha_h is not None else maghrib_h + 1.5,
    }
    return {k: _hours_to_datetime(date, v, local_tz) for k, v in raw_hours.items()}


def fetch_aladhan_times(
    date: dt.date,
    lat: float,
    lon: float,
    method_key: str,
    asr_madhhab: str,
    tz: dt.tzinfo,
    timeout: float = 5.0,
) -> Optional[Tuple[Dict[str, dt.datetime], str]]:
    """Fetch official prayer times and Hijri date from Aladhan API."""
    method = CALCULATION_METHODS.get(method_key, CALCULATION_METHODS["umm_al_qura"])
    school = 1 if asr_madhhab.lower() == "hanafi" else 0
    date_str = date.strftime("%d-%m-%Y")
    params = urllib.parse.urlencode(
        {
            "latitude": f"{lat:.6f}",
            "longitude": f"{lon:.6f}",
            "method": method["aladhan_id"],
            "school": school,
        }
    )
    url = f"https://api.aladhan.com/v1/timings/{date_str}?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mihrab/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None

    if payload.get("code") != 200 or "data" not in payload:
        return None

    data = payload["data"]
    timings = data.get("timings", {})
    parsed: Dict[str, dt.datetime] = {}
    for name in DISPLAY_NAMES:
        raw_val = timings.get(name, "")
        hhmm = raw_val.split(" ")[0].strip()
        try:
            hour_str, min_str = hhmm.split(":")
            parsed[name] = dt.datetime(
                date.year, date.month, date.day, int(hour_str), int(min_str), 0, tzinfo=tz
            )
        except ValueError:
            return None

    hijri = data.get("date", {}).get("hijri", {})
    hijri_str = ""
    if hijri:
        day = hijri.get("day", "")
        month = hijri.get("month", {}).get("en", "")
        year = hijri.get("year", "")
        if day and month and year:
            hijri_str = f"{day} {month} {year} AH"

    return parsed, hijri_str


def geocode_city(city: str, country: str = "", timeout: float = 5.0) -> Optional[Tuple[float, float, str]]:
    """Resolve city/country to (lat, lon, display_name) using OpenStreetMap Nominatim."""
    q = f"{city}, {country}".strip(", ")
    params = urllib.parse.urlencode({"q": q, "format": "json", "limit": 1})
    url = f"https://nominatim.openstreetmap.org/search?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mihrab/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            items = json.loads(resp.read().decode("utf-8"))
        if items:
            return float(items[0]["lat"]), float(items[0]["lon"]), items[0].get("display_name", q)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, OSError):
        return None
    return None


def recommended_method_for_country(country: str) -> str:
    """Choose the standard prayer calculation method key for a country."""
    c = (country or "").strip().lower()
    mapping = {
        "saudi arabia": "umm_al_qura",
        "sa": "umm_al_qura",
        "ksa": "umm_al_qura",
        "المملكة العربية السعودية": "umm_al_qura",
        "السعودية": "umm_al_qura",
        "egypt": "egyptian",
        "eg": "egyptian",
        "مصر": "egyptian",
        "united arab emirates": "dubai",
        "uae": "dubai",
        "ae": "dubai",
        "الإمارات": "dubai",
        "kuwait": "kuwait",
        "kw": "kuwait",
        "الكويت": "kuwait",
        "qatar": "qatar",
        "qa": "qatar",
        "قطر": "qatar",
        "turkey": "turkey",
        "türkiye": "turkey",
        "turkiye": "turkey",
        "tr": "turkey",
        "singapore": "singapore",
        "sg": "singapore",
        "pakistan": "karachi",
        "pk": "karachi",
        "india": "karachi",
        "in": "karachi",
        "bangladesh": "karachi",
        "bd": "karachi",
        "afghanistan": "karachi",
        "af": "karachi",
        "united states": "isna",
        "united states of america": "isna",
        "usa": "isna",
        "us": "isna",
        "canada": "isna",
        "ca": "isna",
    }
    return mapping.get(c, "mwl")


def reverse_geocode(lat: float, lon: float, timeout: float = 5.0) -> Optional[Tuple[str, str]]:
    """Resolve (lat, lon) to (city, country) via OpenStreetMap Nominatim."""
    params = urllib.parse.urlencode(
        {
            "lat": f"{lat:.6f}",
            "lon": f"{lon:.6f}",
            "format": "jsonv2",
            "accept-language": "en",
        }
    )
    url = f"https://nominatim.openstreetmap.org/reverse?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mihrab/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        addr = data.get("address", {})
        city = (
            addr.get("city")
            or addr.get("town")
            or addr.get("village")
            or addr.get("municipality")
            or addr.get("state")
            or ""
        )
        country = addr.get("country", "")
        if city or country:
            return str(city), str(country)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, OSError):
        return None
    return None


def _detect_windows_device_coordinates(timeout: float = 4.5) -> Optional[Tuple[float, float]]:
    """Query Windows Location Services (WinRT Geolocator) silently if permitted."""
    if not IS_WINDOWS:
        return None
    ps_script = (
        "$ErrorActionPreference = 'Stop'; "
        "Add-Type -AssemblyName System.Runtime.WindowsRuntime; "
        "$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | "
        "Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and "
        "$_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]; "
        "function Await($WinRtTask, $ResultType) { "
        "  $netTask = $asTaskGeneric.MakeGenericMethod($ResultType).Invoke($null, @($WinRtTask)); "
        "  $netTask.Wait(3500) | Out-Null; "
        "  return $netTask.Result "
        "}; "
        "[Windows.Devices.Geolocation.Geolocator, Windows.Devices.Geolocation, ContentType = WindowsRuntime] | Out-Null; "
        "$geo = New-Object Windows.Devices.Geolocation.Geolocator; "
        "$pos = Await ($geo.GetGeopositionAsync()) ([Windows.Devices.Geolocation.Geoposition]); "
        "$c = $pos.Coordinate.Point.Position; "
        "Write-Output (\"{0},{1}\" -f $c.Latitude, $c.Longitude)"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            **subprocess_extra_kwargs(),
        )
        if res.returncode != 0:
            return None
        line = res.stdout.strip().splitlines()[-1].strip() if res.stdout.strip() else ""
        if "," not in line:
            return None
        lat_s, lon_s = line.split(",", 1)
        return float(lat_s), float(lon_s)
    except Exception:
        return None


def autodetect_location(timeout: float = 4.5) -> Optional[Dict[str, object]]:
    """Auto-detect location via device Location Services first, then HTTPS/HTTP IP geolocation."""
    coords = _detect_windows_device_coordinates(timeout=timeout)
    if coords is not None:
        lat, lon = coords
        rev = reverse_geocode(lat, lon, timeout=timeout)
        if rev is not None:
            city, country = rev
            return {
                "city": city,
                "country": country,
                "lat": lat,
                "lon": lon,
                "method": recommended_method_for_country(country),
            }

    try:
        req = urllib.request.Request("https://ipwho.is/", headers={"User-Agent": "Mihrab/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("success") is True:
            country = str(data.get("country", ""))
            return {
                "city": str(data.get("city", "")),
                "country": country,
                "lat": float(data["latitude"]),
                "lon": float(data["longitude"]),
                "method": recommended_method_for_country(country),
            }
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, KeyError, OSError):
        pass

    try:
        req = urllib.request.Request("https://ipapi.co/json/", headers={"User-Agent": "Mihrab/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if "latitude" in data and "longitude" in data:
            country = str(data.get("country_name", ""))
            return {
                "city": str(data.get("city", "")),
                "country": country,
                "lat": float(data["latitude"]),
                "lon": float(data["longitude"]),
                "method": recommended_method_for_country(country),
            }
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, KeyError, OSError):
        pass

    req = urllib.request.Request("http://ip-api.com/json/", headers={"User-Agent": "Mihrab/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("status") == "success":
            country = str(data.get("country", ""))
            return {
                "city": str(data.get("city", "")),
                "country": country,
                "lat": float(data["lat"]),
                "lon": float(data["lon"]),
                "method": recommended_method_for_country(country),
            }
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError, KeyError, OSError):
        return None
    return None


class PrayerScheduleManager:
    """Builds and caches daily prayer + Iqama schedules."""

    def __init__(self, cache_path: Path):
        self.cache_path = cache_path
        self._cache: Dict[str, dict] = self._load_cache()

    def _load_cache(self) -> Dict[str, dict]:
        if self.cache_path.exists():
            try:
                return json.loads(self.cache_path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                return {}
        return {}

    def _save_cache(self) -> None:
        try:
            self.cache_path.write_text(json.dumps(self._cache, indent=2), encoding="utf-8")
        except OSError:
            pass

    def clear_cache(self) -> None:
        self._cache = {}
        self._save_cache()

    def get_schedule(self, date: dt.date, config: dict) -> DayPrayerSchedule:
        """Return DayPrayerSchedule for `date` using API (if enabled) or astronomical math."""
        local_now = dt.datetime.now().astimezone()
        local_tz = local_now.tzinfo or dt.timezone.utc
        tz_offset = (local_now.utcoffset() or dt.timedelta(0)).total_seconds() / 3600.0

        lat = float(config.get("lat", 24.7136))
        lon = float(config.get("lon", 46.6753))
        method = str(config.get("method", "umm_al_qura"))
        madhhab = str(config.get("madhhab", "standard"))
        use_api = bool(config.get("use_aladhan_api", True))

        cache_key = f"{date.isoformat()}|{lat:.4f}|{lon:.4f}|{method}|{madhhab}"
        base_times: Optional[Dict[str, dt.datetime]] = None
        hijri_str = ""
        source = "Astronomical"

        if use_api and cache_key in self._cache:
            cached = self._cache[cache_key]
            try:
                base_times = {
                    k: dt.datetime.fromisoformat(v) for k, v in cached["times"].items()
                }
                hijri_str = cached.get("hijri", "")
                source = cached.get("source", "Aladhan API (Cached)")
            except (KeyError, ValueError):
                base_times = None

        if base_times is None and use_api:
            fetched = fetch_aladhan_times(date, lat, lon, method, madhhab, local_tz)
            if fetched is not None:
                base_times, hijri_str = fetched
                source = "Aladhan API"
                self._cache[cache_key] = {
                    "times": {k: v.isoformat() for k, v in base_times.items()},
                    "hijri": hijri_str,
                    "source": "Aladhan API (Cached)",
                }
                # Keep cache bounded to last 14 entries
                if len(self._cache) > 14:
                    oldest_keys = list(self._cache.keys())[:-14]
                    for k in oldest_keys:
                        self._cache.pop(k, None)
                self._save_cache()

        if base_times is None:
            base_times = calculate_astronomical_times(
                date=date,
                lat=lat,
                lon=lon,
                tz_offset_hours=tz_offset,
                method_key=method,
                asr_madhhab=madhhab,
                tz=local_tz,
            )
            source = "Astronomical (Offline)"

        # Apply manual adjustments (in minutes)
        adjustments = config.get("adjustments", {})
        adhan: Dict[str, dt.datetime] = {}
        for name in DISPLAY_NAMES:
            adj_min = int(adjustments.get(name, 0))
            adhan[name] = base_times[name] + dt.timedelta(minutes=adj_min)

        # Compute Iqama times for the 5 obligatory prayers
        iqama_delays = config.get("iqama_minutes", {})
        iqama: Dict[str, dt.datetime] = {}
        for name in PRAYER_NAMES:
            delay = int(iqama_delays.get(name, 15))
            iqama[name] = adhan[name] + dt.timedelta(minutes=delay)

        return DayPrayerSchedule(
            date=date,
            adhan=adhan,
            iqama=iqama,
            hijri_date=hijri_str,
            source=source,
        )
