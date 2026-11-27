package com.mihrab.app.data

import com.mihrab.app.model.DISPLAY_NAMES
import com.mihrab.app.model.DayPrayerSchedule
import com.mihrab.app.model.MihrabConfig
import com.mihrab.app.model.PRAYER_NAMES
import com.mihrab.app.model.findMethodSpec
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZonedDateTime
import kotlin.math.abs
import kotlin.math.acos
import kotlin.math.asin
import kotlin.math.atan
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.floor
import kotlin.math.roundToLong
import kotlin.math.sin
import kotlin.math.tan

object PrayerCalculator {
    private fun dtr(deg: Double): Double = Math.toRadians(deg)
    private fun rtd(rad: Double): Double = Math.toDegrees(rad)

    private fun fixAngle(angle: Double): Double = angle - 360.0 * floor(angle / 360.0)
    private fun fixHour(hour: Double): Double = hour - 24.0 * floor(hour / 24.0)

    private fun julianDate(yearIn: Int, monthIn: Int, day: Int): Double {
        var year = yearIn
        var month = monthIn
        if (month <= 2) {
            year -= 1
            month += 12
        }
        val a = floor(year / 100.0)
        val b = 2.0 - a + floor(a / 4.0)
        return (
            floor(365.25 * (year + 4716)) +
                floor(30.6001 * (month + 1)) +
                day +
                b -
                1524.5
            )
    }

    private fun sunPosition(jd: Double): Pair<Double, Double> {
        val d = jd - 2451545.0
        val g = fixAngle(357.529 + 0.98560028 * d)
        val q = fixAngle(280.459 + 0.98564736 * d)
        val lSun = fixAngle(q + 1.915 * sin(dtr(g)) + 0.020 * sin(dtr(2.0 * g)))

        val e = 23.439 - 0.00000036 * d
        var ra = rtd(atan2(cos(dtr(e)) * sin(dtr(lSun)), cos(dtr(lSun)))) / 15.0
        ra = fixHour(ra)
        val eqT = q / 15.0 - ra
        val decl = rtd(asin(sin(dtr(e)) * sin(dtr(lSun))))
        return decl to eqT
    }

    private fun midDay(jd: Double, lon: Double, tzOffset: Double): Double {
        val (_, eqT) = sunPosition(jd + 0.5 - tzOffset / 24.0)
        return fixHour(12.0 - eqT - lon / 15.0 + tzOffset)
    }

    private fun sunAngleTime(
        jd: Double,
        lat: Double,
        lon: Double,
        tzOffset: Double,
        angle: Double,
        afterNoon: Boolean,
    ): Double? {
        val noon = midDay(jd, lon, tzOffset)
        val (decl, _) = sunPosition(jd + 0.5 - tzOffset / 24.0)
        val num = -sin(dtr(angle)) - sin(dtr(decl)) * sin(dtr(lat))
        val den = cos(dtr(decl)) * cos(dtr(lat))
        if (abs(den) < 1e-10) return null
        val cosHa = num / den
        if (cosHa < -1.0 || cosHa > 1.0) return null
        val ha = rtd(acos(cosHa)) / 15.0
        return if (afterNoon) noon + ha else noon - ha
    }

    private fun asrTime(
        jd: Double,
        lat: Double,
        lon: Double,
        tzOffset: Double,
        factor: Int,
    ): Double? {
        val (decl, _) = sunPosition(jd + 0.5 - tzOffset / 24.0)
        val angle = -rtd(atan(1.0 / (factor + tan(abs(dtr(lat - decl))))))
        return sunAngleTime(jd, lat, lon, tzOffset, angle, afterNoon = true)
    }

    private fun hoursToZonedDateTime(
        date: LocalDate,
        hours: Double,
        zone: ZoneId,
    ): ZonedDateTime {
        val totalSeconds = (hours * 3600.0).roundToLong()
        return date.atStartOfDay(zone).plusSeconds(totalSeconds)
    }

