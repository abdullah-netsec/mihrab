package com.mihrab.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material.icons.rounded.PlayArrow
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Settings
import androidx.compose.material.icons.rounded.Stop
import androidx.compose.material.icons.rounded.VolumeOff
import androidx.compose.material.icons.rounded.VolumeUp
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathOperation
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.mihrab.app.data.AlertStateManager
import com.mihrab.app.model.ActiveAlert
import com.mihrab.app.model.AlertKind
import com.mihrab.app.model.DISPLAY_NAMES
import com.mihrab.app.model.DayPrayerSchedule
import com.mihrab.app.model.MihrabConfig
import com.mihrab.app.model.NextEvent
import com.mihrab.app.model.RadioStatus
import com.mihrab.app.model.RadioUiState
import com.mihrab.app.ui.theme.LocalMihrabPalette
import com.mihrab.app.ui.theme.MihrabPalette
import java.time.Duration
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale
import kotlin.math.max

private val CLOCK_TIME_FMT = DateTimeFormatter.ofPattern("h:mm:ss", Locale.US)
private val AMPM_FMT = DateTimeFormatter.ofPattern("a", Locale.US)
private val DATE_FMT = DateTimeFormatter.ofPattern("EEEE, dd MMM yyyy", Locale.US)
private val ROW_TIME_FMT = DateTimeFormatter.ofPattern("h:mm a", Locale.US)

@Composable
fun MihrabCrescentIcon(
    tint: Color,
    starTint: Color,
    modifier: Modifier = Modifier,
) {
    Canvas(modifier = modifier) {
        val s = size.minDimension
        val outer = Path().apply {
            addOval(androidx.compose.ui.geometry.Rect(s * 0.08f, s * 0.08f, s * 0.92f, s * 0.92f))
        }
        val cutout = Path().apply {
            addOval(androidx.compose.ui.geometry.Rect(s * 0.30f, -s * 0.06f, s * 1.06f, s * 0.72f))
        }
        val crescent = Path.combine(PathOperation.Difference, outer, cutout)
        drawPath(crescent, color = tint)
        drawCircle(color = starTint, radius = s * 0.085f, center = Offset(s * 0.74f, s * 0.28f))
    }
}

@Composable
fun MainScreen(
    config: MihrabConfig,
    now: ZonedDateTime,
    schedule: DayPrayerSchedule?,
    tomorrowSchedule: DayPrayerSchedule?,
    stateManager: AlertStateManager,
    stateVersion: Int,
    activeAlert: ActiveAlert?,
    showCheckInModal: Boolean,
    radioState: RadioUiState,
    onCycleTheme: () -> Unit,
    onOpenSettings: () -> Unit,
    onRefreshSchedule: () -> Unit,
    onCheckIn: (ActiveAlert) -> Unit,
    onOpenCheckInPopup: () -> Unit,
    onDismissModalOnly: () -> Unit,
    onToggleRadio: () -> Unit,
    onToggleRadioMute: () -> Unit,
    onRadioVolumeChange: (Int) -> Unit,
) {
    val p = LocalMihrabPalette.current
    val nextEvent = schedule?.let { AlertStateManager.findNextEvent(it, now, tomorrowSchedule) }
    val progress = schedule?.let { AlertStateManager.computeIntervalProgress(it, now, nextEvent) } ?: 0f

    // Force recomposition when stateVersion updates
    val currentVersion = stateVersion

    Surface(
        modifier = Modifier.fillMaxSize(),
        color = p.bgMain,
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .safeDrawingPadding()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            TopHeaderBar(
                palette = p,
                onCycleTheme = onCycleTheme,
                onRefreshSchedule = onRefreshSchedule,
                onOpenSettings = onOpenSettings,
            )

            ClockAndDateSection(
                palette = p,
                now = now,
                hijriDate = schedule?.hijriDate.orEmpty(),
            )

            HeroCountdownCard(
                palette = p,
                now = now,
                nextEvent = nextEvent,
                progress = progress,
            )

            if (activeAlert != null) {
                InlineAlertBanner(
                    palette = p,
                    alert = activeAlert,
                    onOpenPopup = onOpenCheckInPopup,
                )
            }

            if (schedule != null) {
                PrayerScheduleCard(
                    palette = p,
                    now = now,
                    schedule = schedule,
                    nextEvent = nextEvent,
                    stateManager = stateManager,
                    stateVersion = currentVersion,
                )
            }

            QuranRadioCard(
                palette = p,
                radioState = radioState,
                onTogglePlay = onToggleRadio,
                onToggleMute = onToggleRadioMute,
                onVolumeChange = onRadioVolumeChange,
            )

            FooterSection(
                palette = p,
                config = config,
                source = schedule?.source ?: "Loading\u2026",
            )
        }
    }

    if (showCheckInModal && activeAlert != null) {
        CheckInAlertDialog(
            palette = p,
            alert = activeAlert,
            onCheckIn = { onCheckIn(activeAlert) },
            onDismiss = onDismissModalOnly,
        )
    }
}

