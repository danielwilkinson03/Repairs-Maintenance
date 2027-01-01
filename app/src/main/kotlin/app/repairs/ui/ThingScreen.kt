package app.repairs.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import app.repairs.core.Bounds
import app.repairs.core.Category
import app.repairs.core.PartSpec
import app.repairs.core.ServiceEntry
import app.repairs.core.StatusEngine
import app.repairs.core.Summary
import app.repairs.core.TaskStatus
import app.repairs.core.Template
import app.repairs.core.Thing
import app.repairs.core.withCommas
import app.repairs.viewer.modelSurface
import app.repairs.viewer.ModelViewState
import app.repairs.viewer.Paint
import app.repairs.viewer.PartLabels
import app.repairs.viewer.Tapped
import kotlinx.coroutines.launch

private const val COAT = 0.58f
private const val COAT_GRAY = 0.35f
private const val COAT_BEHIND = 0.22f

@Composable
fun ThingScreen(state: AppState, thing: Thing, template: Template, startPart: String?, actions: Actions, back: () -> Unit) {
    val statuses = state.of(thing.id)
    val byPart = remember(statuses, template) { template.model.parts.associateWith { p -> statuses.filter { it.task.part == p.id } } }
    val summaries = remember(byPart) { byPart.map { (p, s) -> p.id to Summary.of(s) }.toMap() }

    var selected by rememberSaveable { mutableStateOf(startPart?.takeIf { template.part(it) != null }) }
    var inside by rememberSaveable { mutableStateOf(false) }
    var openCovers by rememberSaveable { mutableStateOf(emptyList<String>()) }
    var colors by rememberSaveable { mutableStateOf(true) }
    val model = remember(template) { ModelViewState(template.folder, template.model, template.design) }
    val scope = rememberCoroutineScope()

    model.away = buildSet {
        addAll(openCovers)
        if (inside) addAll(template.model.covers.map { it.id })
        selected?.let { addAll(template.part(it)?.hiddenBy.orEmpty()) }
    }
    model.paints = summaries.mapNotNull { (id, s) ->
        val chosen = id == selected
        if (!chosen && (!colors || s.total == 0)) return@mapNotNull null
        val strength = when {
            chosen -> COAT
            selected != null -> COAT_BEHIND
            s.scale == null -> COAT_GRAY
            else -> COAT
        }
        id to Paint(app.repairs.core.StatusColor.rgb(s.scale), strength, chosen)
    }.toMap()

    // Moves in on the chosen part once the model is ready, and back out when it's closed.
    val ready = model.orbit != null
    var shownPart by remember(model) { mutableStateOf<String?>(null) }
    // A part that rides on a door has a new place once the door has opened, so follow it there.
    var shownAt by remember(model) { mutableStateOf<Bounds?>(null) }
    val partAt = selected?.let { model.parts[it] }
    LaunchedEffect(selected, ready, partAt) {
        if (!ready || (selected == shownPart && partAt == shownAt)) return@LaunchedEffect
        shownPart = selected
        shownAt = partAt
        selected?.let { model.showPart(it) } ?: model.showWhole()
    }
    BackHandler(selected != null) { selected = null }

    Column(Modifier.fillMaxSize()) {
        Box(Modifier.fillMaxWidth().weight(0.47f).background(stage())) {
            // Claude can change a model while it is on screen. The new one starts on a fresh surface.
            key(model) {
                modelSurface.Draw(model, { tapped ->
                    when (tapped) {
                        is Tapped.Part -> selected = tapped.id
                        is Tapped.Cover -> openCovers = if (tapped.id in openCovers) openCovers - tapped.id else openCovers + tapped.id
                        Tapped.Nothing -> selected = null
                    }
                }, Modifier.fillMaxSize())
            }
            if (model.failed) {
                Text("This model couldn't be shown. The list below still works.", Modifier.align(Alignment.Center).padding(32.dp))
            } else if (!ready) {
                CircularProgressIndicator(Modifier.align(Alignment.Center))
            }
            PartLabels(model, summaries, selected, colors, Modifier.fillMaxSize()) { selected = it }
            TopBar(thing, actions, back, Modifier.statusBarsPadding())
            ViewChips(
                template, inside, colors, Modifier.align(Alignment.BottomStart),
                onInside = { inside = it; if (!it) openCovers = emptyList() }, onColors = { colors = it },
                onWhole = { scope.launch { model.showWhole() } }, onView = { v -> scope.launch { model.show(v) } },
            )
        }
        Surface(Modifier.fillMaxWidth().weight(0.53f), color = MaterialTheme.colorScheme.background) {
            val part = selected?.let(template::part)
            if (part == null) PartList(state, thing, template, byPart, summaries, actions) { selected = it }
            else PartDetail(part, byPart.getValue(part), summaries.getValue(part.id), actions) { selected = null }
        }
    }
}

