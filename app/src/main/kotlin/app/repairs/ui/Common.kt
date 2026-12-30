package app.repairs.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import app.repairs.core.Level
import app.repairs.core.StatusColor

fun statusColor(scale: Double?) = Color(0xFF000000 or StatusColor.rgb(scale).toLong())

/** Black or white, whichever is easier to read on [background]. */
fun inkOn(background: Color): Color {
    val l = background.luminance()
    return if ((l + 0.05f) / 0.05f >= 1.05f / (l + 0.05f)) Color(0xFF101417) else Color.White
}

/** The colored round mark. Its icon differs by status, and words always sit beside it. */
@Composable
fun StatusMark(level: Level, scale: Double?, size: Dp = 26.dp) {
    val color = statusColor(scale)
    Box(Modifier.size(size).background(color, CircleShape), Alignment.Center) {
        Icon(Icons.of(level), null, Modifier.size(size * 0.66f), inkOn(color))
    }
}

@Composable
fun StatusChip(level: Level, scale: Double?, word: String, modifier: Modifier = Modifier) {
    val color = statusColor(scale)
    Row(
        modifier.background(color, RoundedCornerShape(50)).padding(start = 7.dp, end = 11.dp, top = 4.dp, bottom = 4.dp),
        Arrangement.spacedBy(5.dp), Alignment.CenterVertically,
    ) {
        Icon(Icons.of(level), null, Modifier.size(15.dp), inkOn(color))
        Text(word, color = inkOn(color), style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.SemiBold, maxLines = 1)
    }
}

@Composable
fun chipColors(plain: Color = Color.Transparent) = FilterChipDefaults.filterChipColors(
    containerColor = plain,
    selectedContainerColor = MaterialTheme.colorScheme.primary, selectedLabelColor = MaterialTheme.colorScheme.onPrimary,
)

@Composable
fun SectionTitle(text: String, modifier: Modifier = Modifier) = Text(
    text, modifier.semantics { heading() },
    style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurface,
)
