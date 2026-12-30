package app.repairs.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.SelectableDates
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TimePicker
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.material3.rememberTimePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.Saver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import app.repairs.core.Action
import app.repairs.core.Interval
import app.repairs.core.IntervalUnit
import app.repairs.core.ServiceEntry
import app.repairs.core.StatusEngine
import app.repairs.core.TaskSetting
import app.repairs.core.TaskSpec
import app.repairs.core.TaskStatus
import app.repairs.core.Template
import app.repairs.core.withCommas
import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneOffset

private const val MAX_NAME = 60
private const val MAX_NOTE = 2000
private const val MAX_MILES = 2_000_000
private val DateSaver = Saver<LocalDate, String>({ it.toString() }, { LocalDate.parse(it) })
private val TimeSaver = Saver<LocalTime?, String>({ it?.toString().orEmpty() }, { it.ifEmpty { null }?.let(LocalTime::parse) })

/** The one look all forms share. */
@Composable
fun FormDialog(
    title: String,
    onClose: () -> Unit,
    save: String = "Save",
    enabled: Boolean = true,
    onSave: () -> Unit,
    extra: @Composable () -> Unit = {},
    content: @Composable () -> Unit,
) = Dialog(onClose, DialogProperties(usePlatformDefaultWidth = false)) {
    Surface(
        Modifier.padding(20.dp).imePadding().widthIn(max = 480.dp).fillMaxWidth(),
        RoundedCornerShape(26.dp), MaterialTheme.colorScheme.surfaceContainerHigh,
    ) {
        Column(Modifier.padding(top = 22.dp, bottom = 12.dp)) {
            Text(title, Modifier.padding(horizontal = 22.dp), style = MaterialTheme.typography.titleLarge)
            Column(
                Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()).padding(22.dp, 14.dp),
                Arrangement.spacedBy(14.dp),
            ) { content() }
            Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp), Arrangement.End, Alignment.CenterVertically) {
                extra()
                TextButton(onClose) { Text("Cancel") }
                Button(onSave, Modifier.padding(start = 6.dp), enabled = enabled) { Text(save) }
            }
        }
    }
}

@Composable
fun ConfirmDialog(title: String, text: String, yes: String, onClose: () -> Unit, onYes: () -> Unit) =
    FormDialog(title, onClose, yes, onSave = onYes) { Text(text, style = MaterialTheme.typography.bodyLarge) }

@Composable
private fun Label(text: String) =
    Text(text, style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)

/** Whole miles. An odometer's tenths are dropped, never read as another digit. */
private fun milesIn(text: String): Int? =
    if (text.count { it == '.' } > 1) null else text.substringBefore('.').toIntOrNull()?.takeIf { it <= MAX_MILES }

@Composable
private fun NumberField(value: String, label: String, modifier: Modifier = Modifier, hint: String? = null, wrong: Boolean = false, onChange: (String) -> Unit) =
    OutlinedTextField(
        value, { new -> onChange(new.filter { it.isDigit() || it == '.' }.take(9)) }, modifier,
        label = { Text(label) }, supportingText = hint?.let { { Text(it) } }, isError = wrong, singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
    )

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun <T> Choices(options: List<Pair<T, String>>, chosen: T?, onChoose: (T) -> Unit) =
    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        options.forEach { (value, words) -> FilterChip(value == chosen, { onChoose(value) }, { Text(words) }, colors = chipColors()) }
    }

@Composable
private fun CheckRow(text: String, on: Boolean, onChange: (Boolean) -> Unit) = Row(
    Modifier.fillMaxWidth().toggleable(on, role = Role.Checkbox, onValueChange = onChange).heightIn(min = 44.dp),
    Arrangement.spacedBy(12.dp), Alignment.CenterVertically,
) {
    Checkbox(on, null)
    Text(text, style = MaterialTheme.typography.bodyLarge)
}

