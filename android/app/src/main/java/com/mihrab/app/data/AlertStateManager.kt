package com.mihrab.app.data

import android.content.Context
import com.mihrab.app.model.ActiveAlert
import com.mihrab.app.model.AlertKind
import com.mihrab.app.model.DISPLAY_NAMES
import com.mihrab.app.model.DayPrayerSchedule
import com.mihrab.app.model.NextEvent
import com.mihrab.app.model.PRAYER_NAMES
import com.mihrab.app.model.PrayerCheckInState
import org.json.JSONObject
import java.time.Duration
import java.time.LocalDate
import java.time.ZonedDateTime
import kotlin.math.max

class AlertStateManager(private val store: KeyValueStore) {
    constructor(context: Context) : this(SharedPrefsKeyValueStore(context, "mihrab_state"))

    private val stateKey = "daily_state_v1"
    var dateStr: String = ""
        private set
    val prayers: LinkedHashMap<String, PrayerCheckInState> = LinkedHashMap()

    init {
        load()
    }

    private fun emptyDay(): LinkedHashMap<String, PrayerCheckInState> {
        val map = LinkedHashMap<String, PrayerCheckInState>()
        for (name in PRAYER_NAMES) {
            map[name] = PrayerCheckInState()
        }
        return map
    }

    private fun load() {
        val raw = store.getString(stateKey) ?: return
        try {
            val root = JSONObject(raw)
            dateStr = root.optString("date", "")
            val pObj = root.optJSONObject("prayers") ?: return
            prayers.clear()
            for (name in PRAYER_NAMES) {
                val item = pObj.optJSONObject(name)
                prayers[name] = if (item != null) {
                    PrayerCheckInState(
                        adhanTriggered = item.optBoolean("adhan_triggered", false),
                        adhanCheckedIn = item.optBoolean("adhan_checked_in", false),
                        iqamaTriggered = item.optBoolean("iqama_triggered", false),
                        iqamaCheckedIn = item.optBoolean("iqama_checked_in", false),
                        missedIqamaTriggered = item.optBoolean("missed_iqama_triggered", false),
                        missedIqamaAck = item.optBoolean("missed_iqama_ack", false),
                        expiredOnBoot = item.optBoolean("expired_on_boot", false),
                    )
                } else {
                    PrayerCheckInState()
                }
            }
            sanitizeUntriggeredExpired()
        } catch (_: Exception) {
            dateStr = ""
            prayers.clear()
        }
    }

    private fun sanitizeUntriggeredExpired() {
        var sanitized = false
        for (st in prayers.values) {
            if (
                st.expiredOnBoot &&
                !st.adhanTriggered &&
                !st.iqamaTriggered &&
                !st.missedIqamaTriggered &&
                (st.adhanCheckedIn || st.iqamaCheckedIn || st.missedIqamaAck)
            ) {
                st.adhanCheckedIn = false
                st.iqamaCheckedIn = false
                st.missedIqamaAck = false
                sanitized = true
            }
        }
        if (sanitized) save()
    }

    fun save() {
        val pObj = JSONObject()
        for ((name, st) in prayers) {
            pObj.put(
                name,
                JSONObject()
                    .put("adhan_triggered", st.adhanTriggered)
                    .put("adhan_checked_in", st.adhanCheckedIn)
                    .put("iqama_triggered", st.iqamaTriggered)
                    .put("iqama_checked_in", st.iqamaCheckedIn)
                    .put("missed_iqama_triggered", st.missedIqamaTriggered)
                    .put("missed_iqama_ack", st.missedIqamaAck)
                    .put("expired_on_boot", st.expiredOnBoot),
            )
        }
        val root = JSONObject().put("date", dateStr).put("prayers", pObj)
        store.putString(stateKey, root.toString())
    }

    fun ensureDate(date: LocalDate) {
        val iso = date.toString()
        if (dateStr != iso || prayers.isEmpty()) {
            dateStr = iso
            prayers.clear()
            prayers.putAll(emptyDay())
            save()
        } else {
            for (name in PRAYER_NAMES) {
                if (!prayers.containsKey(name)) {
                    prayers[name] = PrayerCheckInState()
                }
            }
        }
    }

    fun markExpiredPastPrayersOnBoot(
        schedule: DayPrayerSchedule,
        now: ZonedDateTime,
        graceMinutes: Int,
    ) {
        ensureDate(schedule.date)
        var changed = false
        for (name in PRAYER_NAMES) {
            val st = prayers.getValue(name)
            if (st.adhanTriggered || st.iqamaTriggered || st.missedIqamaTriggered) continue
            val iqamaEnd = schedule.iqama.getValue(name).plusMinutes((graceMinutes + 30).toLong())
            if (now.isAfter(iqamaEnd)) {
                st.expiredOnBoot = true
                changed = true
            }
        }
        if (changed) save()
    }

