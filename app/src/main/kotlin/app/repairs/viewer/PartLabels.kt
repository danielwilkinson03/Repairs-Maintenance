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
import androidx.compose.runtime.remember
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
import app.repairs.core.Bounds
import app.repairs.core.Orbit
import app.repairs.core.Summary
import app.repairs.ui.StatusMark
import kotlin.math.roundToInt

/**
 * Floating names with each status in words, so the colors on the model are never the only signal.
 * The most urgent parts get their label first; one that would overlap another is left out until there's room.
 * The selected part's label sits beside it, because on a small part it would hide the part itself.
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
        p.id == selected || (selected == null && colors && p.id in model.parts && summaries[p.id]?.total != 0 && p.hiddenBy.all { it in model.away })
    }.sortedWith(compareByDescending<app.repairs.core.PartSpec> { it.id == selected }.thenByDescending { summaries[it.id]?.scale ?: -1.0 })
        .filter { p ->
            // The far side stays quiet unless it needs attention.
            val behind = (model.parts[p.id]?.center ?: return@filter false).minus(whole.center) dot orbit.outward
            p.id == selected || summaries[p.id]?.level?.needsAttention == true || behind > -whole.radius * 0.2f
        }
    val place = remember(selected) { SelectedPlace() }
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
                if (showing[i].id == selected) {
                    val middle = Offset(at.first, at.second)
                    val part = outline(model.parts.getValue(selected), orbit, limits.maxWidth, limits.maxHeight)
                    val area = Rect(gap, top, limits.maxWidth - gap, bottom)
                    val spot = place.beside(part, middle, Size(label.width.toFloat(), label.height.toFloat()), area, gap)
                    label.place(spot.left.roundToInt(), spot.top.roundToInt())
                    return@forEachIndexed
                }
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

/**
 * The area a part covers on screen, a little generous because it's measured from the box around the part.
 * Null when the camera is so close that some of the part is behind it.
 */
internal fun outline(part: Bounds, orbit: Orbit, width: Int, height: Int): Rect? {
    val points = part.corners().map { orbit.project(it, width, height) ?: return null }
    return Rect(points.minOf { it.first }, points.minOf { it.second }, points.maxOf { it.first }, points.maxOf { it.second })
}

/** Where the selected part's label goes. Keeps to one side of the part while it fits, so it doesn't jump about as the model turns. */
internal class SelectedPlace {
    private var side = 0

    /** Above the part, or else below, left or right of it. On its [middle] if it's too big to leave room beside it. */
    fun beside(part: Rect?, middle: Offset, label: Size, area: Rect, gap: Float): Rect {
        fun onScreen(x: Float, y: Float) = Rect(
            Offset(
                x.coerceIn(area.left, maxOf(area.left, area.right - label.width)),
                y.coerceIn(area.top, maxOf(area.top, area.bottom - label.height)),
            ),
            label,
        )
        val x = middle.x - label.width / 2
        val y = middle.y - label.height / 2
        if (part == null) return onScreen(x, y)
        val sides = listOf(
            onScreen(x, part.top - gap - label.height),
            onScreen(x, part.bottom + gap),
            onScreen(part.left - gap - label.width, y),
            onScreen(part.right + gap, y),
        )
        val best = (listOf(side) + sides.indices).firstOrNull { !sides[it].overlaps(part) } ?: return onScreen(x, y)
        side = best
        return sides[best]
    }
}
