package app.repairs.viewer

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.dp
import app.repairs.core.Summary
import app.repairs.ui.StatusMark

/**
 * Floating names with each status in words, so the colors on the model are never the only signal.
 * The most urgent parts get their label first; one that would overlap another is left out until there's room.
 */
@Composable
fun PartLabels(
    model: ModelViewState,
    summaries: Map<String, Summary>,
    selected: String?,
    colors: Boolean,
    modifier: Modifier,
    onSelect: (String) -> Unit,
) {
    val orbit = model.orbit ?: return
    val whole = model.whole ?: return
    // A part inside a closed cover has nothing to point at.
    val showing = model.spec.parts.filter { p ->
        p.id == selected || (selected == null && colors && p.id in model.parts && p.hiddenBy.all { it in model.away })
    }.sortedWith(compareByDescending<app.repairs.core.PartSpec> { it.id == selected }.thenByDescending { summaries[it.id]?.scale ?: -1.0 })
        .filter { p ->
            // The far side stays quiet unless it needs attention.
            val behind = (model.parts[p.id]?.center ?: return@filter false).minus(whole.center) dot orbit.outward
            p.id == selected || summaries[p.id]?.level?.needsAttention == true || behind > -whole.radius * 0.2f
        }
    Layout({
        showing.forEach { p ->
            val s = summaries.getValue(p.id)
            val shape = RoundedCornerShape(50)
            Row(
                Modifier.clip(shape).background(MaterialTheme.colorScheme.surfaceContainerLow.copy(alpha = 0.94f))
                    .border(1.dp, MaterialTheme.colorScheme.outlineVariant, shape)
                    .clickable(onClickLabel = "Show details") { onSelect(p.id) }
                    .padding(start = 4.dp, end = 10.dp, top = 4.dp, bottom = 4.dp),
                Arrangement.spacedBy(6.dp), Alignment.CenterVertically,
            ) {
                StatusMark(s.level, s.scale, 18.dp)
                Text(p.name, style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold, maxLines = 1)
                Text(s.word, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)
            }
        }
    }, modifier.clipToBounds()) { items, limits ->
        val labels = items.map { it.measure(Constraints(maxWidth = limits.maxWidth)) }
        val gap = 6.dp.toPx()
        val top = 88.dp.toPx()
        val bottom = limits.maxHeight - 56.dp.toPx()
        layout(limits.maxWidth, limits.maxHeight) {
            val taken = mutableListOf<Rect>()
            labels.forEachIndexed { i, label ->
                val at = model.parts[showing[i].id]?.let { orbit.project(it.center, limits.maxWidth, limits.maxHeight) } ?: return@forEachIndexed
                if (at.first !in 0f..limits.maxWidth.toFloat() || at.second !in 0f..limits.maxHeight.toFloat()) return@forEachIndexed
                val x = (at.first - label.width / 2).coerceIn(gap, maxOf(gap, limits.maxWidth - label.width - gap))
                val size = Size(label.width.toFloat(), label.height.toFloat())
                // On the part, or else nudged above or below it.
                val spot = listOf(0f, -1.15f, 1.15f, -2.3f, 2.3f)
                    .map { Rect(Offset(x, at.second - label.height / 2 + it * label.height), size) }
                    .firstOrNull { r -> r.top >= top && r.bottom <= bottom && taken.none { it.inflate(gap / 2).overlaps(r) } }
                    ?: return@forEachIndexed
                taken += spot
                label.place(spot.left.toInt(), spot.top.toInt())
            }
        }
    }
}
