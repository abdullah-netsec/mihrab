package com.mihrab.app

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.core.content.ContextCompat
import androidx.lifecycle.lifecycleScope
import com.mihrab.app.audio.PrayerAlertController
import com.mihrab.app.audio.QuranRadioService
import com.mihrab.app.data.AlertStateManager
import com.mihrab.app.data.BroadcastDirectory
import com.mihrab.app.data.ConfigStore
import com.mihrab.app.data.DeviceLocationHelper
import com.mihrab.app.data.PrayerRepository
import com.mihrab.app.model.ActiveAlert
import com.mihrab.app.model.AlertKind
import com.mihrab.app.model.BroadcastStation
import com.mihrab.app.model.DayPrayerSchedule
import com.mihrab.app.model.MihrabConfig
import com.mihrab.app.notifications.PrayerAlarmReceiver
import com.mihrab.app.notifications.PrayerAlarmScheduler
import com.mihrab.app.ui.MainScreen
import com.mihrab.app.ui.SettingsScreen
import com.mihrab.app.ui.theme.MihrabTheme
import com.mihrab.app.ui.theme.getMihrabPalette
import com.mihrab.app.ui.theme.nextMihrabThemeKey
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale

class MainActivity : ComponentActivity() {
    private lateinit var configStore: ConfigStore
    private lateinit var repository: PrayerRepository
    private lateinit var stateManager: AlertStateManager
    private lateinit var alertController: PrayerAlertController

    private var config by mutableStateOf(MihrabConfig())
    private var now by mutableStateOf(ZonedDateTime.now())
    private var schedule by mutableStateOf<DayPrayerSchedule?>(null)
    private var tomorrowSchedule by mutableStateOf<DayPrayerSchedule?>(null)
    private var activeAlert by mutableStateOf<ActiveAlert?>(null)
    private var showCheckInModal by mutableStateOf(false)
    private var showSettings by mutableStateOf(false)
    private var stateVersion by mutableIntStateOf(0)

    private val permissionLauncher =
        registerForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { results ->
            val locationGranted = results[Manifest.permission.ACCESS_COARSE_LOCATION] == true
            if (locationGranted && config.autoLocation) {
                lifecycleScope.launch {
                    refreshDeviceLocation(forceScheduleReload = true)
                }
            }
        }

    private fun currentStation(): BroadcastStation =
        BroadcastDirectory.resolveStation(config.city, config.country)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        configStore = ConfigStore(this)
        repository = PrayerRepository(this)
        stateManager = AlertStateManager(this)
        alertController = PrayerAlertController(this)

        val firstLaunch = !configStore.hasSavedConfig()
        config = configStore.load()
        val initialStation = currentStation()
        QuranRadioService.setStation(this, initialStation.url, initialStation.name)
        applyEdgeToEdge(config.theme)

        requestPermissionsIfNeeded()
        PrayerAlarmReceiver.ensureChannels(this)

        lifecycleScope.launch {
            if (firstLaunch || config.autoLocation) {
                refreshDeviceLocation(forceScheduleReload = false)
                if (firstLaunch && !configStore.hasSavedConfig()) {
                    configStore.save(config)
                }
            }
            loadSchedule(boot = true, forceRefresh = false)
            handleIntentAlert(intent)
        }

        lifecycleScope.launch {
            while (isActive) {
                tick()
                delay(1000L)
            }
        }

