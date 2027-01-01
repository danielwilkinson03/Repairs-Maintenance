package app.repairs.core

import java.time.LocalDate
import java.time.temporal.ChronoUnit
import kotlin.math.ceil
import kotlin.math.roundToInt

/** From best to worst, with the words that always go with the color. */
enum class Level(val word: String) {
    NO_RECORD("No record"),
    NO_SCHEDULE("No schedule set"),
    NEEDS_MILEAGE("Needs mileage"),
    GOOD("Good"),
    OK("OK"),
    SOON("Due soon"),
    DUE("Due"),
    ;

    val known: Boolean get() = this >= GOOD
    val needsAttention: Boolean get() = this >= SOON
}

/** The interval in force for a task: Daniel's own, or the suggested one with its source. */
data class Plan(val every: Interval?, val miles: Int?, val source: Source?, val warnDays: Int, val custom: Boolean) {
    val isSet: Boolean get() = every != null || miles != null

    fun describe(): String = when {
        every != null && miles != null -> "Every ${every.each()} or ${miles.withCommas()} miles, whichever comes first"
        every != null -> "Every ${every.each()}"
        miles != null -> "Every ${miles.withCommas()} miles"
        else -> "No schedule set"
    }
}

data class TaskStatus(
    val thing: Thing,
    val template: Template,
    val task: TaskSpec,
    val plan: Plan,
    val level: Level,
    /** 0 is just done, 1 is due. Null when unknown. */
    val wear: Double?,
    /** The work that started the current countdown. */
    val lastDone: ServiceEntry?,
    /** All work, newest first, including repairs that didn't restart the countdown. */
    val history: List<ServiceEntry>,
    val dueDate: LocalDate?,
    val dueMiles: Int?,
    /** When [dueMiles] will probably be reached, from past driving. A guess, and always shown as one. */
    val estimatedDate: LocalDate?,
    /** The schedule counts miles, but a mileage it needs is missing. */
    val needsMileage: Boolean,
    val appointment: Appointment?,
    val remind: Boolean,
    /** Days of warning Daniel chose, or null for the standard. */
    val warnSetting: Int?,
    val milesReached: Boolean,
    val today: LocalDate,
    /** On a part this version of the thing may not have, with nothing logged or booked on any part of that kind. Not something left undone. */
    val optional: Boolean = false,
) {
    val key: String get() = "${thing.id}/${task.id}"
    val part: PartSpec? get() = template.part(task.part)

    /** The soonest date that matters, for sorting and for reminders. */
    val nextDate: LocalDate? get() = listOfNotNull(dueDate, estimatedDate).minOrNull()

    /** Position on the green (0) to red (1) scale, or null for gray. Agrees with [level] by construction. */
    val scale: Double? get() = when (level) {
        Level.NO_RECORD, Level.NO_SCHEDULE, Level.NEEDS_MILEAGE -> null
        Level.GOOD, Level.OK -> (wear ?: 0.0).coerceIn(0.0, 1.0) * 0.6
        Level.SOON -> 0.7 + 0.2 * (wear ?: 0.0).coerceIn(0.0, 1.0)
        Level.DUE -> 1.0
    }

    val word: String get() = when {
        optional -> "Optional"
        level != Level.DUE -> level.word
        dueDate != null && dueDate < today -> "Overdue"
        dueDate == today -> "Due today"
        else -> "Due now"
    }

    val appointmentPassed: Boolean get() = appointment != null && appointment.date < today
}

/** Status of a part or a whole thing: its worst known task, plus how many can't be judged. Unused optional parts don't count. */
data class Summary(val worst: TaskStatus?, val unknown: Int, val total: Int) {
    val level: Level get() = worst?.level ?: Level.NO_RECORD
    val scale: Double? get() = worst?.scale
    val word: String get() = worst?.word ?: if (total == 0) "Optional" else "No record"