    fun calculateAstronomicalTimes(
        date: LocalDate,
        lat: Double,
        lon: Double,
        tzOffsetHours: Double,
        methodKey: String = "umm_al_qura",
        asrMadhhab: String = "standard",
        zone: ZoneId = ZoneId.systemDefault(),
    ): Map<String, ZonedDateTime> {
        val method = findMethodSpec(methodKey)
        val jd = julianDate(date.year, date.monthValue, date.dayOfMonth)

        val sunriseH = sunAngleTime(jd, lat, lon, tzOffsetHours, 0.833, afterNoon = false)
        val sunsetH = sunAngleTime(jd, lat, lon, tzOffsetHours, 0.833, afterNoon = true)
        val dhuhrH = midDay(jd, lon, tzOffsetHours)
        val asrFactor = if (asrMadhhab.equals("hanafi", ignoreCase = true)) 2 else 1
        val asrH = asrTime(jd, lat, lon, tzOffsetHours, asrFactor)
        var fajrH = sunAngleTime(jd, lat, lon, tzOffsetHours, method.fajrAngle, afterNoon = false)

        if (sunriseH != null && sunsetH != null) {
            val night = fixHour(sunriseH - sunsetH)
            if (fajrH == null) {
                fajrH = sunriseH - (method.fajrAngle / 60.0) * night
            }
        }

        val maghribParam = method.maghribParam
        val maghribH = if (maghribParam.endsWith("m")) {
            val mins = maghribParam.dropLast(1).toDouble()
            (sunsetH ?: (dhuhrH + 6.0)) + mins / 60.0
        } else {
            sunAngleTime(jd, lat, lon, tzOffsetHours, maghribParam.toDouble(), afterNoon = true)
                ?: (sunsetH ?: (dhuhrH + 6.0))
        }

        val ishaParam = method.ishaParam
        var ishaH = if (ishaParam.endsWith("m")) {
            maghribH + ishaParam.dropLast(1).toDouble() / 60.0
        } else {
            sunAngleTime(jd, lat, lon, tzOffsetHours, ishaParam.toDouble(), afterNoon = true)
        }
        if (ishaH == null && sunriseH != null && sunsetH != null && !ishaParam.endsWith("m")) {
            val night = fixHour(sunriseH - sunsetH)
            ishaH = sunsetH + (ishaParam.toDouble() / 60.0) * night
        }

        val rawHours = mapOf(
            "Fajr" to (fajrH ?: 5.0),
            "Sunrise" to (sunriseH ?: 6.0),
            "Dhuhr" to dhuhrH,
            "Asr" to (asrH ?: (dhuhrH + 3.5)),
            "Maghrib" to maghribH,
            "Isha" to (ishaH ?: (maghribH + 1.5)),
        )
        return rawHours.mapValues { (_, h) -> hoursToZonedDateTime(date, h, zone) }
    }

    fun buildScheduleFromBaseTimes(
        date: LocalDate,
        baseTimes: Map<String, ZonedDateTime>,
        config: MihrabConfig,
        hijriDate: String,
        source: String,
    ): DayPrayerSchedule {
        val adhan = LinkedHashMap<String, ZonedDateTime>()
        for (name in DISPLAY_NAMES) {
            val adjMin = (config.adjustments[name] ?: 0).toLong()
            val base = baseTimes[name] ?: error("Missing prayer base time for $name")
            adhan[name] = base.plusMinutes(adjMin)
        }
        val iqama = LinkedHashMap<String, ZonedDateTime>()
        for (name in PRAYER_NAMES) {
            val delay = (config.iqamaMinutes[name] ?: 15).toLong()
            iqama[name] = adhan.getValue(name).plusMinutes(delay)
        }
        return DayPrayerSchedule(
            date = date,
            adhan = adhan,
            iqama = iqama,
            hijriDate = hijriDate,
            source = source,
        )
    }
}