        setContent {
            val radioState by QuranRadioService.uiState.collectAsState()
            MihrabTheme(themeKey = config.theme) {
                if (showSettings) {
                    SettingsScreen(
                        initialConfig = config,
                        repository = repository,
                        onSave = { newCfg ->
                            config = newCfg
                            configStore.save(newCfg)
                            val st = currentStation()
                            QuranRadioService.setStation(this, st.url, st.name)
                            applyEdgeToEdge(newCfg.theme)
                            showSettings = false
                            lifecycleScope.launch {
                                repository.clearCache()
                                loadSchedule(boot = false, forceRefresh = true)
                            }
                        },
                        onCancel = { showSettings = false },
                        onTestAlert = { kind -> triggerTestAlert(kind) },
                    )
                } else {
                    MainScreen(
                        config = config,
                        now = now,
                        schedule = schedule,
                        tomorrowSchedule = tomorrowSchedule,
                        stateManager = stateManager,
                        stateVersion = stateVersion,
                        activeAlert = activeAlert,
                        showCheckInModal = showCheckInModal,
                        radioState = radioState,
                        onCycleTheme = {
                            val next = nextMihrabThemeKey(config.theme)
                            config = config.copy(theme = next)
                            configStore.save(config)
                            applyEdgeToEdge(next)
                        },
                        onOpenSettings = { showSettings = true },
                        onRefreshSchedule = {
                            lifecycleScope.launch {
                                repository.clearCache()
                                loadSchedule(boot = false, forceRefresh = true)
                            }
                        },
                        onCheckIn = { alert -> handleCheckIn(alert) },
                        onOpenCheckInPopup = { showCheckInModal = true },
                        onDismissModalOnly = { showCheckInModal = false },
                        onToggleRadio = {
                            val currentlyActive = QuranRadioService.uiState.value.isActive
                            if (currentlyActive) {
                                alertController.onManualRadioStop()
                                QuranRadioService.stop(this)
                            } else {
                                val st = currentStation()
                                alertController.onManualRadioPlay(activeAlert?.kind)
                                QuranRadioService.start(
                                    this,
                                    config.radioVolume,
                                    config.radioMuted,
                                    st.url,
                                    st.name,
                                )
                            }
                        },
                        onToggleRadioMute = {
                            val nextMuted = !config.radioMuted
                            config = config.copy(radioMuted = nextMuted)
                            configStore.save(config)
                            QuranRadioService.updateAudio(this, config.radioVolume, nextMuted)
                        },
                        onRadioVolumeChange = { newVol ->
                            val clamped = newVol.coerceIn(0, 100)
                            val unmuted = if (clamped > 0 && config.radioMuted) false else config.radioMuted
                            config = config.copy(radioVolume = clamped, radioMuted = unmuted)
                            configStore.save(config)
                            QuranRadioService.updateAudio(this, clamped, unmuted)
                        },
                    )
                }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleIntentAlert(intent)
    }

    override fun onDestroy() {
        alertController.stopSoundOnly()
        super.onDestroy()
    }

    private fun applyEdgeToEdge(themeKey: String) {
        val palette = getMihrabPalette(themeKey)
        if (palette.isDark) {
            enableEdgeToEdge(
                statusBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),
                navigationBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),
            )
        } else {
            enableEdgeToEdge(
                statusBarStyle = SystemBarStyle.light(
                    android.graphics.Color.TRANSPARENT,
                    android.graphics.Color.TRANSPARENT,
                ),
                navigationBarStyle = SystemBarStyle.light(
                    android.graphics.Color.TRANSPARENT,
                    android.graphics.Color.TRANSPARENT,
                ),
            )
        }
    }

    private fun requestPermissionsIfNeeded() {
        val needed = mutableListOf<String>()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS)
                != PackageManager.PERMISSION_GRANTED
            ) {
                needed.add(Manifest.permission.POST_NOTIFICATIONS)
            }
        }
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.ACCESS_COARSE_LOCATION)
            != PackageManager.PERMISSION_GRANTED
        ) {
            needed.add(Manifest.permission.ACCESS_COARSE_LOCATION)
        }
        if (needed.isNotEmpty()) {
            permissionLauncher.launch(needed.toTypedArray())
        }
    }

    private suspend fun refreshDeviceLocation(forceScheduleReload: Boolean) {
        val detected = DeviceLocationHelper.detectLocation(this, repository) ?: return
        val newCity = detected.city.ifBlank { config.city }
        val newCountry = detected.country.ifBlank { config.country }
        val moved = kotlin.math.abs(detected.lat - config.lat) > 0.1 ||
            kotlin.math.abs(detected.lon - config.lon) > 0.1
        val cityChanged = !newCity.equals(config.city, ignoreCase = true) ||
            !newCountry.equals(config.country, ignoreCase = true)
        if (!moved && !cityChanged && configStore.hasSavedConfig()) {
            return
        }
        val recMethod = BroadcastDirectory.recommendedMethodForCountry(newCountry)
        config = config.copy(
            city = newCity,
            country = newCountry,
            lat = detected.lat,
            lon = detected.lon,
            method = recMethod,
        )
        configStore.save(config)
        val st = currentStation()
        QuranRadioService.setStation(this, st.url, st.name)
        if (forceScheduleReload) {
            repository.clearCache()
            loadSchedule(boot = false, forceRefresh = true)
        }
    }

    private suspend fun loadSchedule(boot: Boolean, forceRefresh: Boolean) {
        val currentNow = ZonedDateTime.now(ZoneId.systemDefault())
        val today = currentNow.toLocalDate()
        val loaded = repository.getSchedule(today, config, ZoneId.systemDefault(), forceRefresh)
        val loadedTomorrow = repository.getSchedule(today.plusDays(1), config, ZoneId.systemDefault(), forceRefresh)
        schedule = loaded
        tomorrowSchedule = loadedTomorrow
        stateManager.ensureDate(loaded.date)
        if (boot) {
            stateManager.markExpiredPastPrayersOnBoot(loaded, currentNow, config.missedIqamaGraceMinutes)
        }
        stateVersion++
        PrayerAlarmScheduler.scheduleDay(this, loaded, config, stateManager, currentNow)
    }

    private suspend fun tick() {
        val currentNow = ZonedDateTime.now(ZoneId.systemDefault())
        now = currentNow
        val currentSched = schedule
        if (currentSched == null || currentSched.date != LocalDate.now()) {
            loadSchedule(boot = false, forceRefresh = false)
            return
        }

        val (evaluatedActive, newlyTriggered) = stateManager.evaluate(
            currentSched,
            currentNow,
            config.missedIqamaGraceMinutes,
        )
        if (newlyTriggered.isNotEmpty()) {
            stateVersion++
            triggerAlertUiAndSound(newlyTriggered.last(), postNotification = true)
        } else if (evaluatedActive != null && (
                activeAlert == null ||
                    (!activeAlert!!.isTest &&
                        (activeAlert!!.prayer != evaluatedActive.prayer || activeAlert!!.kind != evaluatedActive.kind))
                )
        ) {
            triggerAlertUiAndSound(evaluatedActive, postNotification = false)
        }
    }

    private fun triggerAlertUiAndSound(alert: ActiveAlert, postNotification: Boolean) {
        activeAlert = alert
        showCheckInModal = true
        alertController.onAlertTriggered(alert.kind, config.beepIntervalSec, currentStation())
        if (postNotification) {
            val formatted = alert.eventTime.format(DateTimeFormatter.ofPattern("h:mm a", Locale.US))
            PrayerAlarmReceiver.postAlertNotification(this, alert.prayer, alert.kind, formatted)
        }
    }

    private fun triggerTestAlert(kind: AlertKind) {
        val currentNow = ZonedDateTime.now(ZoneId.systemDefault())
        val testAlert = ActiveAlert("Dhuhr", kind, currentNow, isTest = true)
        showSettings = false
        triggerAlertUiAndSound(testAlert, postNotification = true)
    }

    private fun handleCheckIn(alert: ActiveAlert) {
        if (!alert.isTest) {
            stateManager.checkIn(alert.prayer, alert.kind)
            stateVersion++
            schedule?.let {
                PrayerAlarmScheduler.scheduleDay(this, it, config, stateManager, ZonedDateTime.now())
            }
        }
        clearActiveAlert()
    }

    private fun clearActiveAlert() {
        activeAlert = null
        showCheckInModal = false
        alertController.onAlertCleared(config.radioVolume, config.radioMuted, currentStation())
    }

    private fun handleIntentAlert(intent: Intent?) {
        val prayer = intent?.getStringExtra(PrayerAlarmScheduler.EXTRA_PRAYER) ?: return
        val kind = AlertKind.fromWire(intent.getStringExtra(PrayerAlarmScheduler.EXTRA_KIND))
        val sched = schedule
        val eventTime = when {
            sched != null && kind == AlertKind.ADHAN -> sched.adhan[prayer]
            sched != null -> sched.iqama[prayer]
            else -> null
        } ?: ZonedDateTime.now()
        triggerAlertUiAndSound(ActiveAlert(prayer, kind, eventTime), postNotification = false)
    }
}