    companion object {
        fun of(all: List<TaskStatus>): Summary {
            val statuses = all.filterNot { it.optional }
            val known = statuses.filter { it.level.known }
            val worst = known.maxByOrNull { it.scale ?: 0.0 } ?: statuses.maxByOrNull { it.level }
            return Summary(worst, statuses.size - known.size, statuses.size)
        }
    }
}

object StatusEngine {
    private const val OK_FROM = 0.5
    private const val MAX_WARN_DAYS = 30
    private const val MIN_DAYS_FOR_RATE = 14L
    private const val RATE_WINDOW_DAYS = 400L

    /** Every task on everything Daniel tracks. Safe to call from screens, reminders or a sync job. */
    fun evaluateAll(catalog: Catalog, records: Records, today: LocalDate): List<TaskStatus> {
        val live = records.live()
        val all = catalog.with(live)
        return live.things.flatMap { thing -> all[thing.templateId]?.let { evaluate(thing, it, live, today) }.orEmpty() }
    }

    fun evaluate(thing: Thing, template: Template, records: Records, today: LocalDate): List<TaskStatus> {
        val own = records.ofThing(thing.id).live()
        val odometer = Odometer.from(own)
        val entries = own.entries.groupBy { it.taskId }
        val settings = own.settings.associateBy { it.taskId }
        val booked = own.appointments.filter { it.status == AppointmentStatus.BOOKED }.groupBy { it.taskId }
        val all = template.tasks.map { task ->
            evaluate(thing, template, task, settings[task.id], entries[task.id].orEmpty(), booked[task.id].orEmpty(), odometer, today)
        }
        val used = all.filter { it.history.isNotEmpty() || it.appointment != null }.mapNotNull { it.part?.onlyIf }.toSet()
        // Logging one such part shows this thing is that version, so the others count from then on too.
        return all.map { if (it.part?.onlyIf != null && it.part?.onlyIf !in used) it.copy(optional = true) else it }
    }

    fun plan(task: TaskSpec, setting: TaskSetting?): Plan {
        val custom = setting?.custom == true
        val every = if (custom) setting.every else task.suggested?.every
        val miles = if (custom) setting.miles else task.suggested?.miles
        val warn = setting?.warnDays ?: task.warnDays ?: defaultWarnDays(every)
        return Plan(every, miles, if (custom) null else task.suggested?.source, warn, custom)
    }

    /** A fifth of the interval, so a weekly job warns a day ahead and a yearly one a month ahead. */
    fun defaultWarnDays(every: Interval?): Int {
        if (every == null) return MAX_WARN_DAYS
        val days = every.count * every.unit.chrono.duration.toDays()
        return (days / 5).coerceIn(1, MAX_WARN_DAYS.toLong()).toInt()
    }

    /** A repair is kept in the history, but only the scheduled work or a replacement makes the item new again. */
    fun restartsCountdown(task: TaskSpec, entry: ServiceEntry) =
        entry.action == task.action || entry.action == Action.REPLACE

