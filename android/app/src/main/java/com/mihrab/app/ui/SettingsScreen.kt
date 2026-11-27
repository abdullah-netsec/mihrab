package com.mihrab.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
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
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.rounded.ArrowBack
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.mihrab.app.data.BroadcastDirectory
import com.mihrab.app.data.DeviceLocationHelper
import com.mihrab.app.data.PrayerRepository
import com.mihrab.app.model.AlertKind
import com.mihrab.app.model.CALCULATION_METHODS
import com.mihrab.app.model.DISPLAY_NAMES
import com.mihrab.app.model.MihrabConfig
import com.mihrab.app.model.PRAYER_NAMES
import com.mihrab.app.model.findMethodSpec
import com.mihrab.app.ui.theme.LocalMihrabPalette
import com.mihrab.app.ui.theme.MIHRAB_THEMES
import com.mihrab.app.ui.theme.MihrabPalette
import com.mihrab.app.ui.theme.THEME_ORDER
import kotlinx.coroutines.launch
import java.util.Locale
import kotlin.math.max

@Composable
fun SettingsScreen(
    initialConfig: MihrabConfig,
    repository: PrayerRepository,
    onSave: (MihrabConfig) -> Unit,
    onCancel: () -> Unit,
    onTestAlert: (AlertKind) -> Unit,
) {
    val p = LocalMihrabPalette.current
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var selectedTheme by remember { mutableStateOf(initialConfig.theme) }
    var city by remember { mutableStateOf(initialConfig.city) }
    var country by remember { mutableStateOf(initialConfig.country) }
    var latText by remember { mutableStateOf(String.format(Locale.US, "%.4f", initialConfig.lat)) }
    var lonText by remember { mutableStateOf(String.format(Locale.US, "%.4f", initialConfig.lon)) }
    var autoLocation by remember { mutableStateOf(initialConfig.autoLocation) }
    var methodKey by remember { mutableStateOf(initialConfig.method) }
    var madhhab by remember { mutableStateOf(initialConfig.madhhab) }
    var useAladhanApi by remember { mutableStateOf(initialConfig.useAladhanApi) }
    var beepSecText by remember { mutableStateOf(initialConfig.beepIntervalSec.toString()) }
    var graceMinText by remember { mutableStateOf(initialConfig.missedIqamaGraceMinutes.toString()) }

    val iqamaText = remember {
        mutableStateMapOf<String, String>().apply {
            PRAYER_NAMES.forEach { put(it, (initialConfig.iqamaMinutes[it] ?: 15).toString()) }
        }
    }
    val adjText = remember {
        mutableStateMapOf<String, String>().apply {
            DISPLAY_NAMES.forEach { put(it, (initialConfig.adjustments[it] ?: 0).toString()) }
        }
    }

    var statusBanner by remember { mutableStateOf<String?>(null) }
    var showMethodDialog by remember { mutableStateOf(false) }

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
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                IconButton(onClick = onCancel) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Rounded.ArrowBack,
                        contentDescription = "Back",
                        tint = p.fgPrimary,
                    )
                }
                Text(
                    text = "Settings",
                    color = p.fgPrimary,
                    fontSize = 20.sp,
                    fontWeight = FontWeight.Bold,
                )
            }

            if (statusBanner != null) {
                Surface(
                    color = p.bgElevated,
                    shape = RoundedCornerShape(10.dp),
                    border = BorderStroke(1.dp, p.borderAccent),
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text(
                        text = statusBanner.orEmpty(),
                        color = p.accentPrimary,
                        fontSize = 12.sp,
                        modifier = Modifier.padding(10.dp),
                    )
                }
            }

            // 1. Appearance / Themes
            SettingsCard(palette = p, title = "Appearance") {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    THEME_ORDER.forEach { key ->
                        val t = MIHRAB_THEMES.getValue(key)
                        val active = selectedTheme == key
                        Surface(
                            color = if (active) p.bgElevated else p.bgMain,
                            shape = RoundedCornerShape(12.dp),
                            border = BorderStroke(1.dp, if (active) p.borderAccent else p.borderSubtle),
                            modifier = Modifier
                                .weight(1f)
                                .clickable { selectedTheme = key },
                        ) {
                            Column(
                                horizontalAlignment = Alignment.CenterHorizontally,
                                modifier = Modifier.padding(vertical = 10.dp, horizontal = 6.dp),
                            ) {
                                Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                                    listOf(t.swatch.first, t.swatch.second, t.swatch.third).forEach { c ->
                                        Box(
                                            modifier = Modifier
                                                .size(11.dp)
                                                .clip(CircleShape)
                                                .background(c),
                                        )
                                    }
                                }
                                Spacer(modifier = Modifier.height(6.dp))
                                Text(
                                    text = t.shortLabel,
                                    color = if (active) p.accentPrimary else p.fgSecondary,
                                    fontSize = 12.sp,
                                    fontWeight = if (active) FontWeight.Bold else FontWeight.Medium,
                                )
                            }
                        }
                    }
                }
            }

            // 2. Location
            SettingsCard(palette = p, title = "Location") {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    SettingsTextField(
                        palette = p,
                        value = city,
                        onValueChange = { city = it },
                        label = "City",
                        modifier = Modifier.weight(1f),
                    )
                    SettingsTextField(
                        palette = p,
                        value = country,
                        onValueChange = { country = it },
                        label = "Country",
                        modifier = Modifier.weight(1f),
                    )
                }
                Spacer(modifier = Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    SettingsTextField(
                        palette = p,
                        value = latText,
                        onValueChange = { latText = it },
                        label = "Latitude",
                        keyboardType = KeyboardType.Decimal,
                        modifier = Modifier.weight(1f),
                    )
                    SettingsTextField(
                        palette = p,
                        value = lonText,
                        onValueChange = { lonText = it },
                        label = "Longitude",
                        keyboardType = KeyboardType.Decimal,
                        modifier = Modifier.weight(1f),
                    )
                }
                Spacer(modifier = Modifier.height(10.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(
                        onClick = {
                            scope.launch {
                                statusBanner = "Looking up city\u2026"
                                val res = repository.geocodeCity(city, country)
                                if (res == null) {
                                    statusBanner = "Could not find city. Check spelling or enter Lat/Lon."
                                } else {
                                    latText = String.format(Locale.US, "%.4f", res.lat)
                                    lonText = String.format(Locale.US, "%.4f", res.lon)
                                    autoLocation = false
                                    statusBanner = "Updated coordinates for ${res.displayName}"
                                }
                            }
                        },
                        modifier = Modifier.weight(1f),
                    ) {
                        Text("Lookup City", color = p.fgPrimary, fontSize = 12.sp)
                    }
                    OutlinedButton(
                        onClick = {
                            scope.launch {
                                statusBanner = "Detecting device location\u2026"
                                val res = DeviceLocationHelper.detectLocation(context, repository)
                                if (res == null) {
                                    statusBanner = "Auto-detect failed. Enter coordinates manually."
                                } else {
                                    city = res.city.ifBlank { city }
                                    country = res.country.ifBlank { country }
                                    latText = String.format(Locale.US, "%.4f", res.lat)
                                    lonText = String.format(Locale.US, "%.4f", res.lon)
                                    methodKey = BroadcastDirectory.recommendedMethodForCountry(country)
                                    autoLocation = true
                                    statusBanner = "Detected $city, $country"
                                }
                            }
                        },
                        modifier = Modifier.weight(1f),
                    ) {
                        Text("Auto-Detect", color = p.fgPrimary, fontSize = 12.sp)
                    }
                }
                Spacer(modifier = Modifier.height(10.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text(
                        "Use device location & regional broadcast automatically",
                        color = p.fgPrimary,
                        fontSize = 12.sp,
                        modifier = Modifier.weight(1f).padding(end = 8.dp),
                    )
                    Switch(checked = autoLocation, onCheckedChange = { autoLocation = it })
                }
            }

            // 3. Calculation Method & Madhhab
            SettingsCard(palette = p, title = "Calculation") {
                val methodSpec = findMethodSpec(methodKey)
                Surface(
                    color = p.inputBg,
                    shape = RoundedCornerShape(10.dp),
                    border = BorderStroke(1.dp, p.inputBorder),
                    modifier = Modifier
                        .fillMaxWidth()
                        .clickable { showMethodDialog = true },
                ) {
                    Column(modifier = Modifier.padding(12.dp)) {
                        Text("Calculation Method", color = p.fgMuted, fontSize = 11.sp)
                        Spacer(modifier = Modifier.height(2.dp))
                        Text(methodSpec.label, color = p.fgPrimary, fontSize = 14.sp, fontWeight = FontWeight.Medium)
                    }
                }

                Spacer(modifier = Modifier.height(10.dp))
                Text("Asr Madhhab", color = p.fgSecondary, fontSize = 12.sp, fontWeight = FontWeight.Medium)
                Spacer(modifier = Modifier.height(6.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf("standard" to "Standard (Shafi'i / Hanbali / Maliki)", "hanafi" to "Hanafi").forEach { (key, lbl) ->
                        val active = madhhab == key
                        Surface(
                            color = if (active) p.bgElevated else p.inputBg,
                            shape = RoundedCornerShape(10.dp),
                            border = BorderStroke(1.dp, if (active) p.borderAccent else p.inputBorder),
                            modifier = Modifier
                                .weight(1f)
                                .clickable { madhhab = key },
                        ) {
                            Text(
                                text = lbl,
                                color = if (active) p.accentPrimary else p.fgSecondary,
                                fontSize = 12.sp,
                                fontWeight = FontWeight.SemiBold,
                                modifier = Modifier.padding(horizontal = 10.dp, vertical = 10.dp),
                            )
                        }
                    }
                }

                Spacer(modifier = Modifier.height(10.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text("Sync daily times via Aladhan API", color = p.fgPrimary, fontSize = 13.sp)
                    Switch(checked = useAladhanApi, onCheckedChange = { useAladhanApi = it })
                }
            }

            // 4. Iqama Delays & Offsets
            SettingsCard(palette = p, title = "Iqama Delays (min) & Offsets (min)") {
                DISPLAY_NAMES.forEach { name ->
                    Row(
                        modifier = Modifier.fillMaxWidth().padding(vertical = 3.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        Text(
                            text = name,
                            color = p.fgPrimary,
                            fontSize = 13.sp,
                            fontWeight = FontWeight.Medium,
                            modifier = Modifier.weight(1f),
                        )
                        if (name != "Sunrise") {
                            SettingsTextField(
                                palette = p,
                                value = iqamaText[name].orEmpty(),
                                onValueChange = { iqamaText[name] = it },
                                label = "Iqama",
                                keyboardType = KeyboardType.Number,
                                modifier = Modifier.width(90.dp),
                            )
                        } else {
                            Spacer(modifier = Modifier.width(90.dp))
                        }
                        SettingsTextField(
                            palette = p,
                            value = adjText[name].orEmpty(),
                            onValueChange = { adjText[name] = it },
                            label = "Offset",
                            keyboardType = KeyboardType.Number,
                            modifier = Modifier.width(90.dp),
                        )
                    }
                }
            }

            // 5. Alerts & Test Reminders
            SettingsCard(palette = p, title = "Alerts & Behavior") {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    SettingsTextField(
                        palette = p,
                        value = beepSecText,
                        onValueChange = { beepSecText = it },
                        label = "Chime every (s)",
                        keyboardType = KeyboardType.Decimal,
                        modifier = Modifier.weight(1f),
                    )
                    SettingsTextField(
                        palette = p,
                        value = graceMinText,
                        onValueChange = { graceMinText = it },
                        label = "Missed grace (m)",
                        keyboardType = KeyboardType.Number,
                        modifier = Modifier.weight(1f),
                    )
                }

                Spacer(modifier = Modifier.height(12.dp))
                Text("Test Reminders", color = p.fgSecondary, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                Spacer(modifier = Modifier.height(6.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf(
                        Triple(AlertKind.ADHAN, "Test Adhan", p.alertAdhanBg to p.accentPrimary),
                        Triple(AlertKind.IQAMA, "Test Iqama", p.alertIqamaBg to p.accentWarm),
                        Triple(AlertKind.MISSED_IQAMA, "Test Missed", p.alertMissedBg to p.accentGentleRose),
                    ).forEach { (kind, label, colors) ->
                        Button(
                            onClick = { onTestAlert(kind) },
                            colors = ButtonDefaults.buttonColors(
                                containerColor = colors.first,
                                contentColor = colors.second,
                            ),
                            shape = RoundedCornerShape(10.dp),
                            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 8.dp),
                            modifier = Modifier.weight(1f),
                        ) {
                            Text(label, fontSize = 11.sp, fontWeight = FontWeight.Bold)
                        }
                    }
                }
            }

            // Save / Cancel
            Row(
                modifier = Modifier.fillMaxWidth().padding(vertical = 8.dp),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                OutlinedButton(
                    onClick = onCancel,
                    modifier = Modifier.weight(1f),
                ) {
                    Text("Cancel", color = p.fgSecondary)
                }
                Button(
                    onClick = {
                        val lat = latText.toDoubleOrNull()
                        val lon = lonText.toDoubleOrNull()
                        val beep = beepSecText.toDoubleOrNull()
                        val grace = graceMinText.toIntOrNull()
                        val parsedIqama = PRAYER_NAMES.associateWith { iqamaText[it]?.toIntOrNull() }
                        val parsedAdj = DISPLAY_NAMES.associateWith { adjText[it]?.toIntOrNull() }

                        if (lat == null || lon == null || beep == null || grace == null ||
                            parsedIqama.values.any { it == null } || parsedAdj.values.any { it == null }
                        ) {
                            statusBanner = "Please enter valid numbers for coordinates, Iqama delays, and timings."
                            return@Button
                        }

                        onSave(
                            initialConfig.copy(
                                city = city.trim().ifBlank { "Custom" },
                                country = country.trim(),
                                lat = lat,
                                lon = lon,
                                method = methodKey,
                                madhhab = madhhab,
                                useAladhanApi = useAladhanApi,
                                iqamaMinutes = parsedIqama.mapValues { max(0, it.value ?: 15) },
                                adjustments = parsedAdj.mapValues { it.value ?: 0 },
                                beepIntervalSec = max(1.0, beep),
                                missedIqamaGraceMinutes = max(1, grace),
                                autoLocation = autoLocation,
                                theme = selectedTheme,
                            ),
                        )
                    },
                    colors = ButtonDefaults.buttonColors(
                        containerColor = p.btnPrimaryBg,
                        contentColor = p.btnPrimaryFg,
                    ),
                    modifier = Modifier.weight(1f),
                ) {
                    Text("Save & Apply", fontWeight = FontWeight.Bold)
                }
            }
        }
    }

    if (showMethodDialog) {
        AlertDialog(
            onDismissRequest = { showMethodDialog = false },
            containerColor = p.bgSurface,
            title = { Text("Calculation Method", color = p.fgPrimary, fontWeight = FontWeight.Bold) },
            text = {
                Column(modifier = Modifier.verticalScroll(rememberScrollState())) {
                    CALCULATION_METHODS.forEach { spec ->
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            modifier = Modifier
                                .fillMaxWidth()
                                .clickable {
                                    methodKey = spec.key
                                    showMethodDialog = false
                                }
                                .padding(vertical = 6.dp),
                        ) {
                            RadioButton(
                                selected = methodKey == spec.key,
                                onClick = {
                                    methodKey = spec.key
                                    showMethodDialog = false
                                },
                            )
                            Text(spec.label, color = p.fgPrimary, fontSize = 13.sp)
                        }
                    }
                }
            },
            confirmButton = {
                TextButton(onClick = { showMethodDialog = false }) {
                    Text("Close", color = p.accentPrimary)
                }
            },
        )
    }
}

