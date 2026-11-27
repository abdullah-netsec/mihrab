package com.mihrab.app.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color

data class MihrabPalette(
    val key: String,
    val label: String,
    val shortLabel: String,
    val isDark: Boolean,
    val swatch: Triple<Color, Color, Color>,
    val bgMain: Color,
    val bgSurface: Color,
    val bgSurfaceAlt: Color,
    val bgElevated: Color,
    val bgActiveRow: Color,
    val borderSubtle: Color,
    val borderAccent: Color,
    val fgPrimary: Color,
    val fgSecondary: Color,
    val fgMuted: Color,
    val accentPrimary: Color,
    val accentWarm: Color,
    val accentDawn: Color,
    val accentGentleRose: Color,
    val pillSageBg: Color,
    val pillWarmBg: Color,
    val pillRoseBg: Color,
    val pillMutedBg: Color,
    val alertAdhanBg: Color,
    val alertAdhanAccent: Color,
    val alertIqamaBg: Color,
    val alertIqamaAccent: Color,
    val alertMissedBg: Color,
    val alertMissedAccent: Color,
    val btnBg: Color,
    val btnHover: Color,
    val btnFg: Color,
    val btnPrimaryBg: Color,
    val btnPrimaryHover: Color,
    val btnPrimaryFg: Color,
    val inputBg: Color,
    val inputBorder: Color,
    val inputFocus: Color,
    val trackBg: Color,
)

val THEME_ORDER = listOf("misty_sage", "warm_linen", "twilight_mist")

val MIHRAB_THEMES: Map<String, MihrabPalette> = mapOf(
    "misty_sage" to MihrabPalette(
        key = "misty_sage",
        label = "Misty Sage",
        shortLabel = "Sage",
        isDark = true,
        swatch = Triple(Color(0xFF181F1D), Color(0xFF86B8A2), Color(0xFFD6B889)),
        bgMain = Color(0xFF181F1D),
        bgSurface = Color(0xFF202926),
        bgSurfaceAlt = Color(0xFF25302C),
        bgElevated = Color(0xFF26332F),
        bgActiveRow = Color(0xFF24352F),
        borderSubtle = Color(0xFF2E3C37),
        borderAccent = Color(0xFF4B6A5E),
        fgPrimary = Color(0xFFE6ECE8),
        fgSecondary = Color(0xFFA9B8B1),
        fgMuted = Color(0xFF83948C),
        accentPrimary = Color(0xFF86B8A2),
        accentWarm = Color(0xFFD6B889),
        accentDawn = Color(0xFF93B5C6),
        accentGentleRose = Color(0xFFD89592),
        pillSageBg = Color(0xFF243A32),
        pillWarmBg = Color(0xFF382F22),
        pillRoseBg = Color(0xFF3B2628),
        pillMutedBg = Color(0xFF28322E),
        alertAdhanBg = Color(0xFF1E332C),
        alertAdhanAccent = Color(0xFF86B8A2),
        alertIqamaBg = Color(0xFF332B1F),
        alertIqamaAccent = Color(0xFFD6B889),
        alertMissedBg = Color(0xFF382325),
        alertMissedAccent = Color(0xFFD89592),
        btnBg = Color(0xFF293531),
        btnHover = Color(0xFF33423D),
        btnFg = Color(0xFFDCE6E0),
        btnPrimaryBg = Color(0xFF76A891),
        btnPrimaryHover = Color(0xFF88B8A2),
        btnPrimaryFg = Color(0xFF131A17),
        inputBg = Color(0xFF151B19),
        inputBorder = Color(0xFF32413C),
        inputFocus = Color(0xFF76A891),
        trackBg = Color(0xFF2F3E39),
    ),
    "warm_linen" to MihrabPalette(
        key = "warm_linen",
        label = "Warm Linen",
        shortLabel = "Linen",
        isDark = false,
        swatch = Triple(Color(0xFFF4F1EA), Color(0xFF3B6956), Color(0xFF7C5929)),
        bgMain = Color(0xFFF4F1EA),
        bgSurface = Color(0xFFECE7DD),
        bgSurfaceAlt = Color(0xFFE4DDD0),
        bgElevated = Color(0xFFE3EBE5),
        bgActiveRow = Color(0xFFDCE8E0),
        borderSubtle = Color(0xFFD8D1C4),
        borderAccent = Color(0xFF98B5A5),
        fgPrimary = Color(0xFF2B3430),
        fgSecondary = Color(0xFF505D57),
        fgMuted = Color(0xFF5F6B65),
        accentPrimary = Color(0xFF3B6956),
        accentWarm = Color(0xFF7C5929),
        accentDawn = Color(0xFF466C82),
        accentGentleRose = Color(0xFF934542),
        pillSageBg = Color(0xFFD7E5DC),
        pillWarmBg = Color(0xFFEAE0CE),
        pillRoseBg = Color(0xFFEAD8D7),
        pillMutedBg = Color(0xFFE1DBD0),
        alertAdhanBg = Color(0xFFDDE9E2),
        alertAdhanAccent = Color(0xFF3B6956),
        alertIqamaBg = Color(0xFFEFE5D4),
        alertIqamaAccent = Color(0xFF7C5929),
        alertMissedBg = Color(0xFFEEDDDD),
        alertMissedAccent = Color(0xFF934542),
        btnBg = Color(0xFFE2DCD0),
        btnHover = Color(0xFFD7CFC0),
        btnFg = Color(0xFF2B3430),
        btnPrimaryBg = Color(0xFF426F5C),
        btnPrimaryHover = Color(0xFF365E4D),
        btnPrimaryFg = Color(0xFFF7F5F0),
        inputBg = Color(0xFFFAF8F4),
        inputBorder = Color(0xFFCFC7B8),
        inputFocus = Color(0xFF426F5C),
        trackBg = Color(0xFFCFDCD4),
    ),
    "twilight_mist" to MihrabPalette(
        key = "twilight_mist",
        label = "Twilight Mist",
        shortLabel = "Twilight",
        isDark = true,
        swatch = Triple(Color(0xFF1B1E26), Color(0xFF90B7C7), Color(0xFFD6BC8D)),
        bgMain = Color(0xFF1B1E26),
        bgSurface = Color(0xFF232732),
        bgSurfaceAlt = Color(0xFF282D3A),
        bgElevated = Color(0xFF272F3D),
        bgActiveRow = Color(0xFF27313D),
        borderSubtle = Color(0xFF313746),
        borderAccent = Color(0xFF546A7D),
        fgPrimary = Color(0xFFE6E8EE),
        fgSecondary = Color(0xFFA9B1C0),
        fgMuted = Color(0xFF858FA3),
        accentPrimary = Color(0xFF90B7C7),
        accentWarm = Color(0xFFD6BC8D),
        accentDawn = Color(0xFFA7A2C9),
        accentGentleRose = Color(0xFFD9979C),
        pillSageBg = Color(0xFF24343E),
        pillWarmBg = Color(0xFF363024),
        pillRoseBg = Color(0xFF3B282E),
        pillMutedBg = Color(0xFF2B303D),
        alertAdhanBg = Color(0xFF20303A),
        alertAdhanAccent = Color(0xFF90B7C7),
        alertIqamaBg = Color(0xFF332D22),
        alertIqamaAccent = Color(0xFFD6BC8D),
        alertMissedBg = Color(0xFF372429),
        alertMissedAccent = Color(0xFFD9979C),
        btnBg = Color(0xFF2B313F),
        btnHover = Color(0xFF353D4E),
        btnFg = Color(0xFFDFE3EC),
        btnPrimaryBg = Color(0xFF7FA9BA),
        btnPrimaryHover = Color(0xFF91B9C9),
        btnPrimaryFg = Color(0xFF151921),
        inputBg = Color(0xFF171A21),
        inputBorder = Color(0xFF343B4B),
        inputFocus = Color(0xFF7FA9BA),
        trackBg = Color(0xFF333C4D),
    ),
)

