package com.mihrab.app.notifications

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import com.mihrab.app.data.AlertStateManager
import com.mihrab.app.model.AlertKind
import com.mihrab.app.model.DayPrayerSchedule
import com.mihrab.app.model.MihrabConfig
import com.mihrab.app.model.PRAYER_NAMES
import java.time.ZonedDateTime
import kotlin.math.max

object PrayerAlarmScheduler {
    const val EXTRA_PRAYER = "extra_prayer"
    const val EXTRA_KIND = "extra_kind"
    const val EXTRA_EVENT_TIME = "extra_event_time"

    fun scheduleDay(
        context: Context,
        schedule: DayPrayerSchedule,
        config: MihrabConfig,
        stateManager: AlertStateManager,
        now: ZonedDateTime = ZonedDateTime.now(),
    ) {
        val alarmManager = context.getSystemService(AlarmManager::class.java) ?: return
        val graceMinutes = max(1, config.missedIqamaGraceMinutes)

        PRAYER_NAMES.forEachIndexed { prayerIdx, prayer ->
            val st = stateManager.prayers[prayer]
            val adhanTime = schedule.adhan[prayer]
            val iqamaTime = schedule.iqama[prayer]
            val missedTime = iqamaTime?.plusMinutes(graceMinutes.toLong())

            scheduleOrCancel(
                context = context,
                alarmManager = alarmManager,
                requestCode = prayerIdx * 10 + 1,
                prayer = prayer,
                kind = AlertKind.ADHAN,
                triggerAt = adhanTime,
                shouldSchedule = adhanTime != null && adhanTime.isAfter(now) && st?.adhanCheckedIn != true,
            )

            scheduleOrCancel(
                context = context,
                alarmManager = alarmManager,
                requestCode = prayerIdx * 10 + 2,
                prayer = prayer,
                kind = AlertKind.IQAMA,
                triggerAt = iqamaTime,
                shouldSchedule = iqamaTime != null && iqamaTime.isAfter(now) && st?.iqamaCheckedIn != true,
            )

            scheduleOrCancel(
                context = context,
                alarmManager = alarmManager,
                requestCode = prayerIdx * 10 + 3,
                prayer = prayer,
                kind = AlertKind.MISSED_IQAMA,
                triggerAt = missedTime,
                shouldSchedule = missedTime != null &&
                    missedTime.isAfter(now) &&
                    st?.iqamaCheckedIn != true &&
                    st?.missedIqamaAck != true,
            )
        }
    }

    private fun scheduleOrCancel(
        context: Context,
        alarmManager: AlarmManager,
        requestCode: Int,
        prayer: String,
        kind: AlertKind,
        triggerAt: ZonedDateTime?,
        shouldSchedule: Boolean,
    ) {
        val intent = Intent(context, PrayerAlarmReceiver::class.java).apply {
            putExtra(EXTRA_PRAYER, prayer)
            putExtra(EXTRA_KIND, kind.wireName)
            putExtra(EXTRA_EVENT_TIME, triggerAt?.toString() ?: "")
        }
        val pi = PendingIntent.getBroadcast(
            context,
            requestCode,
            intent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )

        if (!shouldSchedule || triggerAt == null) {
            alarmManager.cancel(pi)
            return
        }

        val triggerMillis = triggerAt.toInstant().toEpochMilli()
        val canExact = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            alarmManager.canScheduleExactAlarms()
        } else {
            true
        }

        try {
            if (canExact) {
                alarmManager.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerMillis, pi)
            } else {
                alarmManager.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerMillis, pi)
            }
        } catch (_: SecurityException) {
            alarmManager.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerMillis, pi)
        }
    }
}
