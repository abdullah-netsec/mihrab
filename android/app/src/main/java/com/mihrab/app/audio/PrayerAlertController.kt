package com.mihrab.app.audio

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import android.media.MediaPlayer
import com.mihrab.app.R
import com.mihrab.app.model.AlertKind
import com.mihrab.app.model.BroadcastStation
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.net.HttpURLConnection
import java.net.URL
import kotlin.math.PI
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt
import kotlin.math.sin

class PrayerAlertController(private val context: Context) {
    private val appContext = context.applicationContext
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    private var alertJob: Job? = null
    private var activeMediaPlayer: MediaPlayer? = null
    private var activeTrack: AudioTrack? = null

    var pausedForAlert: Boolean = false
        private set
    var adhanReusedRadio: Boolean = false
        private set

    fun onAlertTriggered(kind: AlertKind, intervalSec: Double, station: BroadcastStation) {
        val radioState = QuranRadioService.uiState.value
        if (kind == AlertKind.ADHAN) {
            if (station.supportsLiveAdhan && radioState.isAudible) {
                adhanReusedRadio = true
                stopSoundOnly()
                return
            }
            adhanReusedRadio = false
            if (radioState.isActive) {
                pausedForAlert = true
                QuranRadioService.stop(appContext)
            }
            startAdhanOrChime(intervalSec, station)
            return
        }

        adhanReusedRadio = false
        if (radioState.isActive) {
            pausedForAlert = true
            QuranRadioService.stop(appContext)
        }
        startChimeLoop(kind, intervalSec)
    }

    fun onAlertCleared(resumeVolume: Int, resumeMuted: Boolean, station: BroadcastStation): Boolean {
        stopSoundOnly()
        adhanReusedRadio = false
        if (pausedForAlert) {
            pausedForAlert = false
            QuranRadioService.start(appContext, resumeVolume, resumeMuted, station.url, station.name)
            return true
        }
        return false
    }

    fun onManualRadioPlay(activeAlertKind: AlertKind?) {
        pausedForAlert = false
        if (activeAlertKind == AlertKind.ADHAN) {
            stopSoundOnly()
            adhanReusedRadio = true
        }
    }

    fun onManualRadioStop() {
        pausedForAlert = false
        adhanReusedRadio = false
    }

    fun stopSoundOnly() {
        alertJob?.cancel()
        alertJob = null
        releaseMediaPlayer()
        releaseAudioTrack()
    }

    private fun startAdhanOrChime(intervalSec: Double, station: BroadcastStation) {
        stopSoundOnly()
        alertJob = scope.launch {
            if (station.supportsLiveAdhan) {
                val streamPlayed = tryPlayLiveStreamForAdhan(station.url)
                if (streamPlayed || !isActive) return@launch
            }
            val rawPlayed = tryPlayLocalAdhanMp3()
            if (rawPlayed || !isActive) return@launch
            playRepeatingChimes(AlertKind.ADHAN, intervalSec)
        }
    }

    private fun startChimeLoop(kind: AlertKind, intervalSec: Double) {
        stopSoundOnly()
        alertJob = scope.launch {
            playRepeatingChimes(kind, intervalSec)
        }
    }

    private suspend fun tryPlayLiveStreamForAdhan(streamUrl: String): Boolean = withContext(Dispatchers.Main.immediate) {
        val resolved = resolveUrl(streamUrl) ?: return@withContext false
        val started = CompletableDeferred<Boolean>()
        val completed = CompletableDeferred<Unit>()
        val mp = MediaPlayer()
        activeMediaPlayer = mp
        try {
            mp.setAudioAttributes(
                AudioAttributes.Builder()
                    .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                    .setUsage(AudioAttributes.USAGE_ALARM)
                    .build(),
            )
            mp.setOnPreparedListener { player ->
                player.setVolume(1f, 1f)
                player.start()
                if (!started.isCompleted) started.complete(true)
            }
            mp.setOnErrorListener { _, _, _ ->
                if (!started.isCompleted) started.complete(false)
                if (!completed.isCompleted) completed.complete(Unit)
                true
            }
            mp.setOnCompletionListener {
                if (!completed.isCompleted) completed.complete(Unit)
            }
            withContext(Dispatchers.IO) {
                mp.setDataSource(resolved)
            }
            mp.prepareAsync()

            val timeoutJob = launch {
                delay(8000L)
                if (!started.isCompleted) started.complete(false)
            }
            val didStart = started.await()
            timeoutJob.cancel()
            if (!didStart) {
                releaseMediaPlayer()
                return@withContext false
            }
            completed.await()
            true
        } catch (_: Exception) {
            releaseMediaPlayer()
            false
        }
    }

