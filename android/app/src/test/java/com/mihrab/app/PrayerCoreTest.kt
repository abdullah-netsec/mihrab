package com.mihrab.app

import com.mihrab.app.data.AlertStateManager
import com.mihrab.app.data.BroadcastDirectory
import com.mihrab.app.data.InMemoryKeyValueStore
import com.mihrab.app.data.PrayerCalculator
import com.mihrab.app.model.AlertKind
import com.mihrab.app.model.DayPrayerSchedule
import com.mihrab.app.model.MihrabConfig
import com.mihrab.app.model.NextEvent
import com.mihrab.app.model.PRAYER_NAMES
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Duration
import java.time.LocalDate
import java.time.ZoneOffset
import java.time.ZonedDateTime

class PrayerCoreTest {
    private val riyadhZone = ZoneOffset.ofHours(3)

    @Test
    fun astronomicalOrderAndHanafi() {
        val date = LocalDate.of(2026, 11, 27)
        val std = PrayerCalculator.calculateAstronomicalTimes(
            date = date,
            lat = 24.7136,
            lon = 46.6753,
            tzOffsetHours = 3.0,
            methodKey = "umm_al_qura",
            asrMadhhab = "standard",
            zone = riyadhZone,
        )
        val hanafi = PrayerCalculator.calculateAstronomicalTimes(
            date = date,
            lat = 24.7136,
            lon = 46.6753,
            tzOffsetHours = 3.0,
            methodKey = "umm_al_qura",
            asrMadhhab = "hanafi",
            zone = riyadhZone,
        )

        assertTrue(std.getValue("Fajr").isBefore(std.getValue("Sunrise")))
        assertTrue(std.getValue("Sunrise").isBefore(std.getValue("Dhuhr")))
        assertTrue(std.getValue("Dhuhr").isBefore(std.getValue("Asr")))
        assertTrue(std.getValue("Asr").isBefore(std.getValue("Maghrib")))
        assertTrue(std.getValue("Maghrib").isBefore(std.getValue("Isha")))

        assertEquals(
            90L * 60L,
            Duration.between(std.getValue("Maghrib"), std.getValue("Isha")).seconds,
        )
        assertTrue(hanafi.getValue("Asr").isAfter(std.getValue("Asr")))
    }

    @Test
    fun scheduleBuilderAppliesIqamaAndOffsets() {
        val date = LocalDate.of(2026, 11, 27)
        val base = PrayerCalculator.calculateAstronomicalTimes(
            date = date,
            lat = 24.7136,
            lon = 46.6753,
            tzOffsetHours = 3.0,
            zone = riyadhZone,
        )
        val cfg = MihrabConfig(
            iqamaMinutes = mapOf("Fajr" to 25, "Dhuhr" to 15, "Asr" to 15, "Maghrib" to 5, "Isha" to 15),
            adjustments = mapOf("Fajr" to 2, "Sunrise" to 0, "Dhuhr" to -1, "Asr" to 0, "Maghrib" to 0, "Isha" to 0),
        )
        val sched = PrayerCalculator.buildScheduleFromBaseTimes(date, base, cfg, "", "Test")
        assertEquals(25L * 60L, Duration.between(sched.adhan.getValue("Fajr"), sched.iqama.getValue("Fajr")).seconds)
        assertEquals(5L * 60L, Duration.between(sched.adhan.getValue("Maghrib"), sched.iqama.getValue("Maghrib")).seconds)
        assertEquals(120L, Duration.between(base.getValue("Fajr"), sched.adhan.getValue("Fajr")).seconds)
        assertEquals(-60L, Duration.between(base.getValue("Dhuhr"), sched.adhan.getValue("Dhuhr")).seconds)
    }

    private fun makeSchedule(date: LocalDate): DayPrayerSchedule {
        val adhan = mapOf(
            "Fajr" to ZonedDateTime.of(date.year, date.monthValue, date.dayOfMonth, 5, 0, 0, 0, riyadhZone),
            "Sunrise" to ZonedDateTime.of(date.year, date.monthValue, date.dayOfMonth, 6, 20, 0, 0, riyadhZone),
            "Dhuhr" to ZonedDateTime.of(date.year, date.monthValue, date.dayOfMonth, 12, 0, 0, 0, riyadhZone),
            "Asr" to ZonedDateTime.of(date.year, date.monthValue, date.dayOfMonth, 15, 0, 0, 0, riyadhZone),
            "Maghrib" to ZonedDateTime.of(date.year, date.monthValue, date.dayOfMonth, 17, 15, 0, 0, riyadhZone),
            "Isha" to ZonedDateTime.of(date.year, date.monthValue, date.dayOfMonth, 18, 45, 0, 0, riyadhZone),
        )
        val iqama = PRAYER_NAMES.associateWith { adhan.getValue(it).plusMinutes(15) }
        return DayPrayerSchedule(date = date, adhan = adhan, iqama = iqama)
    }

