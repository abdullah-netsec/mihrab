package com.mihrab.app.model

import java.time.LocalDate
import java.time.ZonedDateTime

val PRAYER_NAMES = listOf("Fajr", "Dhuhr", "Asr", "Maghrib", "Isha")
val DISPLAY_NAMES = listOf("Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha")

const val RIYADH_QURAN_RADIO_URL = "https://stream.radiojar.com/0tpy1h0kxtzuv"
const val MAKKAH_QURAN_RADIO_URL = "https://stream.radiojar.com/4wqre23fytzuv"
const val RADIO_STATION_NAME = "Riyadh \u00b7 Holy Quran Radio"

data class BroadcastStation(
    val key: String,
    val name: String,
    val url: String,
    val supportsLiveAdhan: Boolean = false,
)

data class CalculationMethodSpec(
    val key: String,
    val aladhanId: Int,
    val label: String,
    val fajrAngle: Double,
    val ishaParam: String,
    val maghribParam: String = "0m",
)

val CALCULATION_METHODS: List<CalculationMethodSpec> = listOf(
    CalculationMethodSpec("umm_al_qura", 4, "Umm Al-Qura University, Makkah", 18.5, "90m", "0m"),
    CalculationMethodSpec("mwl", 3, "Muslim World League", 18.0, "17.0", "0m"),
    CalculationMethodSpec("egyptian", 5, "Egyptian General Authority of Survey", 19.5, "17.5", "0m"),
    CalculationMethodSpec("isna", 2, "Islamic Society of North America (ISNA)", 15.0, "15.0", "0m"),
    CalculationMethodSpec("karachi", 1, "University of Islamic Sciences, Karachi", 18.0, "18.0", "0m"),
    CalculationMethodSpec("kuwait", 9, "Kuwait", 18.0, "17.5", "0m"),
    CalculationMethodSpec("qatar", 10, "Qatar", 18.0, "90m", "0m"),
    CalculationMethodSpec("dubai", 16, "Dubai (UAE)", 18.2, "18.2", "3m"),
    CalculationMethodSpec("singapore", 11, "Majlis Ugama Islam Singapura", 20.0, "18.0", "0m"),
    CalculationMethodSpec("turkey", 13, "Diyanet Isleri Baskanligi, Turkey", 18.0, "17.0", "0m"),
)

fun findMethodSpec(key: String): CalculationMethodSpec =
    CALCULATION_METHODS.firstOrNull { it.key == key } ?: CALCULATION_METHODS.first()

fun defaultIqamaMinutes(): Map<String, Int> = mapOf(
    "Fajr" to 20,
    "Dhuhr" to 15,
    "Asr" to 15,
    "Maghrib" to 5,
    "Isha" to 15,
)

fun defaultAdjustments(): Map<String, Int> = mapOf(
    "Fajr" to 0,
    "Sunrise" to 0,
    "Dhuhr" to 0,
    "Asr" to 0,
    "Maghrib" to 0,
    "Isha" to 0,
)

data class MihrabConfig(
    val city: String = "Riyadh",
    val country: String = "Saudi Arabia",
    val lat: Double = 24.7136,
    val lon: Double = 46.6753,
    val method: String = "umm_al_qura",
    val madhhab: String = "standard",
    val useAladhanApi: Boolean = true,
    val iqamaMinutes: Map<String, Int> = defaultIqamaMinutes(),
    val adjustments: Map<String, Int> = defaultAdjustments(),
    val beepIntervalSec: Double = 3.0,
    val missedIqamaGraceMinutes: Int = 5,
    val autoLocation: Boolean = true,
    val theme: String = "misty_sage",
    val radioVolume: Int = 75,
    val radioMuted: Boolean = false,
)

data class DayPrayerSchedule(
    val date: LocalDate,
    val adhan: Map<String, ZonedDateTime>,
    val iqama: Map<String, ZonedDateTime>,
    val hijriDate: String = "",
    val source: String = "Astronomical",
)

enum class AlertKind(val wireName: String) {
    ADHAN("adhan"),
    IQAMA("iqama"),
    MISSED_IQAMA("missed_iqama");

    companion object {
        fun fromWire(value: String?): AlertKind =
            entries.firstOrNull { it.wireName == value } ?: ADHAN
    }
}

data class ActiveAlert(
    val prayer: String,
    val kind: AlertKind,
    val eventTime: ZonedDateTime,
    val isTest: Boolean = false,
)

data class PrayerCheckInState(
    var adhanTriggered: Boolean = false,
    var adhanCheckedIn: Boolean = false,
    var iqamaTriggered: Boolean = false,
    var iqamaCheckedIn: Boolean = false,
    var missedIqamaTriggered: Boolean = false,
    var missedIqamaAck: Boolean = false,
    var expiredOnBoot: Boolean = false,
)

enum class RadioStatus {
    STOPPED,
    CONNECTING,
    PLAYING,
    RECONNECTING,
    ERROR,
}

data class RadioUiState(
    val status: RadioStatus = RadioStatus.STOPPED,
    val detail: String = RADIO_STATION_NAME,
    val volume: Int = 75,
    val muted: Boolean = false,
) {
    val isActive: Boolean
        get() = status == RadioStatus.CONNECTING ||
            status == RadioStatus.PLAYING ||
            status == RadioStatus.RECONNECTING

    val effectiveVolume: Int
        get() = if (muted) 0 else volume

    val isAudible: Boolean
        get() = status == RadioStatus.PLAYING && effectiveVolume > 0
}

data class NextEvent(
    val prayer: String,
    val kind: String,
    val targetTime: ZonedDateTime,
)

data class GeoLocationResult(
    val city: String,
    val country: String,
    val lat: Double,
    val lon: Double,
    val displayName: String = "",
)