    private suspend fun tryPlayLocalAdhanMp3(): Boolean = withContext(Dispatchers.Main.immediate) {
        val mp = MediaPlayer.create(appContext, R.raw.adhan) ?: return@withContext false
        activeMediaPlayer = mp
        val done = CompletableDeferred<Unit>()
        try {
            mp.setAudioAttributes(
                AudioAttributes.Builder()
                    .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                    .setUsage(AudioAttributes.USAGE_ALARM)
                    .build(),
            )
            mp.setOnCompletionListener {
                if (!done.isCompleted) done.complete(Unit)
            }
            mp.setOnErrorListener { _, _, _ ->
                if (!done.isCompleted) done.complete(Unit)
                true
            }
            mp.start()
            done.await()
            true
        } catch (_: Exception) {
            false
        } finally {
            releaseMediaPlayer()
        }
    }

    private suspend fun playRepeatingChimes(kind: AlertKind, intervalSec: Double) {
        val effectiveSec = if (kind == AlertKind.MISSED_IQAMA) {
            max(1.2, intervalSec * 0.55)
        } else {
            max(1.0, intervalSec)
        }
        val pcm = synthesizePatternPcm(kind)
        while (scope.isActive) {
            playPcmOnce(pcm)
            delay((effectiveSec * 1000.0).roundToInt().toLong())
        }
    }

    private suspend fun playPcmOnce(pcm: ShortArray) = withContext(Dispatchers.IO) {
        val sampleRate = 44100
        val track = AudioTrack.Builder()
            .setAudioAttributes(
                AudioAttributes.Builder()
                    .setUsage(AudioAttributes.USAGE_ALARM)
                    .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                    .build(),
            )
            .setAudioFormat(
                AudioFormat.Builder()
                    .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .setSampleRate(sampleRate)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO)
                    .build(),
            )
            .setTransferMode(AudioTrack.MODE_STATIC)
            .setBufferSizeInBytes(pcm.size * 2)
            .build()

        activeTrack = track
        try {
            track.write(pcm, 0, pcm.size)
            track.play()
            val durationMs = (pcm.size * 1000L) / sampleRate
            delay(durationMs + 40L)
        } catch (_: Exception) {
        } finally {
            if (activeTrack === track) activeTrack = null
            try {
                track.stop()
            } catch (_: Exception) {
            }
            try {
                track.release()
            } catch (_: Exception) {
            }
        }
    }

    private fun synthesizePatternPcm(kind: AlertKind): ShortArray {
        val (notes, gapMs) = when (kind) {
            AlertKind.MISSED_IQAMA -> listOf(1650 to 180, 950 to 180, 1650 to 180, 950 to 180, 1800 to 260) to 60
            AlertKind.IQAMA -> listOf(988 to 160, 1319 to 160, 1568 to 240) to 70
            AlertKind.ADHAN -> listOf(880 to 180, 1175 to 260) to 80
        }
        val sr = 44100
        val fadeSamples = (sr * 0.012).roundToInt()
        val gapSamples = (sr * gapMs) / 1000
        val totalSamples = notes.sumOf { (sr * it.second) / 1000 } + gapSamples * max(0, notes.size - 1)
        val out = ShortArray(totalSamples)
        var cursor = 0
        for ((idx, pair) in notes.withIndex()) {
            val (freq, durMs) = pair
            val nSamples = (sr * durMs) / 1000
            for (i in 0 until nSamples) {
                var env = 1.0
                if (i < fadeSamples) env = i.toDouble() / fadeSamples
                else if (i > nSamples - fadeSamples) env = max(0.0, (nSamples - i).toDouble() / fadeSamples)
                val v = (14000.0 * env * sin(2.0 * PI * freq * i / sr)).roundToInt()
                out[cursor++] = min(Short.MAX_VALUE.toInt(), max(Short.MIN_VALUE.toInt(), v)).toShort()
            }
            if (idx < notes.size - 1) {
                cursor += gapSamples
            }
        }
        return out
    }

    private suspend fun resolveUrl(url: String): String? = withContext(Dispatchers.IO) {
        var conn: HttpURLConnection? = null
        try {
            conn = (URL(url).openConnection() as HttpURLConnection).apply {
                instanceFollowRedirects = true
                connectTimeout = 6000
                readTimeout = 6000
                setRequestProperty("User-Agent", "Mozilla/5.0")
            }
            conn.responseCode
            conn.url.toString()
        } catch (_: Exception) {
            null
        } finally {
            conn?.disconnect()
        }
    }

    private fun releaseMediaPlayer() {
        val mp = activeMediaPlayer
        activeMediaPlayer = null
        if (mp != null) {
            try {
                if (mp.isPlaying) mp.stop()
            } catch (_: Exception) {
            }
            try {
                mp.release()
            } catch (_: Exception) {
            }
        }
    }

    private fun releaseAudioTrack() {
        val t = activeTrack
        activeTrack = null
        if (t != null) {
            try {
                t.stop()
            } catch (_: Exception) {
            }
            try {
                t.release()
            } catch (_: Exception) {
            }
        }
    }
}
