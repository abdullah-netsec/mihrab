package com.mihrab.app.notifications

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationCompat
import com.mihrab.app.MainActivity
import com.mihrab.app.R
import com.mihrab.app.data.AlertStateManager
import com.mihrab.app.model.AlertKind
import com.mihrab.app.model.PRAYER_NAMES
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale

class PrayerAlarmReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val prayer = intent.getStringExtra(PrayerAlarmScheduler.EXTRA_PRAYER) ?: return
        val kind = AlertKind.fromWire(intent.getStringExtra(PrayerAlarmScheduler.EXTRA_KIND))
        val timeRaw = intent.getStringExtra(PrayerAlarmScheduler.EXTRA_EVENT_TIME)
        val formattedTime = try {
            if (!timeRaw.isNullOrBlank()) {
                ZonedDateTime.parse(timeRaw).format(DateTimeFormatter.ofPattern("h:mm a", Locale.US))
            } else {
                ""
            }
        } catch (_: Exception) {
            ""
        }

        val stateManager = AlertStateManager(context)
        val st = stateManager.prayers[prayer]
        val shouldSuppress = when (kind) {
            AlertKind.ADHAN -> st?.adhanCheckedIn == true
            AlertKind.IQAMA -> st?.iqamaCheckedIn == true
            AlertKind.MISSED_IQAMA -> st?.iqamaCheckedIn == true || st?.missedIqamaAck == true
        }
        if (shouldSuppress) return

        postAlertNotification(context, prayer, kind, formattedTime)
    }

    companion object {
        private const val CH_ADHAN = "mihrab_adhan"
        private const val CH_IQAMA = "mihrab_iqama"
        private const val CH_MISSED = "mihrab_missed"

        fun ensureChannels(context: Context) {
            val mgr = context.getSystemService(NotificationManager::class.java) ?: return
            val specs = listOf(
                Triple(CH_ADHAN, "Adhan Alerts", NotificationManager.IMPORTANCE_HIGH),
                Triple(CH_IQAMA, "Iqama Reminders", NotificationManager.IMPORTANCE_HIGH),
                Triple(CH_MISSED, "Missed Iqama Alerts", NotificationManager.IMPORTANCE_HIGH),
            )
            for ((id, name, importance) in specs) {
                if (mgr.getNotificationChannel(id) == null) {
                    mgr.createNotificationChannel(NotificationChannel(id, name, importance))
                }
            }
        }

        fun postAlertNotification(
            context: Context,
            prayer: String,
            kind: AlertKind,
            formattedTime: String,
        ) {
            ensureChannels(context)
            val mgr = context.getSystemService(NotificationManager::class.java) ?: return

            val (channelId, title, body) = when (kind) {
                AlertKind.MISSED_IQAMA -> Triple(
                    CH_MISSED,
                    "Missed Iqama: $prayer",
                    "You missed $prayer Iqama${if (formattedTime.isNotEmpty()) " ($formattedTime)" else ""}. Open Mihrab to acknowledge.",
                )
                AlertKind.IQAMA -> Triple(
                    CH_IQAMA,
                    "$prayer Iqama Time",
                    "$prayer Iqama is now${if (formattedTime.isNotEmpty()) " ($formattedTime)" else ""}. Open Mihrab to check in.",
                )
                AlertKind.ADHAN -> Triple(
                    CH_ADHAN,
                    "$prayer Prayer Time (Adhan)",
                    "It is time for $prayer${if (formattedTime.isNotEmpty()) " ($formattedTime)" else ""}. Open Mihrab to check in.",
                )
            }

            val openIntent = Intent(context, MainActivity::class.java).apply {
                flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
                putExtra(PrayerAlarmScheduler.EXTRA_PRAYER, prayer)
                putExtra(PrayerAlarmScheduler.EXTRA_KIND, kind.wireName)
            }
            val reqCode = 3000 + PRAYER_NAMES.indexOf(prayer).coerceAtLeast(0) * 10 + kind.ordinal
            val pending = PendingIntent.getActivity(
                context,
                reqCode,
                openIntent,
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
            )

            val notification = NotificationCompat.Builder(context, channelId)
                .setSmallIcon(R.mipmap.ic_launcher)
                .setContentTitle(title)
                .setContentText(body)
                .setStyle(NotificationCompat.BigTextStyle().bigText(body))
                .setPriority(NotificationCompat.PRIORITY_HIGH)
                .setCategory(NotificationCompat.CATEGORY_ALARM)
                .setAutoCancel(true)
                .setContentIntent(pending)
                .build()

            mgr.notify(reqCode, notification)
        }
    }
}