@Composable
private fun SettingsCard(
    palette: MihrabPalette,
    title: String,
    content: @Composable () -> Unit,
) {
    Surface(
        color = palette.bgSurface,
        shape = RoundedCornerShape(16.dp),
        border = BorderStroke(1.dp, palette.borderSubtle),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(modifier = Modifier.padding(14.dp)) {
            Text(
                text = title,
                color = palette.accentPrimary,
                fontSize = 13.sp,
                fontWeight = FontWeight.Bold,
            )
            Spacer(modifier = Modifier.height(10.dp))
            content()
        }
    }
}

@Composable
private fun SettingsTextField(
    palette: MihrabPalette,
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    modifier: Modifier = Modifier,
    keyboardType: KeyboardType = KeyboardType.Text,
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        label = { Text(label, fontSize = 11.sp) },
        singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = keyboardType),
        colors = OutlinedTextFieldDefaults.colors(
            focusedTextColor = palette.fgPrimary,
            unfocusedTextColor = palette.fgPrimary,
            focusedContainerColor = palette.inputBg,
            unfocusedContainerColor = palette.inputBg,
            focusedBorderColor = palette.inputFocus,
            unfocusedBorderColor = palette.inputBorder,
            focusedLabelColor = palette.accentPrimary,
            unfocusedLabelColor = palette.fgMuted,
        ),
        modifier = modifier,
    )
}