    fun evaluate(
        schedule: DayPrayerSchedule,
        now: ZonedDateTime,
        graceMinutes: Int = 5,
    ): Pair<ActiveAlert?, List<ActiveAlert>> {
        ensureDate(schedule.date)
        val newlyTriggered = mutableListOf<ActiveAlert>()
        var changed = false

        for (name in PRAYER_NAMES) {
            val st = prayers.getValue(name)
            if (st.expiredOnBoot) continue

            val adhanT = schedule.adhan.getValue(name)
            val iqamaT = schedule.iqama.getValue(name)
            val missedT = iqamaT.plusMinutes(max(1, graceMinutes).toLong())

            if (!now.isBefore(adhanT) && !st.adhanTriggered) {
                st.adhanTriggered = true
                changed = true
                if (now.isBefore(iqamaT) && !st.adhanCheckedIn) {
                    newlyTriggered.add(ActiveAlert(name, AlertKind.ADHAN, adhanT))
                }
            }

            if (!now.isBefore(iqamaT) && !st.iqamaTriggered) {
                st.iqamaTriggered = true
                changed = true
                if (now.isBefore(missedT) && !st.iqamaCheckedIn) {
                    newlyTriggered.add(ActiveAlert(name, AlertKind.IQAMA, iqamaT))
                }
            }

            if (!now.isBefore(missedT) && !st.iqamaCheckedIn && !st.missedIqamaTriggered) {
                st.missedIqamaTriggered = true
                changed = true
                if (!st.missedIqamaAck) {
                    newlyTriggered.add(ActiveAlert(name, AlertKind.MISSED_IQAMA, iqamaT))
                }
            }
        }

        if (changed) save()
        return getActiveAlert(schedule) to newlyTriggered
    }

    fun getActiveAlert(schedule: DayPrayerSchedule): ActiveAlert? {
        ensureDate(schedule.date)
        for (name in PRAYER_NAMES.asReversed()) {
            val st = prayers.getValue(name)
            if (st.expiredOnBoot) continue
            if (st.missedIqamaTriggered && !st.missedIqamaAck && !st.iqamaCheckedIn) {
                return ActiveAlert(name, AlertKind.MISSED_IQAMA, schedule.iqama.getValue(name))
            }
            if (st.iqamaTriggered && !st.iqamaCheckedIn && !st.missedIqamaAck) {
                return ActiveAlert(name, AlertKind.IQAMA, schedule.iqama.getValue(name))
            }
            if (st.adhanTriggered && !st.adhanCheckedIn && !st.iqamaTriggered) {
                return ActiveAlert(name, AlertKind.ADHAN, schedule.adhan.getValue(name))
            }
        }
        return null
    }

    fun checkIn(prayer: String, kind: AlertKind): Boolean {
        val st = prayers[prayer] ?: return false
        when (kind) {
            AlertKind.ADHAN -> {
                if (!st.adhanTriggered) return false
                st.adhanCheckedIn = true
            }
            AlertKind.IQAMA -> {
                if (!st.iqamaTriggered) return false
                st.adhanCheckedIn = true
                st.iqamaCheckedIn = true
            }
            AlertKind.MISSED_IQAMA -> {
                if (!st.missedIqamaTriggered) return false
                st.adhanCheckedIn = true
                st.missedIqamaAck = true
            }
        }
        save()
        return true
    }

    fun getPrayerStatusLabel(prayer: String): String {
        val st = prayers[prayer] ?: return "Upcoming"
        return when {
            st.iqamaCheckedIn -> "Checked"
            st.missedIqamaTriggered && !st.missedIqamaAck -> "Missed"
            st.missedIqamaAck -> "Ack"
            st.iqamaTriggered -> "Iqama"
            st.adhanCheckedIn -> "Adhan OK"
            st.adhanTriggered -> "Adhan"
            st.expiredOnBoot -> "Passed"
            else -> "Upcoming"
        }
    }

    companion object {
        fun findNextEvent(
            schedule: DayPrayerSchedule,
            now: ZonedDateTime,
            tomorrowSchedule: DayPrayerSchedule? = null,
        ): NextEvent? {
            val events = mutableListOf<NextEvent>()
            for (name in PRAYER_NAMES) {
                val adhanT = schedule.adhan[name]
                if (adhanT != null && adhanT.isAfter(now)) {
                    events.add(NextEvent(name, "Adhan", adhanT))
                }
                val iqamaT = schedule.iqama[name]
                if (iqamaT != null && iqamaT.isAfter(now)) {
                    events.add(NextEvent(name, "Iqama", iqamaT))
                }
            }
            val nextToday = events.minByOrNull { it.targetTime }
            if (nextToday != null) return nextToday
            val tomorrowFajr = tomorrowSchedule?.adhan?.get("Fajr")
            if (tomorrowFajr != null && tomorrowFajr.isAfter(now)) {
                return NextEvent("Fajr", "Adhan", tomorrowFajr)
            }
            return null
        }

        fun computeIntervalProgress(
            schedule: DayPrayerSchedule,
            now: ZonedDateTime,
            nextEvent: NextEvent?,
        ): Float {
            if (nextEvent == null) return 1f
            val targetDt = nextEvent.targetTime
            val milestones = mutableListOf<ZonedDateTime>()
            for (name in DISPLAY_NAMES) {
                schedule.adhan[name]?.let { milestones.add(it) }
            }
            for (name in PRAYER_NAMES) {
                schedule.iqama[name]?.let { milestones.add(it) }
            }
            val earlier = milestones.filter { it.isBefore(targetDt) }
            val prevDt = earlier.maxOrNull() ?: schedule.date.atStartOfDay(targetDt.zone)
            val total = Duration.between(prevDt, targetDt).seconds.toDouble()
            if (total <= 0.0) return 1f
            val elapsed = Duration.between(prevDt, now).seconds.toDouble()
            return (elapsed / total).toFloat().coerceIn(0f, 1f)
        }
    }
}