@Composable
private fun TopHeaderBar(
    palette: MihrabPalette,
    onCycleTheme: () -> Unit,
    onRefreshSchedule: () -> Unit,
    onOpenSettings: () -> Unit,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            MihrabCrescentIcon(
                tint = palette.accentPrimary,
                starTint = palette.accentWarm,
                modifier = Modifier.size(22.dp),
            )
            Spacer(modifier = Modifier.width(8.dp))
            Text(
                text = "Mihrab",
                color = palette.accentPrimary,
                fontSize = 18.sp,
                fontWeight = FontWeight.Bold,
            )
        }

        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Surface(
                color = palette.btnBg,
                shape = RoundedCornerShape(10.dp),
                border = BorderStroke(1.dp, palette.borderSubtle),
                modifier = Modifier.clickable(onClick = onCycleTheme),
            ) {
                Text(
                    text = palette.shortLabel,
                    color = palette.fgSecondary,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.SemiBold,
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 7.dp),
                )
            }

            Surface(
                color = palette.btnBg,
                shape = RoundedCornerShape(10.dp),
                border = BorderStroke(1.dp, palette.borderSubtle),
                modifier = Modifier.clickable(onClick = onRefreshSchedule),
            ) {
                Icon(
                    imageVector = Icons.Rounded.Refresh,
                    contentDescription = "Refresh Schedule",
                    tint = palette.btnFg,
                    modifier = Modifier.padding(7.dp).size(18.dp),
                )
            }

            Surface(
                color = palette.btnBg,
                shape = RoundedCornerShape(10.dp),
                border = BorderStroke(1.dp, palette.borderSubtle),
                modifier = Modifier.clickable(onClick = onOpenSettings),
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 7.dp),
                ) {
                    Icon(
                        imageVector = Icons.Rounded.Settings,
                        contentDescription = "Settings",
                        tint = palette.btnFg,
                        modifier = Modifier.size(16.dp),
                    )
                    Spacer(modifier = Modifier.width(4.dp))
                    Text(
                        text = "Settings",
                        color = palette.btnFg,
                        fontSize = 12.sp,
                        fontWeight = FontWeight.SemiBold,
                    )
                }
            }
        }
    }
}

@Composable
private fun ClockAndDateSection(
    palette: MihrabPalette,
    now: ZonedDateTime,
    hijriDate: String,
) {
    Column {
        Row(verticalAlignment = Alignment.Bottom) {
            Text(
                text = now.format(CLOCK_TIME_FMT),
                color = palette.fgPrimary,
                fontSize = 36.sp,
                fontWeight = FontWeight.Light,
                fontFamily = FontFamily.Monospace,
            )
            Spacer(modifier = Modifier.width(8.dp))
            Text(
                text = now.format(AMPM_FMT),
                color = palette.fgSecondary,
                fontSize = 14.sp,
                fontWeight = FontWeight.Medium,
                modifier = Modifier.padding(bottom = 6.dp),
            )
        }
        Text(
            text = now.format(DATE_FMT),
            color = palette.fgSecondary,
            fontSize = 13.sp,
        )
        if (hijriDate.isNotBlank()) {
            Spacer(modifier = Modifier.height(2.dp))
            Text(
                text = hijriDate,
                color = palette.accentPrimary,
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium,
            )
        }
    }
}

