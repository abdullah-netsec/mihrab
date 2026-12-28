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
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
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
fun MihrabMosqueIcon(
    tint: Color,
    goldTint: Color,
    bgColor: Color,
    modifier: Modifier = Modifier,
) {
    Canvas(modifier = modifier) {
        val s = size.minDimension
        // Base terrace
        drawRect(
            color = tint,
            topLeft = Offset(s * 0.14f, s * 0.72f),
            size = Size(s * 0.72f, s * 0.18f),
        )
        // Central dome
        drawArc(
            color = tint,
            startAngle = 180f,
            sweepAngle = 180f,
            useCenter = true,
            topLeft = Offset(s * 0.22f, s * 0.34f),
            size = Size(s * 0.56f, s * 0.68f),
        )
        // Pointed peak
        val peak = Path().apply {
            moveTo(s * 0.50f, s * 0.22f)
            lineTo(s * 0.34f, s * 0.44f)
            lineTo(s * 0.66f, s * 0.44f)
            close()
        }
        drawPath(peak, color = tint)
        // Twin minarets
        for (mx in listOf(0.17f, 0.83f)) {
            drawRect(
                color = tint,
                topLeft = Offset(s * (mx - 0.045f), s * 0.42f),
                size = Size(s * 0.09f, s * 0.46f),
            )
            val spire = Path().apply {
                moveTo(s * mx, s * 0.30f)
                lineTo(s * (mx - 0.045f), s * 0.43f)
                lineTo(s * (mx + 0.045f), s * 0.43f)
                close()
            }
            drawPath(spire, color = tint)
        }
        // Golden finial
        drawLine(
            color = goldTint,
            start = Offset(s * 0.50f, s * 0.11f),
            end = Offset(s * 0.50f, s * 0.24f),
            strokeWidth = s * 0.045f,
            cap = StrokeCap.Round,
        )
        drawCircle(color = goldTint, radius = s * 0.075f, center = Offset(s * 0.50f, s * 0.11f))
        // Arched doorway cutout
        drawArc(
            color = bgColor,
            startAngle = 180f,
            sweepAngle = 180f,
            useCenter = true,
            topLeft = Offset(s * 0.41f, s * 0.64f),
            size = Size(s * 0.18f, s * 0.26f),
        )
        drawRect(
            color = bgColor,
            topLeft = Offset(s * 0.41f, s * 0.76f),
            size = Size(s * 0.18f, s * 0.14f),
        )
    }
}

