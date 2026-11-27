package com.mihrab.app.audio

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.media.AudioAttributes
import android.media.MediaPlayer
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import com.mihrab.app.MainActivity
import com.mihrab.app.R
import com.mihrab.app.model.RADIO_STATION_NAME
import com.mihrab.app.model.RIYADH_QURAN_RADIO_URL
import com.mihrab.app.model.RadioStatus
import com.mihrab.app.model.RadioUiState
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.atomic.AtomicInteger

class QuranRadioService : Service() {
    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private var streamJob: Job? = null
    private var mediaPlayer: MediaPlayer? = null
    private val sessionCounter = AtomicInteger(0)

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        ensureChannel()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_START -> {
                val vol = intent.getIntExtra(EXTRA_VOLUME, _uiState.value.volume).coerceIn(0, 100)
                val muted = intent.getBooleanExtra(EXTRA_MUTED, _uiState.value.muted)
                val url = intent.getStringExtra(EXTRA_STREAM_URL)?.takeIf { it.isNotBlank() } ?: currentStreamUrl
                val stationName = intent.getStringExtra(EXTRA_STATION_NAME)?.takeIf { it.isNotBlank() } ?: currentStationName
                currentStreamUrl = url
                currentStationName = stationName
                startForegroundCompat(buildNotification("Connecting to $stationName\u2026"))
                startStreaming(vol, muted, url, stationName, forceRestart = false)
            }
            ACTION_SET_STATION -> {
                val url = intent.getStringExtra(EXTRA_STREAM_URL)?.takeIf { it.isNotBlank() } ?: currentStreamUrl
                val stationName = intent.getStringExtra(EXTRA_STATION_NAME)?.takeIf { it.isNotBlank() } ?: currentStationName
                val urlChanged = url != currentStreamUrl
                currentStreamUrl = url
                currentStationName = stationName
                if (_uiState.value.isActive && urlChanged) {
                    startForegroundCompat(buildNotification("Connecting to $stationName\u2026"))
                    startStreaming(_uiState.value.volume, _uiState.value.muted, url, stationName, forceRestart = true)
                } else if (_uiState.value.status == RadioStatus.PLAYING) {
                    _uiState.value = _uiState.value.copy(detail = stationName)
                    updateNotification("Live \u00b7 $stationName")
                } else if (!_uiState.value.isActive) {
                    _uiState.value = _uiState.value.copy(detail = stationName)
                }
            }
            ACTION_UPDATE_AUDIO -> {
                val vol = intent.getIntExtra(EXTRA_VOLUME, _uiState.value.volume).coerceIn(0, 100)
                val muted = intent.getBooleanExtra(EXTRA_MUTED, _uiState.value.muted)
                updateVolumeInternal(vol, muted)
            }
            ACTION_STOP -> {
                stopStreaming()
                stopForeground(STOP_FOREGROUND_REMOVE)
                stopSelf()
            }
        }
        return START_NOT_STICKY
    }

    override fun onDestroy() {
        stopStreaming()
        serviceScope.cancel()
        super.onDestroy()
    }

    private fun startForegroundCompat(notification: Notification) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(
                NOTIFICATION_ID,
                notification,
                ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK,
            )
        } else {
            startForeground(NOTIFICATION_ID, notification)
        }
    }

    private fun startStreaming(
        volume: Int,
        muted: Boolean,
        targetUrl: String,
        stationName: String,
        forceRestart: Boolean,
    ) {
        if (!forceRestart && _uiState.value.isActive) {
            updateVolumeInternal(volume, muted)
            return
        }
        val sessionId = sessionCounter.incrementAndGet()
        streamJob?.cancel()
        releasePlayer()
        _uiState.value = RadioUiState(
            status = RadioStatus.CONNECTING,
            detail = "Connecting to $stationName\u2026",
            volume = volume,
            muted = muted,
        )
        updateNotification("Connecting to $stationName\u2026")

        streamJob = serviceScope.launch {
            var everPlayed = false
            val delays = longArrayOf(2000L, 4000L, 8000L)
            var retryIdx = 0

            while (isActive && sessionCounter.get() == sessionId) {
                val resolvedUrl = resolveRedirectUrl(targetUrl)
                if (!isActive || sessionCounter.get() != sessionId) return@launch

                if (resolvedUrl == null) {
                    if (!everPlayed || retryIdx >= delays.size) {
                        setStoppedOrError(
                            sessionId,
                            RadioStatus.ERROR,
                            "Could not connect \u00b7 tap Play to retry",
                        )
                        return@launch
                    }
                    val waitMs = delays[retryIdx++]
                    _uiState.value = _uiState.value.copy(
                        status = RadioStatus.RECONNECTING,
                        detail = "Reconnecting to stream\u2026",
                    )
                    updateNotification("Reconnecting to stream\u2026")
                    delay(waitMs)
                    continue
                }

                val sessionResult = playSingleSession(sessionId, resolvedUrl) {
                    everPlayed = true
                    retryIdx = 0
                    _uiState.value = _uiState.value.copy(
                        status = RadioStatus.PLAYING,
                        detail = stationName,
                    )
                    updateNotification("Live \u00b7 $stationName")
                }

                if (!isActive || sessionCounter.get() != sessionId || sessionResult == SessionEnd.STOPPED) {
                    return@launch
                }

                if (everPlayed && retryIdx < delays.size) {
                    val waitMs = delays[retryIdx++]
                    _uiState.value = _uiState.value.copy(
                        status = RadioStatus.RECONNECTING,
                        detail = "Reconnecting to stream\u2026",
                    )
                    updateNotification("Reconnecting to stream\u2026")
                    delay(waitMs)
                    continue
                }

                setStoppedOrError(
                    sessionId,
                    RadioStatus.ERROR,
                    "Could not connect \u00b7 tap Play to retry",
                )
                return@launch
            }
        }
    }

    private enum class SessionEnd { STOPPED, FAILED }

    private suspend fun playSingleSession(
        sessionId: Int,
        streamUrl: String,
        onPlaying: () -> Unit,
    ): SessionEnd = withContext(Dispatchers.Main.immediate) {
        releasePlayer()
        val deferred = kotlinx.coroutines.CompletableDeferred<SessionEnd>()
        val player = MediaPlayer()
        mediaPlayer = player

        try {
            player.setAudioAttributes(
                AudioAttributes.Builder()
                    .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                    .setUsage(AudioAttributes.USAGE_MEDIA)
                    .build(),
            )
            player.setOnPreparedListener { mp ->
                if (sessionCounter.get() != sessionId) {
                    mp.release()
                    if (!deferred.isCompleted) deferred.complete(SessionEnd.STOPPED)
                    return@setOnPreparedListener
                }
                applyPlayerVolume(mp, _uiState.value.effectiveVolume)
                mp.start()
                onPlaying()
            }
            player.setOnErrorListener { _, _, _ ->
                if (!deferred.isCompleted) deferred.complete(SessionEnd.FAILED)
                true
            }
            player.setOnCompletionListener {
                if (!deferred.isCompleted) deferred.complete(SessionEnd.FAILED)
            }
            withContext(Dispatchers.IO) {
                player.setDataSource(streamUrl)
            }
            player.prepareAsync()
            deferred.await()
        } catch (_: Exception) {
            SessionEnd.FAILED
        } finally {
            if (mediaPlayer === player) {
                releasePlayer()
            } else {
                try {
                    player.release()
                } catch (_: Exception) {
                }
            }
        }
    }

    private fun setStoppedOrError(sessionId: Int, status: RadioStatus, detail: String) {
        if (sessionCounter.get() != sessionId) return
        _uiState.value = _uiState.value.copy(status = status, detail = detail)
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    private fun stopStreaming() {
        sessionCounter.incrementAndGet()
        streamJob?.cancel()
        streamJob = null
        releasePlayer()
        _uiState.value = _uiState.value.copy(
            status = RadioStatus.STOPPED,
            detail = currentStationName,
        )
    }

    private fun updateVolumeInternal(volume: Int, muted: Boolean) {
        val clamped = volume.coerceIn(0, 100)
        _uiState.value = _uiState.value.copy(volume = clamped, muted = muted)
        mediaPlayer?.let { applyPlayerVolume(it, if (muted) 0 else clamped) }
    }

    private fun applyPlayerVolume(player: MediaPlayer, effectiveVolume: Int) {
        val f = (effectiveVolume.coerceIn(0, 100)) / 100f
        try {
            player.setVolume(f, f)
        } catch (_: Exception) {
        }
    }

    private fun releasePlayer() {
        val p = mediaPlayer
        mediaPlayer = null
        if (p != null) {
            try {
                if (p.isPlaying) p.stop()
            } catch (_: Exception) {
            }
            try {
                p.release()
            } catch (_: Exception) {
            }
        }
    }

    private suspend fun resolveRedirectUrl(url: String): String? = withContext(Dispatchers.IO) {
        var current = url
        repeat(5) {
            var conn: HttpURLConnection? = null
            try {
                conn = (URL(current).openConnection() as HttpURLConnection).apply {
                    instanceFollowRedirects = false
                    connectTimeout = 7000
                    readTimeout = 7000
                    setRequestProperty("User-Agent", "Mozilla/5.0")
                }
                val code = conn.responseCode
                if (code in 300..399) {
                    val loc = conn.getHeaderField("Location") ?: return@withContext current
                    current = URL(URL(current), loc).toString()
                } else {
                    return@withContext current
                }
            } catch (_: Exception) {
                return@withContext null
            } finally {
                conn?.disconnect()
            }
        }
        current
    }

    private fun ensureChannel() {
        val mgr = getSystemService(NotificationManager::class.java) ?: return
        if (mgr.getNotificationChannel(CHANNEL_ID) == null) {
            val ch = NotificationChannel(
                CHANNEL_ID,
                "Holy Quran Radio",
                NotificationManager.IMPORTANCE_LOW,
            ).apply {
                description = "Live regional Holy Quran Radio playback controls"
                setShowBadge(false)
            }
            mgr.createNotificationChannel(ch)
        }
    }

    private fun updateNotification(text: String) {
        val mgr = getSystemService(NotificationManager::class.java) ?: return
        mgr.notify(NOTIFICATION_ID, buildNotification(text))
    }

    private fun buildNotification(contentText: String): Notification {
        val openIntent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        val openPending = PendingIntent.getActivity(
            this,
            0,
            openIntent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        val stopIntent = Intent(this, QuranRadioService::class.java).apply {
            action = ACTION_STOP
        }
        val stopPending = PendingIntent.getService(
            this,
            1,
            stopIntent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )

        return NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(R.mipmap.ic_launcher)
            .setContentTitle("Mihrab \u00b7 Quran Radio")
            .setContentText(contentText)
            .setContentIntent(openPending)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .addAction(0, "Stop", stopPending)
            .build()
    }

    companion object {
        private const val CHANNEL_ID = "mihrab_radio"
        private const val NOTIFICATION_ID = 2001

        const val ACTION_START = "com.mihrab.app.radio.START"
        const val ACTION_STOP = "com.mihrab.app.radio.STOP"
        const val ACTION_UPDATE_AUDIO = "com.mihrab.app.radio.UPDATE_AUDIO"
        const val ACTION_SET_STATION = "com.mihrab.app.radio.SET_STATION"
        const val EXTRA_VOLUME = "volume"
        const val EXTRA_MUTED = "muted"
        const val EXTRA_STREAM_URL = "stream_url"
        const val EXTRA_STATION_NAME = "station_name"

        @Volatile
        private var currentStreamUrl: String = RIYADH_QURAN_RADIO_URL

        @Volatile
        private var currentStationName: String = RADIO_STATION_NAME

        private val _uiState = MutableStateFlow(RadioUiState())
        val uiState: StateFlow<RadioUiState> = _uiState.asStateFlow()

        fun setStation(context: Context, streamUrl: String, stationName: String) {
            val urlChanged = streamUrl != currentStreamUrl
            currentStreamUrl = streamUrl
            currentStationName = stationName
            if (!_uiState.value.isActive) {
                _uiState.value = _uiState.value.copy(detail = stationName)
                return
            }
            if (urlChanged || _uiState.value.detail != stationName) {
                val intent = Intent(context, QuranRadioService::class.java).apply {
                    action = ACTION_SET_STATION
                    putExtra(EXTRA_STREAM_URL, streamUrl)
                    putExtra(EXTRA_STATION_NAME, stationName)
                }
                context.startService(intent)
            }
        }

        fun start(
            context: Context,
            volume: Int,
            muted: Boolean,
            streamUrl: String = currentStreamUrl,
            stationName: String = currentStationName,
        ) {
            currentStreamUrl = streamUrl
            currentStationName = stationName
            _uiState.value = _uiState.value.copy(volume = volume.coerceIn(0, 100), muted = muted)
            val intent = Intent(context, QuranRadioService::class.java).apply {
                action = ACTION_START
                putExtra(EXTRA_VOLUME, volume.coerceIn(0, 100))
                putExtra(EXTRA_MUTED, muted)
                putExtra(EXTRA_STREAM_URL, streamUrl)
                putExtra(EXTRA_STATION_NAME, stationName)
            }
            ContextCompat.startForegroundService(context, intent)
        }

        fun stop(context: Context) {
            if (_uiState.value.isActive) {
                val intent = Intent(context, QuranRadioService::class.java).apply {
                    action = ACTION_STOP
                }
                context.startService(intent)
            } else {
                _uiState.value = _uiState.value.copy(
                    status = RadioStatus.STOPPED,
                    detail = currentStationName,
                )
            }
        }

        fun updateAudio(context: Context, volume: Int, muted: Boolean) {
            val clamped = volume.coerceIn(0, 100)
            _uiState.value = _uiState.value.copy(volume = clamped, muted = muted)
            if (_uiState.value.isActive) {
                val intent = Intent(context, QuranRadioService::class.java).apply {
                    action = ACTION_UPDATE_AUDIO
                    putExtra(EXTRA_VOLUME, clamped)
                    putExtra(EXTRA_MUTED, muted)
                }
                context.startService(intent)
            }
        }
    }
}