@Composable
private fun HeroCountdownCard(
    palette: MihrabPalette,
    now: ZonedDateTime,
    nextEvent: NextEvent?,
    progress: Float,
) {
    val isIqama = nextEvent?.kind == "Iqama"
    val isTomorrow = nextEvent != null && nextEvent.targetTime.toLocalDate().isAfter(now.toLocalDate())
    val accent = if (isIqama) palette.accentWarm else palette.accentPrimary

    Surface(
        color = palette.bgElevated,
        shape = RoundedCornerShape(16.dp),
        border = BorderStroke(1.dp, palette.borderAccent),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = when {
                        nextEvent == null -> "Restful Evening"
                        isIqama -> "Iqama Upcoming"
                        isTomorrow -> "Fajr Tomorrow"
                        else -> "Next Prayer"
                    },
                    color = accent,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Bold,
                )
                if (nextEvent != null) {
                    val formattedTime = nextEvent.targetTime.format(ROW_TIME_FMT)
                    Text(
                        text = if (isTomorrow) "Tomorrow \u00b7 $formattedTime" else formattedTime,
                        color = palette.fgSecondary,
                        fontSize = 13.sp,
                    )
                }
            }

            Spacer(modifier = Modifier.height(6.dp))

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Bottom,
            ) {
                Text(
                    text = if (nextEvent != null) "${nextEvent.prayer} ${nextEvent.kind}" else "All prayers completed",
                    color = palette.fgPrimary,
                    fontSize = 20.sp,
                    fontWeight = FontWeight.Bold,
                )

                val countdownText = if (nextEvent != null) {
                    val diff = max(0L, Duration.between(now, nextEvent.targetTime).seconds)
                    val hrs = diff / 3600
                    val mins = (diff % 3600) / 60
                    val secs = diff % 60
                    String.format(Locale.US, "%02d:%02d:%02d", hrs, mins, secs)
                } else {
                    "Fajr Tomorrow"
                }

                Text(
                    text = countdownText,
                    color = accent,
                    fontSize = if (nextEvent != null) 22.sp else 14.sp,
                    fontWeight = FontWeight.Bold,
                    fontFamily = if (nextEvent != null) FontFamily.Monospace else FontFamily.Default,
                )
            }

            Spacer(modifier = Modifier.height(12.dp))

            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(6.dp)
                    .clip(RoundedCornerShape(3.dp))
                    .background(palette.trackBg),
            ) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth(progress.coerceIn(0.02f, 1f))
                        .height(6.dp)
                        .clip(RoundedCornerShape(3.dp))
                        .background(accent),
                )
            }
        }
    }
}

@Composable
private fun InlineAlertBanner(
    palette: MihrabPalette,
    alert: ActiveAlert,
    onOpenPopup: () -> Unit,
) {
    val (bg, border, label) = when (alert.kind) {
        AlertKind.MISSED_IQAMA -> Triple(
            palette.alertMissedBg,
            palette.alertMissedAccent,
            "${alert.prayer} Iqama missed",
        )
        AlertKind.IQAMA -> Triple(
            palette.alertIqamaBg,
            palette.alertIqamaAccent,
            "${alert.prayer} Iqama \u2014 Starting now",
        )
        AlertKind.ADHAN -> Triple(
            palette.alertAdhanBg,
            palette.alertAdhanAccent,
            "${alert.prayer} Adhan \u2014 Time to pray",
        )
    }

    Surface(
        color = bg,
        shape = RoundedCornerShape(14.dp),
        border = BorderStroke(1.dp, border),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(
                text = label,
                color = palette.fgPrimary,
                fontSize = 13.sp,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.weight(1f).padding(end = 8.dp),
            )
            Button(
                onClick = onOpenPopup,
                colors = ButtonDefaults.buttonColors(
                    containerColor = palette.btnPrimaryBg,
                    contentColor = palette.btnPrimaryFg,
                ),
                shape = RoundedCornerShape(10.dp),
                contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp),
            ) {
                Text("Open Popup", fontSize = 12.sp, fontWeight = FontWeight.Bold)
            }
        }
    }
}