@Composable
private fun MosqueSkylineBanner(
    palette: MihrabPalette,
    modifier: Modifier = Modifier,
) {
    Surface(
        shape = RoundedCornerShape(16.dp),
        border = BorderStroke(1.dp, palette.borderAccent),
        color = palette.skyBottom,
        modifier = modifier
            .fillMaxWidth()
            .height(74.dp),
    ) {
        Canvas(modifier = Modifier.fillMaxSize()) {
            val w = size.width
            val h = size.height
            drawRect(
                brush = Brush.verticalGradient(listOf(palette.skyTop, palette.skyBottom)),
                size = size,
            )

            // Stars or soft sunlight glow
            if (palette.isDark) {
                val stars = listOf(
                    Triple(0.08f, 0.24f, 1.8f),
                    Triple(0.16f, 0.16f, 1.3f),
                    Triple(0.29f, 0.22f, 1.6f),
                    Triple(0.38f, 0.14f, 1.2f),
                    Triple(0.62f, 0.15f, 1.3f),
                    Triple(0.71f, 0.23f, 1.7f),
                    Triple(0.84f, 0.17f, 1.4f),
                    Triple(0.92f, 0.26f, 1.8f),
                )
                for ((sx, sy, sr) in stars) {
                    drawCircle(
                        color = palette.starColor.copy(alpha = 0.8f),
                        radius = sr.dp.toPx() * 0.65f,
                        center = Offset(w * sx, h * sy),
                    )
                }
            } else {
                drawCircle(
                    color = palette.accentWarm.copy(alpha = 0.14f),
                    radius = h * 0.44f,
                    center = Offset(w * 0.50f, h * 0.62f),
                )
            }

            // Quiet crescent moon in upper-right
            val mcx = w * 0.87f
            val mcy = h * 0.26f
            val mr = h * 0.105f
            drawCircle(color = palette.starColor.copy(alpha = 0.85f), radius = mr, center = Offset(mcx, mcy))
            drawCircle(
                color = palette.skyTop,
                radius = mr * 0.92f,
                center = Offset(mcx + mr * 0.48f, mcy - mr * 0.26f),
            )

            val baseY = h * 0.82f
            drawRect(color = palette.domeFill, topLeft = Offset(0f, baseY), size = Size(w, h - baseY))

            val strokeW = 1.2.dp.toPx()
            // Side domes
            for (dCx in listOf(0.31f, 0.69f)) {
                val dx = w * dCx
                val drW = w * 0.085f
                val drH = h * 0.28f
                drawArc(
                    color = palette.domeFill,
                    startAngle = 180f,
                    sweepAngle = 180f,
                    useCenter = true,
                    topLeft = Offset(dx - drW, baseY - drH),
                    size = Size(drW * 2f, drH * 2f),
                )
                drawArc(
                    color = palette.domeOutline,
                    startAngle = 180f,
                    sweepAngle = 180f,
                    useCenter = false,
                    topLeft = Offset(dx - drW, baseY - drH),
                    size = Size(drW * 2f, drH * 2f),
                    style = Stroke(width = strokeW),
                )
                drawLine(
                    color = palette.starColor.copy(alpha = 0.85f),
                    start = Offset(dx, baseY - drH - h * 0.07f),
                    end = Offset(dx, baseY - drH),
                    strokeWidth = strokeW,
                )
            }

            // Twin minarets
            for (mCx in listOf(0.17f, 0.83f)) {
                val mx = w * mCx
                val mw = w * 0.016f
                val mTop = h * 0.26f
                val balY = h * 0.44f
                drawRect(
                    color = palette.domeFill,
                    topLeft = Offset(mx - mw, mTop + h * 0.12f),
                    size = Size(mw * 2f, h - (mTop + h * 0.12f)),
                )
                drawRect(
                    color = palette.domeOutline,
                    topLeft = Offset(mx - mw, mTop + h * 0.12f),
                    size = Size(mw * 2f, h - (mTop + h * 0.12f)),
                    style = Stroke(width = strokeW),
                )
                drawRect(
                    color = palette.domeFill,
                    topLeft = Offset(mx - mw * 1.65f, balY),
                    size = Size(mw * 3.3f, h * 0.065f),
                )
                drawRect(
                    color = palette.domeOutline,
                    topLeft = Offset(mx - mw * 1.65f, balY),
                    size = Size(mw * 3.3f, h * 0.065f),
                    style = Stroke(width = strokeW),
                )
                val spire = Path().apply {
                    moveTo(mx, mTop)
                    lineTo(mx - mw, mTop + h * 0.14f)
                    lineTo(mx + mw, mTop + h * 0.14f)
                    close()
                }
                drawPath(spire, color = palette.domeFill)
                drawPath(spire, color = palette.domeOutline, style = Stroke(width = strokeW))
                drawCircle(
                    color = palette.starColor.copy(alpha = 0.85f),
                    radius = 1.4.dp.toPx(),
                    center = Offset(mx, mTop - 1.5.dp.toPx()),
                )
            }

            // Central grand dome
            val cx = w / 2f
            val cdW = w * 0.145f
            val cdH = h * 0.44f
            val domeTop = baseY - cdH
            drawArc(
                color = palette.domeFill,
                startAngle = 180f,
                sweepAngle = 180f,
                useCenter = true,
                topLeft = Offset(cx - cdW, domeTop),
                size = Size(cdW * 2f, cdH * 2f),
            )
            drawArc(
                color = palette.domeOutline,
                startAngle = 180f,
                sweepAngle = 180f,
                useCenter = false,
                topLeft = Offset(cx - cdW, domeTop),
                size = Size(cdW * 2f, cdH * 2f),
                style = Stroke(width = strokeW * 1.15f),
            )
            val finialTop = domeTop - h * 0.18f
            drawLine(
                color = palette.starColor,
                start = Offset(cx, finialTop),
                end = Offset(cx, domeTop),
                strokeWidth = strokeW * 1.1f,
            )
            drawCircle(color = palette.starColor, radius = 2.dp.toPx(), center = Offset(cx, finialTop))

            // Warm glowing arched sanctuary windows
            val winCol = palette.accentWarm.copy(alpha = if (palette.isDark) 0.72f else 0.45f)
            for (ox in listOf(-0.06f, 0f, 0.06f)) {
                val wx = cx + w * ox
                val ww = w * 0.014f
                val wh = h * 0.12f
                val wy = baseY + h * 0.03f
                drawArc(
                    color = winCol,
                    startAngle = 180f,
                    sweepAngle = 180f,
                    useCenter = true,
                    topLeft = Offset(wx - ww, wy - wh / 2f),
                    size = Size(ww * 2f, wh),
                )
                drawRect(
                    color = winCol,
                    topLeft = Offset(wx - ww, wy),
                    size = Size(ww * 2f, wh / 2f),
                )
            }
        }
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

            MosqueSkylineBanner(palette = p)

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
            MihrabMosqueIcon(
                tint = palette.accentPrimary,
                goldTint = palette.accentWarm,
                bgColor = palette.bgMain,
                modifier = Modifier.size(24.dp),
            )
            Spacer(modifier = Modifier.width(8.dp))
            Text(
                text = "Mihrab",
                color = palette.accentPrimary,
                fontSize = 18.sp,
                fontWeight = FontWeight.Bold,
            )
            Spacer(modifier = Modifier.width(5.dp))
            Text(
                text = "\u00b7 \u0645\u0650\u062d\u0631\u0627\u0628",
                color = palette.accentWarm,
                fontSize = 13.sp,
                fontWeight = FontWeight.Medium,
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
        Box(modifier = Modifier.fillMaxWidth()) {
            // Subtle Mihrab pointed-arch filigree border + golden apex ornament
            Canvas(modifier = Modifier.matchParentSize()) {
                val inset = 6.dp.toPx()
                val apexX = size.width / 2f
                val apexY = inset + 2.dp.toPx()
                val shoulderY = inset + 14.dp.toPx()
                val archPath = Path().apply {
                    moveTo(inset, size.height - inset)
                    lineTo(inset, shoulderY)
                    quadraticTo(size.width * 0.28f, inset + 4.dp.toPx(), apexX, apexY)
                    quadraticTo(size.width * 0.72f, inset + 4.dp.toPx(), size.width - inset, shoulderY)
                    lineTo(size.width - inset, size.height - inset)
                }
                drawPath(
                    path = archPath,
                    color = palette.archStroke.copy(alpha = 0.55f),
                    style = Stroke(width = 1.dp.toPx()),
                )
                val d = 3.2.dp.toPx()
                val diamond = Path().apply {
                    moveTo(apexX, apexY - d)
                    lineTo(apexX + d, apexY)
                    lineTo(apexX, apexY + d)
                    lineTo(apexX - d, apexY)
                    close()
                }
                drawPath(diamond, color = palette.accentWarm.copy(alpha = 0.8f))
            }

            Column(modifier = Modifier.padding(start = 18.dp, end = 18.dp, top = 20.dp, bottom = 16.dp)) {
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
}

@Composable
private fun InlineAlertBanner(
    palette: MihrabPalette,
    alert: ActiveAlert,
    onOpenPopup: () -> Unit,
) {
    val (bg, border, label) = when (alert.kind) {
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

                val isPassed = statusText in setOf("Passed", "Done", "Checked")

                val (pillBg, pillFg) = when (statusText) {
                    "Done", "Checked", "Adhan OK", "Adhan" -> palette.pillSageBg to palette.accentPrimary
                    "Iqama" -> palette.pillWarmBg to palette.accentWarm
                    "Dawn" -> palette.pillMutedBg to palette.accentDawn
                    "Passed" -> palette.pillMutedBg to palette.fgMuted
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
        AlertKind.IQAMA -> Penta(
            palette.alertIqamaAccent,
            "${prefix}Iqama Time",
            "${alert.prayer} Iqama is Now",
            "${alert.prayer} Iqama starts at $timeStr.",
            "Dismiss ${alert.prayer} Iqama",
        )
        AlertKind.ADHAN -> Penta(
            palette.alertAdhanAccent,
            "${prefix}Adhan Time",
            "Time for ${alert.prayer} Prayer",
            "${alert.prayer} Adhan is at $timeStr.",
            "Dismiss ${alert.prayer} Adhan",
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
