package app.repairs.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

// Quiet blue-grays, so the status colors are the only strong colors on screen.
private val Light = lightColorScheme(
    primary = Color(0xFF1F5A73), onPrimary = Color.White,
    primaryContainer = Color(0xFFD5E7EF), onPrimaryContainer = Color(0xFF0B2C3A),
    secondary = Color(0xFF4C616B), onSecondary = Color.White,
    secondaryContainer = Color(0xFFDCE5EA), onSecondaryContainer = Color(0xFF17262D),
    background = Color(0xFFF3F5F6), onBackground = Color(0xFF14191C),
    surface = Color(0xFFF3F5F6), onSurface = Color(0xFF14191C), onSurfaceVariant = Color(0xFF4A555B),
    surfaceContainerLowest = Color.White, surfaceContainerLow = Color.White, surfaceContainer = Color(0xFFEAEEF0),
    surfaceContainerHigh = Color(0xFFFBFCFC), surfaceContainerHighest = Color(0xFFDFE5E8),
    outline = Color(0xFF6F7B81), outlineVariant = Color(0xFFD2DADE),
)
private val Dark = darkColorScheme(
    primary = Color(0xFF8CCBE4), onPrimary = Color(0xFF06303F),
    primaryContainer = Color(0xFF1C4A5D), onPrimaryContainer = Color(0xFFD5ECF6),
    secondary = Color(0xFFB4C8D2), onSecondary = Color(0xFF1F3139),
    secondaryContainer = Color(0xFF2B3A42), onSecondaryContainer = Color(0xFFD7E4EB),
    background = Color(0xFF101417), onBackground = Color(0xFFE4E9EB),
    surface = Color(0xFF101417), onSurface = Color(0xFFE4E9EB), onSurfaceVariant = Color(0xFFAAB6BC),
    surfaceContainerLowest = Color(0xFF0B0E10), surfaceContainerLow = Color(0xFF1A2024), surfaceContainer = Color(0xFF1D2428),
    surfaceContainerHigh = Color(0xFF232B30), surfaceContainerHighest = Color(0xFF2D373D),
    outline = Color(0xFF84919A), outlineVariant = Color(0xFF333E45),
)

private val base = Typography()
private val Type = base.copy(
    headlineMedium = base.headlineMedium.copy(fontWeight = FontWeight.SemiBold, fontSize = 27.sp, letterSpacing = (-0.3).sp),
    titleLarge = base.titleLarge.copy(fontWeight = FontWeight.SemiBold, fontSize = 21.sp),
    titleMedium = base.titleMedium.copy(fontWeight = FontWeight.SemiBold, letterSpacing = 0.sp),
    bodyMedium = base.bodyMedium.copy(letterSpacing = 0.1.sp),
)

@Composable
fun RepairsTheme(dark: Boolean = isSystemInDarkTheme(), content: @Composable () -> Unit) =
    MaterialTheme(colorScheme = if (dark) Dark else Light, typography = Type, content = content)