@Composable
private fun PrayerScheduleCard(
    palette: MihrabPalette,
    now: ZonedDateTime,
    schedule: DayPrayerSchedule,
    nextEvent: NextEvent?,
    stateManager: AlertStateManager,
    @Suppress("UNUSED_PARAMETER") stateVersion: Int,
) {
    Surface(
        color = palette.bgSurface,
        shape = RoundedCornerShape(16.dp),
        border = BorderStroke(1.dp, palette.borderSubtle),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(vertical = 10.dp, horizontal = 10.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text("Prayer", color = palette.fgMuted, fontSize = 11.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1.25f))
                Text("Adhan", color = palette.fgMuted, fontSize = 11.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1.1f))
                Text("Iqama", color = palette.fgMuted, fontSize = 11.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1.1f))
                Text("Status", color = palette.fgMuted, fontSize = 11.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1.1f))
            }

            HorizontalDivider(color = palette.borderSubtle, modifier = Modifier.padding(vertical = 4.dp))

            DISPLAY_NAMES.forEachIndexed { idx, name ->
                val isPrayer = name != "Sunrise"
                val isNext = nextEvent?.prayer == name && nextEvent.targetTime.toLocalDate() == schedule.date
                val rowBg = if (isNext) palette.bgActiveRow else Color.Transparent
                val barColor = when {
                    !isNext -> Color.Transparent
                    nextEvent?.kind == "Iqama" -> palette.accentWarm
                    else -> palette.accentPrimary
                }

                val adhanText = schedule.adhan[name]?.format(ROW_TIME_FMT) ?: "\u2014"
                val iqamaText = if (isPrayer) schedule.iqama[name]?.format(ROW_TIME_FMT) ?: "\u2014" else "\u2014"

                val statusText = if (isPrayer) {
                    stateManager.getPrayerStatusLabel(name)
                } else {
                    val passed = schedule.adhan["Sunrise"]?.let { now.isAfter(it) } ?: false
                    if (passed) "Passed" else "Dawn"
                }

                val isPassed = statusText in setOf("Passed", "Checked", "Ack")

                val (pillBg, pillFg) = when (statusText) {
                    "Checked", "Adhan OK", "Adhan" -> palette.pillSageBg to palette.accentPrimary
                    "Iqama" -> palette.pillWarmBg to palette.accentWarm
                    "Missed" -> palette.pillRoseBg to palette.accentGentleRose
                    "Dawn" -> palette.pillMutedBg to palette.accentDawn
                    "Ack", "Passed" -> palette.pillMutedBg to palette.fgMuted
                    else -> palette.pillMutedBg to palette.fgSecondary
                }

                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(10.dp))
                        .background(rowBg)
                        .padding(horizontal = 6.dp, vertical = 9.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Box(
                        modifier = Modifier
                            .width(3.dp)
                            .height(22.dp)
                            .clip(RoundedCornerShape(2.dp))
                            .background(barColor),
                    )
                    Spacer(modifier = Modifier.width(6.dp))
                    Text(
                        text = name,
                        color = when {
                            !isPrayer -> palette.fgMuted
                            isPassed && !isNext -> palette.fgSecondary
                            else -> palette.fgPrimary
                        },
                        fontSize = 14.sp,
                        fontWeight = if (isNext) FontWeight.Bold else FontWeight.Medium,
                        modifier = Modifier.weight(1.25f),
                    )
                    Text(
                        text = adhanText,
                        color = if (!isPrayer || (isPassed && !isNext)) palette.fgMuted else palette.fgPrimary,
                        fontSize = 13.sp,
                        modifier = Modifier.weight(1.1f),
                    )
                    Text(
                        text = iqamaText,
                        color = if (!isPrayer || (isPassed && !isNext)) palette.fgMuted else palette.accentWarm,
                        fontSize = 13.sp,
                        fontWeight = FontWeight.Medium,
                        modifier = Modifier.weight(1.1f),
                    )
                    Box(modifier = Modifier.weight(1.1f)) {
                        Surface(
                            color = pillBg,
                            shape = RoundedCornerShape(9.dp),
                        ) {
                            Text(
                                text = statusText,
                                color = pillFg,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                            )
                        }
                    }
                }

                if (idx < DISPLAY_NAMES.lastIndex) {
                    HorizontalDivider(
                        color = palette.borderSubtle.copy(alpha = 0.55f),
                        modifier = Modifier.padding(horizontal = 8.dp),
                    )
                }
            }
        }
    }
}