fun getMihrabPalette(key: String): MihrabPalette =
    MIHRAB_THEMES[key] ?: MIHRAB_THEMES.getValue("misty_sage")

fun nextMihrabThemeKey(current: String): String {
    val idx = THEME_ORDER.indexOf(current)
    return if (idx < 0) THEME_ORDER.first() else THEME_ORDER[(idx + 1) % THEME_ORDER.size]
}

val LocalMihrabPalette = staticCompositionLocalOf { MIHRAB_THEMES.getValue("misty_sage") }

@Composable
fun MihrabTheme(
    themeKey: String,
    content: @Composable () -> Unit,
) {
    val p = getMihrabPalette(themeKey)
    val colorScheme = if (p.isDark) {
        darkColorScheme(
            primary = p.accentPrimary,
            onPrimary = p.btnPrimaryFg,
            secondary = p.accentWarm,
            background = p.bgMain,
            onBackground = p.fgPrimary,
            surface = p.bgSurface,
            onSurface = p.fgPrimary,
            outline = p.borderSubtle,
        )
    } else {
        lightColorScheme(
            primary = p.accentPrimary,
            onPrimary = p.btnPrimaryFg,
            secondary = p.accentWarm,
            background = p.bgMain,
            onBackground = p.fgPrimary,
            surface = p.bgSurface,
            onSurface = p.fgPrimary,
            outline = p.borderSubtle,
        )
    }
    CompositionLocalProvider(LocalMihrabPalette provides p) {
        MaterialTheme(colorScheme = colorScheme, content = content)
    }
}
