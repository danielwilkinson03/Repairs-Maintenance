package app.repairs.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import app.repairs.BuildConfig
import app.repairs.core.Category
import app.repairs.core.Summary
import app.repairs.core.TaskStatus
import app.repairs.core.Thing

private const val FEW = 4

@Composable
fun HomeScreen(state: AppState, actions: Actions, open: (Place) -> Unit, turnOnReminders: () -> Unit) {
    var adding by rememberSaveable { mutableStateOf<Category?>(null) }
    var showAll by rememberSaveable { mutableStateOf(false) }
    val attention = state.attention
    val safe = WindowInsets.safeDrawing.asPaddingValues()
    LazyColumn(
        contentPadding = PaddingValues(16.dp, safe.calculateTopPadding() + 8.dp, 16.dp, safe.calculateBottomPadding() + 24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Text("Repairs & Maintenance", Modifier.weight(1f).semantics { heading() }, style = MaterialTheme.typography.headlineMedium)
                IconButton({ open(Place.Settings) }) { Icon(Icons.Settings, "Settings") }
            }
        }
        if (state.records.things.isNotEmpty()) {
            item { SectionTitle(if (attention.isEmpty()) "Nothing is due" else "Needs attention", Modifier.padding(top = 4.dp)) }
            if (attention.isEmpty()) item { NothingDue(state) }
            else item {
                Panel {
                    val shown = if (showAll) attention else attention.take(FEW)
                    shown.forEachIndexed { i, s ->
                        if (i > 0) HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                        AttentionRow(s) { open(Place.OneThing(s.thing.id, s.task.part)) }
                    }
                    if (attention.size > FEW) {
                        TextButton({ showAll = !showAll }, Modifier.padding(horizontal = 4.dp)) {
                            Text(if (showAll) "Show fewer" else "Show all ${attention.size}")
                        }
                    }
                }
            }
            if (!state.remindersOn) item { RemindersOff(turnOnReminders) }
        } else {
            item {
                Text(
                    "Add something you look after. Then tap its parts to log when they were last done and see what's coming due.",
                    color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyLarge,
                )
            }
        }
        items(Category.entries, key = { it.name }) { category ->
            val templates = state.catalog.offered(category, BuildConfig.DEBUG)
            val things = state.records.things.filter { state.catalog[it.templateId]?.category == category }.sortedBy { it.name.lowercase() }
            Column(Modifier.padding(top = 8.dp), Arrangement.spacedBy(8.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Icon(Icons.of(category), null, Modifier.size(20.dp), MaterialTheme.colorScheme.onSurfaceVariant)
                    SectionTitle(category.title)
                }
                Panel {
                    things.forEach { thing ->
                        ThingRow(thing, state.of(thing.id)) { open(Place.OneThing(thing.id)) }
                        HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                    }
                    if (templates.isEmpty()) {
                        Text(
                            "3D models for this are still being made.", Modifier.padding(16.dp),
                            color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium,
                        )
                    } else {
                        TextButton({ adding = category }, Modifier.padding(4.dp)) {
                            Icon(Icons.Add, null, Modifier.size(20.dp))
                            Spacer(Modifier.size(6.dp))
                            Text(if (category == Category.HOME) "Add a home" else "Add ${article(category.thing)}")
                        }
                    }
                }
            }
        }
    }
    adding?.let { category ->
        AddThingForm(state.catalog.offered(category, BuildConfig.DEBUG), "Add ${article(category.thing)}", { adding = null }) { template, name ->
            adding = null
            actions.addThing(template, name) { id -> open(Place.OneThing(id)) }
        }
    }
}

private fun article(word: String) = if (word.first() in "aeiou") "an $word" else "a $word"

@Composable
fun Panel(modifier: Modifier = Modifier, content: @Composable () -> Unit) = Surface(
    modifier.fillMaxWidth(), RoundedCornerShape(18.dp), MaterialTheme.colorScheme.surfaceContainerLow,
) { Column { content() } }

@Composable
private fun AttentionRow(s: TaskStatus, onClick: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().clickable(onClickLabel = "Open", onClick = onClick).padding(horizontal = 16.dp, vertical = 13.dp),
        Arrangement.spacedBy(12.dp), Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text(s.task.name, style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
            val visit = s.appointment
            val line = when {
                s.appointmentPassed -> "Booked for ${visit!!.date.words()}. Was it done?"
                visit != null -> "Booked for ${visit.date.words()}"
                else -> dueText(s)
            }
            Text(
                "${s.thing.name} · $line",
                style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        StatusChip(s.level, s.scale, s.word)
    }
}

@Composable
private fun ThingRow(thing: Thing, statuses: List<TaskStatus>, onClick: () -> Unit) {
    val summary = Summary.of(statuses)
    val due = statuses.count { it.level.needsAttention }
    val line = listOfNotNull(
        if (due > 0) "$due due or due soon" else null,
        when {
            statuses.all { it.history.isEmpty() } -> "Nothing logged yet"
            summary.unknown > 0 -> "${summary.unknown} of ${summary.total} not tracked yet"
            due == 0 -> "All up to date"
            else -> null
        },
    ).joinToString(" · ")
    Row(
        Modifier.fillMaxWidth().clickable(onClickLabel = "Open", onClick = onClick).heightIn(min = 64.dp).padding(16.dp, 12.dp),
        Arrangement.spacedBy(12.dp), Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text(thing.name, style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
            Text(line, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        StatusChip(summary.level, summary.scale, summary.word)
    }
}

@Composable
private fun NothingDue(state: AppState) {
    val next = state.next
    Panel {
        Text(
            if (next != null) "Next up: ${next.task.name} on ${next.thing.name}, ${relative(next.nextDate!!, state.today)}."
            else "Log when things were last done, and what's coming up will show here.",
            Modifier.padding(16.dp), style = MaterialTheme.typography.bodyLarge,
        )
    }
}

@Composable
private fun RemindersOff(turnOn: () -> Unit) = Surface(
    Modifier.fillMaxWidth(), RoundedCornerShape(18.dp), MaterialTheme.colorScheme.primaryContainer,
) {
    Row(Modifier.padding(start = 16.dp, end = 8.dp, top = 8.dp, bottom = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        Text("Get a notification before things are due.", Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
        TextButton(turnOn) { Text("Turn on") }
    }
}
