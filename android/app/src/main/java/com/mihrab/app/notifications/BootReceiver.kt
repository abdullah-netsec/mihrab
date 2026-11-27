package com.mihrab.app.notifications

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.mihrab.app.data.AlertStateManager
import com.mihrab.app.data.ConfigStore
import com.mihrab.app.data.PrayerRepository
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZonedDateTime

class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val pendingResult = goAsync()
        CoroutineScope(Dispatchers.IO).launch {
            try {
                val config = ConfigStore(context).load()
                val repo = PrayerRepository(context)
                val stateMgr = AlertStateManager(context)
                val now = ZonedDateTime.now(ZoneId.systemDefault())
                val schedule = repo.getSchedule(LocalDate.now(), config, ZoneId.systemDefault())
                stateMgr.markExpiredPastPrayersOnBoot(schedule, now, config.missedIqamaGraceMinutes)
                PrayerAlarmScheduler.scheduleDay(context, schedule, config, stateMgr, now)
            } catch (_: Exception) {
            } finally {
                pendingResult.finish()
            }
        }
    }
}