@Composable
private fun CalmCheckBox(
    checked: Boolean,
    palette: MihrabPalette,
    onToggle: () -> Unit,
) {
    Box(
        modifier = Modifier
            .size(20.dp)
            .clip(RoundedCornerShape(6.dp))
            .background(if (checked) palette.accentPrimary else palette.inputBg)
            .border(
                width = 1.5.dp,
                color = if (checked) palette.accentPrimary else palette.borderAccent,
                shape = RoundedCornerShape(6.dp),
            )
            .clickable(onClick = onToggle),
        contentAlignment = Alignment.Center,
    ) {
        if (checked) {
            Icon(
                imageVector = Icons.Rounded.Check,
                contentDescription = "Checked",
                tint = palette.btnPrimaryFg,
                modifier = Modifier.size(14.dp),
            )
        }
    }
}

@Composable
private fun QuranRadioCard(
    palette: MihrabPalette,
    radioState: RadioUiState,
    onTogglePlay: () -> Unit,
    onToggleMute: () -> Unit,
    onVolumeChange: (Int) -> Unit,
) {
    val (pillText, pillBg, pillFg) = when (radioState.status) {
        RadioStatus.PLAYING -> Triple("Live", palette.pillSageBg, palette.accentPrimary)
        RadioStatus.CONNECTING -> Triple("Connecting", palette.pillWarmBg, palette.accentWarm)
        RadioStatus.RECONNECTING -> Triple("Retry", palette.pillWarmBg, palette.accentWarm)
        RadioStatus.ERROR -> Triple("Offline", palette.pillRoseBg, palette.accentGentleRose)
        RadioStatus.STOPPED -> Triple("Ready", palette.pillMutedBg, palette.fgMuted)
    }

    Surface(
        color = palette.bgSurface,
        shape = RoundedCornerShape(16.dp),
        border = BorderStroke(1.dp, palette.borderSubtle),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(14.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Column(modifier = Modifier.weight(1f).padding(end = 10.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            text = "Quran Radio",
                            color = palette.fgPrimary,
                            fontSize = 15.sp,
                            fontWeight = FontWeight.Bold,
                        )
                        Spacer(modifier = Modifier.width(8.dp))
                        Surface(color = pillBg, shape = RoundedCornerShape(10.dp)) {
                            Text(
                                text = pillText,
                                color = pillFg,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold,
                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 2.dp),
                            )
                        }
                    }
                    Spacer(modifier = Modifier.height(3.dp))
                    Text(
                        text = radioState.detail,
                        color = palette.fgSecondary,
                        fontSize = 12.sp,
                    )
                }

                Button(
                    onClick = onTogglePlay,
                    colors = ButtonDefaults.buttonColors(
                        containerColor = if (radioState.isActive) palette.btnBg else palette.btnPrimaryBg,
                        contentColor = if (radioState.isActive) palette.fgPrimary else palette.btnPrimaryFg,
                    ),
                    shape = RoundedCornerShape(10.dp),
                    contentPadding = PaddingValues(horizontal = 14.dp, vertical = 8.dp),
                ) {
                    Icon(
                        imageVector = if (radioState.isActive) Icons.Rounded.Stop else Icons.Rounded.PlayArrow,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                    )
                    Spacer(modifier = Modifier.width(4.dp))
                    Text(
                        text = if (radioState.isActive) "Stop" else "Play",
                        fontSize = 13.sp,
                        fontWeight = FontWeight.Bold,
                    )
                }
            }

            Spacer(modifier = Modifier.height(8.dp))

            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(
                    imageVector = if (radioState.muted || radioState.volume == 0) {
                        Icons.Rounded.VolumeOff
                    } else {
                        Icons.Rounded.VolumeUp
                    },
                    contentDescription = "Mute Toggle",
                    tint = palette.fgSecondary,
                    modifier = Modifier
                        .size(24.dp)
                        .clip(CircleShape)
                        .clickable(onClick = onToggleMute)
                        .padding(2.dp),
                )
                Slider(
                    value = radioState.volume.toFloat(),
                    onValueChange = { onVolumeChange(it.toInt()) },
                    valueRange = 0f..100f,
                    colors = SliderDefaults.colors(
                        thumbColor = palette.fgPrimary,
                        activeTrackColor = palette.accentPrimary,
                        inactiveTrackColor = palette.trackBg,
                    ),
                    modifier = Modifier.weight(1f).padding(horizontal = 8.dp),
                )
                Text(
                    text = "${radioState.effectiveVolume}%",
                    color = palette.fgMuted,
                    fontSize = 12.sp,
                    modifier = Modifier.width(36.dp),
                )
            }
        }
    }
}