/** Days are whole days here, so the picker's UTC times convert without any time zone. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun DayPicker(start: LocalDate, allowed: (LocalDate) -> Boolean, onClose: () -> Unit, onPick: (LocalDate) -> Unit) {
    fun day(millis: Long) = Instant.ofEpochMilli(millis).atZone(ZoneOffset.UTC).toLocalDate()
    val picker = rememberDatePickerState(
        initialSelectedDateMillis = start.atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli(),
        selectableDates = object : SelectableDates {
            override fun isSelectableDate(utcTimeMillis: Long) = allowed(day(utcTimeMillis))
        },
    )
    DatePickerDialog(
        onClose,
        { TextButton({ picker.selectedDateMillis?.let { onPick(day(it)) } }, enabled = picker.selectedDateMillis != null) { Text("OK") } },
        dismissButton = { TextButton(onClose) { Text("Cancel") } },
    ) { DatePicker(picker) }
}

@Composable
private fun DoneDate(date: LocalDate, today: LocalDate, onChange: (LocalDate) -> Unit) {
    var picking by rememberSaveable { mutableStateOf(false) }
    val yesterday = today.minusDays(1)
    val other = date != today && date != yesterday
    Label("When was it done?")
    Choices(listOf(0 to "Today", 1 to "Yesterday", 2 to if (other) date.words() else "Pick a date"), if (other) 2 else if (date == today) 0 else 1) {
        when (it) { 0 -> onChange(today); 1 -> onChange(yesterday); else -> picking = true }
    }
    if (picking) DayPicker(date, { it <= today }, { picking = false }) { onChange(it); picking = false }
}

private fun kinds(task: TaskSpec) =
    listOf(task.action, Action.REPLACE, Action.REPAIR).distinct().filter { task.action != Action.VISIT || it == Action.VISIT }

/** Logs finished work, or corrects a past entry. Today is already chosen, so the usual case is one tap on Save. */
@Composable
fun LogForm(status: TaskStatus, editing: ServiceEntry?, actions: Actions, onClose: () -> Unit) {
    val task = status.task
    val mates = status.template.batchMates(task)
    var date by rememberSaveable(stateSaver = DateSaver) { mutableStateOf(editing?.date ?: status.today) }
    var action by rememberSaveable { mutableStateOf(editing?.action ?: task.action) }
    var miles by rememberSaveable { mutableStateOf(editing?.miles?.toString().orEmpty()) }
    var note by rememberSaveable { mutableStateOf(editing?.note.orEmpty()) }
    var also by rememberSaveable { mutableStateOf(emptyList<String>()) }
    val number = milesIn(miles)
    val ok = miles.isEmpty() || number != null
    FormDialog(if (editing == null) task.name else "Edit: ${task.name}", onClose, enabled = ok, onSave = {
        if (editing == null) actions.log(status.thing.id, listOf(task.id) + also, action, date, number, note)
        else actions.updateEntry(editing.copy(date = date, action = action, miles = number, note = note.trim()))
        onClose()
    }) {
        DoneDate(date, status.today) { date = it }
        val kinds = kinds(task)
        if (kinds.size > 1) {
            Label("What was done?")
            Choices(kinds.map { it to it.done }, action) { action = it }
            if (!StatusEngine.restartsCountdown(task, ServiceEntry("", "", "", action, date, updatedAt = 0))) {
                Text(
                    "This is kept in the history. It doesn't restart the countdown, because the part isn't new.",
                    style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
        if (status.template.model.tracksMileage) {
            NumberField(miles, "Mileage that day", Modifier.fillMaxWidth(), if (status.plan.miles != null) "Needed to track this by miles" else "Optional", !ok) { miles = it }
        }
        if (editing == null && mates.isNotEmpty()) {
            Label("Done at the same time?")
            Column {
                mates.forEach { m ->
                    CheckRow(m.name, m.id in also) { on -> also = if (on) also + m.id else also - m.id }
                }
            }
        }
        OutlinedTextField(
            note, { note = it.take(MAX_NOTE) }, Modifier.fillMaxWidth(), label = { Text("Note (optional)") },
            keyboardOptions = KeyboardOptions(KeyboardCapitalization.Sentences), maxLines = 5,
        )
    }
}

/** How often, how early to warn, and whether to remind at all. */
@Composable
fun ScheduleForm(status: TaskStatus, actions: Actions, onClose: () -> Unit) {
    val suggested = status.task.suggested
    val plan = status.plan
    var useSuggested by rememberSaveable { mutableStateOf(suggested != null && !plan.custom) }
    var count by rememberSaveable { mutableStateOf(plan.every?.count?.toString().orEmpty()) }
    var unit by rememberSaveable { mutableStateOf(plan.every?.unit ?: IntervalUnit.MONTHS) }
    var miles by rememberSaveable { mutableStateOf(plan.miles?.toString().orEmpty()) }
    val saved = status.warnSetting
    var warn by rememberSaveable { mutableIntStateOf(saved ?: 0) }
    var remind by rememberSaveable { mutableStateOf(status.remind) }
    val every = count.toIntOrNull()?.takeIf { it in 1..Interval.MAX }?.let { Interval(it, unit) }
    val distance = milesIn(miles)?.takeIf { it > 0 }
    val badCount = count.isNotEmpty() && every == null
    val badMiles = miles.isNotEmpty() && distance == null
    FormDialog("How often?", onClose, enabled = useSuggested || (!badCount && !badMiles), onSave = {
        actions.saveSetting(
            TaskSetting(
                status.thing.id, status.task.id,
                custom = !useSuggested && (every != null || distance != null || suggested != null),
                every = if (useSuggested) null else every, miles = if (useSuggested) null else distance,
                warnDays = warn.takeIf { it > 0 }, remind = remind, updatedAt = 0,
            ),
        )
        onClose()
    }) {
        if (suggested != null) {
            Choices(listOf(true to "Suggested", false to "My own"), useSuggested) { useSuggested = it }
        } else {
            Text("There's no suggested schedule with a reliable source for this, so set your own.", style = MaterialTheme.typography.bodyLarge)
        }
        if (useSuggested && suggested != null) {
            Text(StatusEngine.plan(status.task, null).describe(), style = MaterialTheme.typography.titleMedium)
            SourceLine(suggested.source)
        } else {
            NumberField(count, "Every", Modifier.fillMaxWidth(), wrong = badCount) { count = it }
            Choices(IntervalUnit.entries.map { it to it.word + "s" }, unit) { unit = it }
            if (status.template.model.tracksMileage) {
                NumberField(miles, "Or every this many miles", Modifier.fillMaxWidth(), "Whichever comes first", badMiles) { miles = it }
            }
        }
        Label("Warn me")
        val standard = StatusEngine.plan(status.task, null).warnDays
        Choices(listOf(0 to "Standard", 7 to "1 week early", 14 to "2 weeks", 30 to "1 month", 60 to "2 months"), warn) { warn = it }
        if (warn == 0 && useSuggested) {
            Text("Standard is ${plural(standard, "day")} early for this one.", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Row(
            Modifier.fillMaxWidth().toggleable(remind, role = Role.Switch, onValueChange = { remind = it }).heightIn(min = 48.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text("Send notifications for this", Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
            Switch(remind, null)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun VisitForm(status: TaskStatus, actions: Actions, onClose: () -> Unit) {
    val booked = status.appointment
    val mates = status.template.batchMates(status.task)
    var also by rememberSaveable { mutableStateOf(emptyList<String>()) }
    val start = booked?.date?.takeIf { it >= status.today } ?: status.today.plusDays(7)
    var date by rememberSaveable(stateSaver = DateSaver) { mutableStateOf(start) }
    var time by rememberSaveable(stateSaver = TimeSaver) { mutableStateOf(booked?.time) }
    var pickingDate by rememberSaveable { mutableStateOf(false) }
    var pickingTime by rememberSaveable { mutableStateOf(false) }
    FormDialog(
        if (booked == null) "Add the appointment" else "Change the appointment", onClose,
        onSave = { (listOf(status.task.id) + also).forEach { actions.book(status.thing.id, it, date, time) }; onClose() },
        extra = {
            if (booked != null) {
                TextButton({ actions.cancelVisit(status.thing.id, status.task.id); onClose() }) { Text("Remove it") }
            }
        },
    ) {
        Text("Reminders stay quiet until the appointment. The color changes only when you log the work.", style = MaterialTheme.typography.bodyLarge)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(true, { pickingDate = true }, { Text(date.words()) }, colors = chipColors())
            FilterChip(time != null, { if (time == null) pickingTime = true else time = null }, { Text(time?.words() ?: "Add a time") }, colors = chipColors())
        }
        if (mates.isNotEmpty()) {
            Label("Same appointment for these too?")
            Column {
                mates.forEach { m ->
                    CheckRow(m.name, m.id in also) { on -> also = if (on) also + m.id else also - m.id }
                }
            }
        }
    }
    if (pickingDate) DayPicker(date, { it >= status.today }, { pickingDate = false }) { date = it; pickingDate = false }
    if (pickingTime) {
        val clock = rememberTimePickerState(9, 0, false)
        FormDialog("What time?", { pickingTime = false }, "OK", onSave = { time = LocalTime.of(clock.hour, clock.minute); pickingTime = false }) {
            TimePicker(clock)
        }
    }
}

@Composable
fun MileageForm(current: StatusEngine.Odometer?, today: LocalDate, onClose: () -> Unit, onSave: (Int) -> Unit) {
    var miles by rememberSaveable { mutableStateOf("") }
    val number = milesIn(miles)
    FormDialog("Mileage today", onClose, enabled = number != null, onSave = { onSave(number!!); onClose() }) {
        NumberField(miles, "Miles on the odometer", Modifier.fillMaxWidth(), current?.let { "Last reading: ${it.miles.withCommas()} on ${it.asOf.words()}" }) { miles = it }
        if (number != null && current != null && number < current.miles) {
            Text(
                "That's lower than the last reading. Save it only if the last one was a mistake.",
                style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.error,
            )
        }
    }
}

@Composable
fun NameForm(title: String, start: String, onClose: () -> Unit, onSave: (String) -> Unit) {
    var name by rememberSaveable { mutableStateOf(start) }
    FormDialog(title, onClose, enabled = name.isNotBlank(), onSave = { onSave(name); onClose() }) { NameField(name) { name = it } }
}

@Composable
private fun NameField(name: String, onChange: (String) -> Unit) = OutlinedTextField(
    name, { onChange(it.take(MAX_NAME)) }, Modifier.fillMaxWidth(), label = { Text("Name") }, singleLine = true,
    keyboardOptions = KeyboardOptions(KeyboardCapitalization.Words),
)

@Composable
fun AddThingForm(templates: List<Template>, title: String, onClose: () -> Unit, onAdd: (String, String) -> Unit) {
    var chosen by rememberSaveable { mutableStateOf(templates.first().id) }
    var name by rememberSaveable { mutableStateOf("") }
    val template = templates.first { it.id == chosen }
    FormDialog(title, onClose, "Add", onSave = { onAdd(chosen, name.ifBlank { template.model.name }) }) {
        if (templates.size > 1) Choices(templates.map { it.id to it.model.name }, chosen) { chosen = it }
        NameField(name) { name = it }
        Text("Leave the name empty to call it \"${template.model.name}\".", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}