    private fun evaluate(
        thing: Thing,
        template: Template,
        task: TaskSpec,
        setting: TaskSetting?,
        entries: List<ServiceEntry>,
        booked: List<Appointment>,
        odometer: Odometer?,
        today: LocalDate,
    ): TaskStatus {
        val plan = plan(task, setting)
        val history = entries.sortedWith(compareByDescending<ServiceEntry> { it.date }.thenByDescending { it.updatedAt })
        val last = history.firstOrNull { restartsCountdown(task, it) }
        // The next one coming up, or else the most recent one still waiting for an answer.
        val appointment = booked.filter { it.date >= today }.minByOrNull { it.date } ?: booked.maxByOrNull { it.date }

        var level = Level.NO_RECORD
        var wear: Double? = null
        var dueDate: LocalDate? = null
        var dueMiles: Int? = null
        var estimate: LocalDate? = null
        var needsMileage = false

        if (last != null && !plan.isSet) level = Level.NO_SCHEDULE
        if (last != null && plan.every != null) {
            val due = plan.every.after(last.date)
            val whole = ChronoUnit.DAYS.between(last.date, due).coerceAtLeast(1)
            dueDate = due
            wear = (ChronoUnit.DAYS.between(last.date, today).toDouble() / whole).coerceAtLeast(0.0)
        }
        if (last != null && plan.miles != null) {
            if (last.miles == null || odometer == null) {
                needsMileage = true
            } else {
                val due = last.miles + plan.miles
                dueMiles = due
                val used = (odometer.miles - last.miles).coerceAtLeast(0)
                wear = maxOf(wear ?: 0.0, used.toDouble() / plan.miles)
                estimate = odometer.dateAt(due)
            }
        }
        if (wear == null && needsMileage) level = Level.NEEDS_MILEAGE
        if (wear != null) {
            val reached = (dueDate != null && today >= dueDate) || (dueMiles != null && odometer!!.miles >= dueMiles)
            val warnFrom = today.plusDays(plan.warnDays.toLong())
            val close = (dueDate != null && dueDate <= warnFrom) ||
                (estimate != null && estimate <= warnFrom) ||
                // With no driving pattern to go on, warn for the last tenth of the miles.
                (dueMiles != null && estimate == null && dueMiles - odometer!!.miles <= plan.miles!! / 10)
            level = when {
                reached -> Level.DUE
                close -> Level.SOON
                wear >= OK_FROM -> Level.OK
                else -> Level.GOOD
            }
        }
        return TaskStatus(
            thing, template, task, plan, level, wear, last, history, dueDate, dueMiles, estimate,
            needsMileage, appointment, setting?.remind ?: true, setting?.warnDays,
            dueMiles != null && odometer!!.miles >= dueMiles, today,
        )
    }

    /** The latest known mileage, and the recent rate of driving if there is enough to tell. */
    class Odometer private constructor(val miles: Int, val asOf: LocalDate, private val perDay: Double?) {
        fun dateAt(target: Int): LocalDate? {
            if (perDay == null) return null
            val days = ceil((target - miles) / perDay).coerceIn(0.0, 36_500.0)
            return asOf.plusDays(days.toLong())
        }

        companion object {
            private data class Point(val date: LocalDate, val miles: Int, val updatedAt: Long)

            fun from(records: Records): Odometer? {
                val points = (
                    records.mileage.filterNot { it.deleted }.map { Point(it.date, it.miles, it.updatedAt) } +
                        records.entries.filter { !it.deleted && it.miles != null }.map { Point(it.date, it.miles!!, it.updatedAt) }
                    ).sortedWith(compareBy({ it.date }, { it.updatedAt }))
                val latest = points.lastOrNull() ?: return null
                val first = points.first { it.date >= latest.date.minusDays(RATE_WINDOW_DAYS) }
                val days = ChronoUnit.DAYS.between(first.date, latest.date)
                val driven = latest.miles - first.miles
                val rate = if (days >= MIN_DAYS_FOR_RATE && driven > 0) driven.toDouble() / days else null
                return Odometer(latest.miles, latest.date, rate)
            }
        }
    }
}

/** The green to red scale. Values are sRGB, 0xRRGGBB. */
object StatusColor {
    const val GRAY = 0x8A9099
    private val stops = listOf(0.0 to 0x1F9D4D, 0.30 to 0x86B817, 0.50 to 0xF2C40F, 0.75 to 0xF28A0F, 0.90 to 0xEA5A12, 1.0 to 0xD3201F)

    fun rgb(scale: Double?): Int {
        if (scale == null) return GRAY
        val s = scale.coerceIn(0.0, 1.0)
        val hi = stops.indexOfFirst { it.first >= s }.coerceAtLeast(1)
        val (a, from) = stops[hi - 1]
        val (b, to) = stops[hi]
        val t = (s - a) / (b - a)
        fun channel(shift: Int): Int {
            val x = from shr shift and 0xFF
            val y = to shr shift and 0xFF
            return (x + (y - x) * t).roundToInt() shl shift
        }
        return channel(16) or channel(8) or channel(0)
    }
}

fun Int.withCommas(): String = "%,d".format(java.util.Locale.US, this)