@Composable
private fun stage() = MaterialTheme.colorScheme.run { Brush.verticalGradient(listOf(surfaceContainer, surfaceContainerHighest)) }

@Composable
private fun TopBar(thing: Thing, actions: Actions, back: () -> Unit, modifier: Modifier) {
    var menu by remember { mutableStateOf(false) }
    var renaming by rememberSaveable { mutableStateOf(false) }
    var deleting by rememberSaveable { mutableStateOf(false) }
    // Fades out what is behind, so the name stays readable when the model is close.
    val fade = Brush.verticalGradient(listOf(MaterialTheme.colorScheme.surfaceContainer.copy(alpha = 0.92f), Color.Transparent))
    Row(Modifier.background(fade).then(modifier).fillMaxWidth().padding(start = 4.dp, end = 4.dp, bottom = 12.dp), verticalAlignment = Alignment.CenterVertically) {
        IconButton(back) { Icon(Icons.Back, "Back") }
        Text(
            thing.name, Modifier.weight(1f).semantics { heading() },
            style = MaterialTheme.typography.titleLarge, maxLines = 1, overflow = TextOverflow.Ellipsis,
        )
        Box {
            IconButton({ menu = true }) { Icon(Icons.More, "More options") }
            DropdownMenu(menu, { menu = false }) {
                DropdownMenuItem({ Text("Rename") }, { menu = false; renaming = true })
                DropdownMenuItem({ Text("Delete") }, { menu = false; deleting = true })
            }
        }
    }
    if (renaming) NameForm("Rename", thing.name, { renaming = false }) { actions.renameThing(thing.id, it) }
    if (deleting) {
        ConfirmDialog(
            "Delete ${thing.name}?", "Its whole history goes too. Only a backup file saved before now can bring it back.",
            "Delete", { deleting = false },
        ) { deleting = false; actions.deleteThing(thing.id) }
    }
}

@Composable
private fun ViewChips(
    template: Template, inside: Boolean, colors: Boolean, modifier: Modifier,
    onInside: (Boolean) -> Unit, onColors: (Boolean) -> Unit, onWhole: () -> Unit, onView: (app.repairs.core.ViewSpec) -> Unit,
) = Row(
    modifier.horizontalScroll(rememberScrollState()).padding(horizontal = 12.dp, vertical = 2.dp),
    Arrangement.spacedBy(8.dp), Alignment.CenterVertically,
) {
    val look = chipColors(MaterialTheme.colorScheme.surfaceContainerLow.copy(alpha = 0.85f))
    if (template.model.covers.isNotEmpty()) FilterChip(inside, { onInside(!inside) }, { Text("See inside") }, colors = look)
    FilterChip(colors, { onColors(!colors) }, { Text("Colors") }, colors = look)
    FilterChip(false, onWhole, { Text("Whole view") }, colors = look)
    // A view with a part's id is for zooming in on that part, not a button.
    template.model.views.filter { template.part(it.id) == null }.forEach { v -> FilterChip(false, { onView(v) }, { Text(v.name) }, colors = look) }
}

