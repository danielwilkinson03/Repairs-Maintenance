package app.repairs.core

import java.time.LocalDate

/** What the phone last told Daniel about one task. Stays on the phone and is never synced. */
data class ReminderMark(
    val key: String,
    val stage: ReminderStage?,
    val sentOn: LocalDate?,
    /** The countdown it was about. New work or a new schedule starts another, which outdates the mark. */
    val cycle: String?,
    val snoozedUntil: LocalDate? = null,
)

enum class ReminderStage { SOON, DUE, CONFIRM }

data class Reminder(val status: TaskStatus, val stage: ReminderStage) {
    val title: String get() = when (stage) {
        ReminderStage.CONFIRM -> "Was this done? ${status.task.name}"
        else -> "${status.task.name}: ${status.word.lowercase()}"
    }
}

object ReminderPolicy {
    private const val REPEAT_DAYS = 7L

    /**
     * What to notify about today. Each task speaks up once when it becomes due soon, once when it is due,
     * and weekly after that. A booked visit keeps it quiet until the visit has passed.
     */
    fun due(statuses: List<TaskStatus>, marks: Map<String, ReminderMark>, today: LocalDate): List<Reminder> =
        statuses.mapNotNull { s ->
            val stage = stage(s) ?: return@mapNotNull null
            val mark = marks[s.key]?.takeIf { it.cycle == cycle(s) }
            val snoozed = mark?.snoozedUntil?.let { it > today } == true
            val fresh = mark?.sentOn == null || mark.stage != stage
            val repeat = stage != ReminderStage.SOON && mark?.sentOn != null && mark.sentOn <= today.minusDays(REPEAT_DAYS)
            val snoozeOver = mark?.snoozedUntil != null && mark.sentOn != null && mark.sentOn < mark.snoozedUntil
            if (!snoozed && (fresh || repeat || snoozeOver)) Reminder(s, stage) else null
        }.sortedWith(compareByDescending<Reminder> { it.stage }.thenByDescending { it.status.scale })

    fun sent(reminder: Reminder, today: LocalDate) =
        ReminderMark(reminder.status.key, reminder.stage, today, cycle(reminder.status))

    fun snoozed(status: TaskStatus, today: LocalDate, days: Long) =
        ReminderMark(status.key, stage(status), today, cycle(status), today.plusDays(days))

    /** Marks to wipe because their task went quiet, so it speaks up afresh when it next needs to. */
    fun outdated(statuses: List<TaskStatus>, marks: Map<String, ReminderMark>): List<ReminderMark> =
        statuses.filter { stage(it) == null }.mapNotNull { marks[it.key] }.filter { it.stage != null }
            .map { ReminderMark(it.key, null, null, null) }

    private fun stage(s: TaskStatus): ReminderStage? = when {
        !s.remind -> null
        s.appointmentPassed -> ReminderStage.CONFIRM
        s.appointment != null -> null
        s.level == Level.DUE -> ReminderStage.DUE
        s.level == Level.SOON -> ReminderStage.SOON
        else -> null
    }

    private fun cycle(s: TaskStatus): String =
        listOf(s.lastDone?.id, s.lastDone?.date, s.plan.every, s.plan.miles, s.plan.warnDays).joinToString("|")
}