@Composable
private fun FooterSection(
    palette: MihrabPalette,
    config: MihrabConfig,
    source: String,
) {
    val loc = listOf(config.city, config.country).filter { it.isNotBlank() }.joinToString(", ")
    Text(
        text = "$loc  \u00b7  $source",
        color = palette.fgMuted,
        fontSize = 12.sp,
        modifier = Modifier.padding(horizontal = 4.dp, vertical = 2.dp),
    )
}

@Composable
private fun CheckInAlertDialog(
    palette: MihrabPalette,
    alert: ActiveAlert,
    onCheckIn: () -> Unit,
    onDismiss: () -> Unit,
) {
    val timeStr = alert.eventTime.format(ROW_TIME_FMT)
    val prefix = if (alert.isTest) "Test \u00b7 " else ""
    var confirmed by remember(alert) { mutableStateOf(false) }

    val (accent, eyebrow, heading, body, checkLabel) = when (alert.kind) {
        AlertKind.MISSED_IQAMA -> Penta(
            palette.alertMissedAccent,
            "${prefix}Missed Iqama",
            "${alert.prayer} Iqama Missed",
            "${alert.prayer} Iqama ($timeStr) has passed.\nPlease pray when able and confirm below.",
            "Acknowledge ${alert.prayer} Missed Iqama",
        )
        AlertKind.IQAMA -> Penta(
            palette.alertIqamaAccent,
            "${prefix}Iqama Reminder",
            "${alert.prayer} Iqama is Now",
            "${alert.prayer} Iqama starts at $timeStr.\nConfirm in the popup below to silence the chime.",
            "I saw ${alert.prayer} Iqama \u2014 Check In",
        )
        AlertKind.ADHAN -> Penta(
            palette.alertAdhanAccent,
            "${prefix}Adhan Reminder",
            "Time for ${alert.prayer} Prayer",
            "${alert.prayer} Adhan is at $timeStr.\nConfirm in the popup below to stop the Adhan alert.",
            "I saw ${alert.prayer} Adhan \u2014 Check In",
        )
    }

    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = palette.bgSurface,
        titleContentColor = palette.fgPrimary,
        textContentColor = palette.fgSecondary,
        title = {
            Column {
                Text(eyebrow, color = accent, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.height(4.dp))
                Text(heading, color = palette.fgPrimary, fontSize = 19.sp, fontWeight = FontWeight.Bold)
            }
        },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(body, color = palette.fgSecondary, fontSize = 14.sp)
                Surface(
                    color = palette.bgMain,
                    shape = RoundedCornerShape(12.dp),
                    border = BorderStroke(1.dp, accent),
                    modifier = Modifier
                        .fillMaxWidth()
                        .clickable { confirmed = !confirmed },
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                    ) {
                        CalmCheckBox(
                            checked = confirmed,
                            palette = palette,
                            onToggle = { confirmed = !confirmed },
                        )
                        Spacer(modifier = Modifier.width(10.dp))
                        Text(
                            text = checkLabel,
                            color = palette.fgPrimary,
                            fontSize = 13.sp,
                            fontWeight = FontWeight.SemiBold,
                        )
                    }
                }
            }
        },
        confirmButton = {
            Button(
                onClick = onCheckIn,
                enabled = confirmed,
                colors = ButtonDefaults.buttonColors(
                    containerColor = palette.btnPrimaryBg,
                    contentColor = palette.btnPrimaryFg,
                ),
            ) {
                Text("Check In", fontWeight = FontWeight.Bold)
            }
        },
        dismissButton = {
            OutlinedButton(onClick = onDismiss) {
                Text("Hide", color = palette.fgSecondary)
            }
        },
    )
}

private data class Penta<A, B, C, D, E>(
    val first: A,
    val second: B,
    val third: C,
    val fourth: D,
    val fifth: E,
)