    @Test
    fun adhanIqamaAndMissedIqamaFlow() {
        val date = LocalDate.of(2026, 11, 27)
        val sched = makeSchedule(date)
        val sm = AlertStateManager(InMemoryKeyValueStore())
        sm.markExpiredPastPrayersOnBoot(sched, ZonedDateTime.of(2026, 11, 27, 12, 1, 0, 0, riyadhZone), 5)

        val (active1, newly1) = sm.evaluate(sched, ZonedDateTime.of(2026, 11, 27, 12, 1, 0, 0, riyadhZone), 5)
        assertNotNull(active1)
        assertEquals("Dhuhr", active1!!.prayer)
        assertEquals(AlertKind.ADHAN, active1.kind)
        assertEquals(1, newly1.size)

        sm.checkIn("Dhuhr", AlertKind.ADHAN)
        val (active2, _) = sm.evaluate(sched, ZonedDateTime.of(2026, 11, 27, 12, 5, 0, 0, riyadhZone), 5)
        assertNull(active2)

        val (active3, newly3) = sm.evaluate(sched, ZonedDateTime.of(2026, 11, 27, 12, 15, 0, 0, riyadhZone), 5)
        assertNotNull(active3)
        assertEquals("Dhuhr", active3!!.prayer)
        assertEquals(AlertKind.IQAMA, active3.kind)
        assertEquals(1, newly3.size)

        val (active4, _) = sm.evaluate(sched, ZonedDateTime.of(2026, 11, 27, 12, 21, 0, 0, riyadhZone), 5)
        assertNotNull(active4)
        assertEquals("Dhuhr", active4!!.prayer)
        assertEquals(AlertKind.MISSED_IQAMA, active4.kind)
        assertEquals("Missed", sm.getPrayerStatusLabel("Dhuhr"))

        sm.checkIn("Dhuhr", AlertKind.MISSED_IQAMA)
        val (active5, _) = sm.evaluate(sched, ZonedDateTime.of(2026, 11, 27, 12, 22, 0, 0, riyadhZone), 5)
        assertNull(active5)
        assertEquals("Ack", sm.getPrayerStatusLabel("Dhuhr"))
    }

    @Test
    fun bootExpirationSkipsOldPrayersAndProgressBounds() {
        val date = LocalDate.of(2026, 11, 27)
        val sched = makeSchedule(date)
        val sm = AlertStateManager(InMemoryKeyValueStore())
        val bootNow = ZonedDateTime.of(2026, 11, 27, 19, 40, 0, 0, riyadhZone)
        sm.markExpiredPastPrayersOnBoot(sched, bootNow, 5)
        val (active, newly) = sm.evaluate(sched, bootNow, 5)
        assertNull(active)
        assertTrue(newly.isEmpty())
        assertEquals("Passed", sm.getPrayerStatusLabel("Fajr"))

        val pPre = AlertStateManager.computeIntervalProgress(
            sched,
            ZonedDateTime.of(2026, 11, 27, 2, 30, 0, 0, riyadhZone),
            NextEvent("Fajr", "Adhan", sched.adhan.getValue("Fajr")),
        )
        assertEquals(0.5f, pPre, 0.002f)
        assertEquals(1f, AlertStateManager.computeIntervalProgress(sched, bootNow, null), 0.001f)
    }

    @Test
    fun prematureCheckInRejectedAndNextEventRollsOverToTomorrowFajr() {
        val today = LocalDate.of(2026, 11, 27)
        val tomorrow = LocalDate.of(2026, 11, 28)
        val todaySched = makeSchedule(today)
        val tomorrowSched = makeSchedule(tomorrow)

        val store = InMemoryKeyValueStore()
        val sm = AlertStateManager(store)
        sm.ensureDate(today)

        assertFalse(sm.checkIn("Fajr", AlertKind.ADHAN))
        assertFalse(sm.checkIn("Fajr", AlertKind.IQAMA))
        assertFalse(sm.checkIn("Fajr", AlertKind.MISSED_IQAMA))
        assertEquals("Upcoming", sm.getPrayerStatusLabel("Fajr"))

        // Simulate stale manually-checked state persisted for a boot-expired prayer
        val evening = ZonedDateTime.of(2026, 11, 27, 20, 40, 0, 0, riyadhZone)
        sm.markExpiredPastPrayersOnBoot(todaySched, evening, 5)
        sm.prayers.getValue("Fajr").apply {
            adhanCheckedIn = true
            iqamaCheckedIn = true
            missedIqamaAck = true
        }
        sm.save()

        val reloaded = AlertStateManager(store)
        assertEquals("Passed", reloaded.getPrayerStatusLabel("Fajr"))
        assertFalse(reloaded.prayers.getValue("Fajr").iqamaCheckedIn)

        val next = AlertStateManager.findNextEvent(todaySched, evening, tomorrowSched)
        assertNotNull(next)
        assertEquals("Fajr", next!!.prayer)
        assertEquals("Adhan", next.kind)
        assertEquals(tomorrow, next.targetTime.toLocalDate())
    }

    @Test
    fun broadcastDirectoryResolvesCityAndMethod() {
        val riyadh = BroadcastDirectory.resolveStation("Riyadh", "Saudi Arabia")
        assertEquals("riyadh", riyadh.key)
        assertTrue(riyadh.supportsLiveAdhan)

        val makkah = BroadcastDirectory.resolveStation("Makkah", "Saudi Arabia")
        assertEquals("makkah", makkah.key)
        assertTrue(makkah.supportsLiveAdhan)

        val jeddah = BroadcastDirectory.resolveStation("Jeddah", "Saudi Arabia")
        assertEquals("makkah", jeddah.key)
        assertFalse(jeddah.supportsLiveAdhan)

        val cairo = BroadcastDirectory.resolveStation("Cairo", "Egypt")
        assertEquals("cairo", cairo.key)
        assertTrue(cairo.supportsLiveAdhan)

        val london = BroadcastDirectory.resolveStation("London", "United Kingdom")
        assertEquals("makkah", london.key)
        assertFalse(london.supportsLiveAdhan)

        assertEquals("umm_al_qura", BroadcastDirectory.recommendedMethodForCountry("Saudi Arabia"))
        assertEquals("egyptian", BroadcastDirectory.recommendedMethodForCountry("Egypt"))
        assertEquals("dubai", BroadcastDirectory.recommendedMethodForCountry("UAE"))
        assertEquals("isna", BroadcastDirectory.recommendedMethodForCountry("United States"))
        assertEquals("mwl", BroadcastDirectory.recommendedMethodForCountry("United Kingdom"))
    }
}