private fun bottomSpace(bars: PaddingValues) = PaddingValues(16.dp, 12.dp, 16.dp, bars.calculateBottomPadding() + 20.dp)

@Composable
private fun PartList(
    state: AppState, thing: Thing, template: Template, byPart: Map<PartSpec, List<TaskStatus>>,
    summaries: Map<String, Summary>, actions: Actions, onSelect: (String) -> Unit,
) {
    LazyColumn(
        contentPadding = bottomSpace(WindowInsets.navigationBars.asPaddingValues()),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        item { ScaleKey() }
        if (template.tasks.any { it.suggested != null }) item { ScheduleNote(template.category) }
        if (template.model.tracksMileage) item { MileageRow(state, thing, actions) }
        // Parts only some versions have come last, under a heading that says who they are for.
        val (always, sometimes) = template.model.parts.partition { it.onlyIf == null }
        val groups = always.groupBy { it.group } + sometimes.groupBy { it.onlyIf }
        groups.forEach { (group, parts) ->
            item(group ?: "") {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    if (group != null) SectionTitle(group, Modifier.padding(top = 4.dp))
                    if (parts.any { it.onlyIf != null }) {
                        Text(
                            "If yours doesn't have these, skip them. They stay out of your counts and reminders until you log one of them.",
                            style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    Panel {
                        parts.forEachIndexed { i, part ->
                            if (i > 0) HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                            PartRow(part, byPart.getValue(part), summaries.getValue(part.id)) { onSelect(part.id) }
                        }
                    }
                }
            }
        }
    }
}

/** What the colors mean, in words. */
@Composable
private fun ScaleKey() = Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
    val stops = Array(11) { statusColor(it / 10.0) }
    Box(Modifier.fillMaxWidth().height(8.dp).drawBehind { drawRoundRect(Brush.horizontalGradient(stops.toList()), cornerRadius = CornerRadius(size.height / 2)) })
    Row(Modifier.fillMaxWidth(), Arrangement.SpaceBetween) {
        listOf("New", "OK", "Due soon", "Due").forEach {
            Text(it, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
    Text("Gray means nothing is logged yet.", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
}

/** The model stands in for many makes, so its suggested schedules can't be right for every one. */
@Composable
private fun ScheduleNote(category: Category) = Text(
    when (category) {
        Category.VEHICLES -> "Most suggested schedules here are for one maker's car, named on each part. Yours may differ, so check your owner's manual. Tap a part, then Change, to set your own."
        Category.HOME, Category.APPLIANCES -> "Suggested schedules may not fit your make or model, so check your manual. Tap a part, then Change, to set your own."
        Category.PEOPLE -> "Suggested schedules are general. Tap a part, then Change, to set your own."
    },
    style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
)

@Composable
private fun MileageRow(state: AppState, thing: Thing, actions: Actions) {
    var editing by rememberSaveable { mutableStateOf(false) }
    val odometer = remember(state.records, thing.id) { StatusEngine.Odometer.from(state.records.ofThing(thing.id)) }
    Panel {
        Row(Modifier.padding(start = 16.dp, end = 8.dp, top = 4.dp, bottom = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(odometer?.let { "${it.miles.withCommas()} miles" } ?: "No mileage yet", style = MaterialTheme.typography.titleMedium)
                if (odometer != null) {
                    Text("As of ${odometer.asOf.words()}", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            TextButton({ editing = true }) { Text(if (odometer == null) "Add mileage" else "Update") }
        }
    }
    if (editing) MileageForm(odometer, state.today, { editing = false }) { actions.addMileage(thing.id, state.today, it) }
}

@Composable
private fun PartRow(part: PartSpec, tasks: List<TaskStatus>, summary: Summary, onClick: () -> Unit) {
    val last = tasks.mapNotNull { it.history.firstOrNull() }.maxByOrNull { it.date }
    Row(
        Modifier.fillMaxWidth().clickable(onClickLabel = "Show details", onClick = onClick).heightIn(min = 60.dp).padding(16.dp, 10.dp),
        Arrangement.spacedBy(12.dp), Alignment.CenterVertically,
    ) {
        StatusMark(summary.level, summary.scale)
        Column(Modifier.weight(1f)) {
            Text(part.name, style = MaterialTheme.typography.titleMedium)
            Text(
                last?.let { "${it.action.done} ${it.date.words()}" } ?: "Nothing logged",
                style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        Column(horizontalAlignment = Alignment.End) {
            Text(summary.word, style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.SemiBold)
            if (summary.unknown > 0 && summary.level.known) {
                Text("${summary.unknown} not tracked", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
private fun PartDetail(part: PartSpec, tasks: List<TaskStatus>, summary: Summary, actions: Actions, close: () -> Unit) {
    LazyColumn(
        contentPadding = bottomSpace(WindowInsets.navigationBars.asPaddingValues()),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(part.name, Modifier.weight(1f).semantics { heading() }, style = MaterialTheme.typography.headlineMedium)
                if (tasks.size > 1) StatusChip(summary.level, summary.scale, summary.word)
                IconButton(close) { Icon(Icons.Close, "Back to all parts") }
            }
            if (part.onlyIf != null) Text(part.onlyIf!!, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        items(tasks, key = { it.key }) { TaskCard(it, actions) }
    }
}

private enum class Form { LOG, SCHEDULE, VISIT }

@Composable
private fun TaskCard(s: TaskStatus, actions: Actions) {
    var form by rememberSaveable { mutableStateOf<Form?>(null) }
    val quiet = MaterialTheme.colorScheme.onSurfaceVariant
    Panel {
        Column(Modifier.padding(16.dp), Arrangement.spacedBy(12.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.Top) {
                Text(s.task.name, Modifier.weight(1f), style = MaterialTheme.typography.titleLarge)
                StatusChip(s.level, s.scale, s.word)
            }
            Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                Fact("Last ${s.task.action.done.lowercase()}", s.lastDone?.date?.words() ?: "No record", s.lastDone?.let { relative(it.date, s.today) }, Modifier.weight(1f))
                val byMiles = s.milesReached || s.dueDate == null
                val next = (if (byMiles) s.dueMiles?.let { "${it.withCommas()} mi" } else null) ?: s.dueDate?.words() ?: "Not known"
                val more = when {
                    s.milesReached -> "Reached"
                    s.dueDate != null && s.dueDate!! < s.today -> relative(s.dueDate!!, s.today)
                    s.dueDate != null && s.dueMiles != null -> "${relative(s.dueDate!!, s.today)}, or ${s.dueMiles!!.withCommas()} mi"
                    s.dueDate != null -> relative(s.dueDate!!, s.today)
                    s.estimatedDate != null -> "around ${s.estimatedDate!!.words()}, going by past driving"
                    else -> null
                }
                Fact("Next due", next, more, Modifier.weight(1f))
            }
            if (!s.level.known) {
                Text(dueText(s), style = MaterialTheme.typography.bodyMedium, color = quiet)
            } else if (s.needsMileage) {
                Text("Add the mileage from the last time to track this by miles too.", style = MaterialTheme.typography.bodyMedium, color = quiet)
            }
            s.task.professional?.let { why ->
                Surface(shape = RoundedCornerShape(12.dp), color = MaterialTheme.colorScheme.secondaryContainer) {
                    Row(Modifier.fillMaxWidth().padding(12.dp), Arrangement.spacedBy(10.dp)) {
                        Icon(Icons.Warning, null, Modifier.size(20.dp))
                        Column {
                            Text("Consider a professional", style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.SemiBold)
                            Text(why, style = MaterialTheme.typography.bodyMedium)
                        }
                    }
                }
            }
            s.appointment?.let { visit ->
                Surface(shape = RoundedCornerShape(12.dp), color = MaterialTheme.colorScheme.primaryContainer) {
                    Row(Modifier.fillMaxWidth().padding(start = 12.dp), Arrangement.spacedBy(10.dp), Alignment.CenterVertically) {
                        Icon(Icons.Event, null, Modifier.size(20.dp))
                        val at = visit.date.words() + visit.time?.let { ", ${it.words()}" }.orEmpty()
                        Text(if (s.appointmentPassed) "Was booked for $at. If it was done, log it." else "Booked for $at", Modifier.weight(1f).padding(vertical = 12.dp))
                        TextButton({ form = Form.VISIT }) { Text("Change") }
                    }
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Button({ form = Form.LOG }, Modifier.weight(1f)) { Text(s.task.action.button) }
                if (s.appointment == null) {
                    OutlinedButton({ form = Form.VISIT }, border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline)) { Text("I booked it") }
                }
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    Text(s.plan.describe(), style = MaterialTheme.typography.bodyLarge)
                    when {
                        s.plan.source != null -> SourceLine(s.plan.source!!)
                        s.plan.isSet -> Text("Set by you", style = MaterialTheme.typography.bodySmall, color = quiet)
                    }
                    if (!s.remind) Text("Notifications are off for this", style = MaterialTheme.typography.bodySmall, color = quiet)
                }
                TextButton({ form = Form.SCHEDULE }) { Text(if (s.plan.isSet) "Change" else "Set") }
            }
            if (s.history.isNotEmpty()) {
                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                History(s, actions)
            }
        }
    }
    when (form) {
        Form.LOG -> LogForm(s, null, actions) { form = null }
        Form.SCHEDULE -> ScheduleForm(s, actions) { form = null }
        Form.VISIT -> VisitForm(s, actions) { form = null }
        null -> Unit
    }
}

@Composable
private fun Fact(label: String, value: String, more: String?, modifier: Modifier) = Column(modifier) {
    Text(label, style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
    Text(value, style = MaterialTheme.typography.titleMedium)
    if (more != null) Text(more, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
}

private const val RECENT = 3

@Composable
private fun History(s: TaskStatus, actions: Actions) {
    var all by rememberSaveable { mutableStateOf(false) }
    var editing by rememberSaveable { mutableStateOf<String?>(null) }
    var deleting by rememberSaveable { mutableStateOf<String?>(null) }
    fun find(id: String?): ServiceEntry? = s.history.firstOrNull { it.id == id }
    Column {
        Text("History", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
        (if (all) s.history else s.history.take(RECENT)).forEach { e ->
            var menu by remember(e.id) { mutableStateOf(false) }
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f).padding(vertical = 6.dp)) {
                    val miles = e.miles?.let { " at ${it.withCommas()} mi" }.orEmpty()
                    Text("${e.date.words()} · ${e.action.done}$miles", style = MaterialTheme.typography.bodyLarge)
                    if (e.note.isNotBlank()) Text(e.note, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Box {
                    IconButton({ menu = true }) { Icon(Icons.More, "Options for ${e.date.words()}") }
                    DropdownMenu(menu, { menu = false }) {
                        DropdownMenuItem({ Text("Edit") }, { menu = false; editing = e.id })
                        DropdownMenuItem({ Text("Delete") }, { menu = false; deleting = e.id })
                    }
                }
            }
        }
        if (s.history.size > RECENT) TextButton({ all = !all }) { Text(if (all) "Show fewer" else "Show all ${s.history.size}") }
    }
    find(editing)?.let { LogForm(s, it, actions) { editing = null } }
    find(deleting)?.let { e ->
        ConfirmDialog("Delete this entry?", "${e.date.words()} · ${e.action.done}", "Delete", { deleting = null }) {
            deleting = null
            actions.deleteEntry(e.id)
        }
    }
}
