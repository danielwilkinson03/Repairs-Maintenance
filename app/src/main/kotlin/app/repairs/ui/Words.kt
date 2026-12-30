package app.repairs.ui

import app.repairs.core.TaskStatus
import app.repairs.core.withCommas
import app.repairs.sync.SyncProblem
import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.util.Locale

private val DATE = DateTimeFormatter.ofPattern("MMM d, yyyy", Locale.US)
private val TIME = DateTimeFormatter.ofPattern("h:mm a", Locale.US)

fun LocalDate.words(): String = format(DATE)
fun LocalTime.words(): String = format(TIME)
fun Instant.words(): String = atZone(ZoneId.systemDefault()).let { "${it.toLocalDate().words()} at ${it.toLocalTime().words()}" }

fun SyncProblem.words() = when (this) {
    SyncProblem.OFFLINE -> "The online copy couldn't be reached. Check your internet."
    SyncProblem.SIGNED_OUT -> "Syncing stopped because the sign-in ran out. Nothing on this phone was lost."
    SyncProblem.TOO_BIG -> "There are now too many records to sync at once. Nothing on this phone was lost. The connector's limit needs raising."
    SyncProblem.TROUBLE -> "The last sync didn't work. Nothing on this phone was lost."
}

/** "in 3 days", "today", "5 months ago". Rounded down, so it never overstates. */
fun relative(date: LocalDate, today: LocalDate): String {
    val days = ChronoUnit.DAYS.between(today, date)
    if (days == 0L) return "today"
    if (days == 1L) return "tomorrow"
    if (days == -1L) return "yesterday"
    val (from, to) = if (days > 0) today to date else date to today
    val n = ChronoUnit.DAYS.between(from, to)
    val months = ChronoUnit.MONTHS.between(from, to)
    val text = when {
        n < 14 -> "$n days"
        n < 60 || months < 2 -> "${n / 7} weeks"
        months < 24 -> "$months months"
        else -> "${months / 12} years"
    }
    return if (days > 0) "in $text" else "$text ago"
}

/** One line on when a task is due, in the words that matter most first. */
fun dueText(s: TaskStatus): String {
    // Once one limit has passed, the other no longer matters.
    if (s.dueDate != null && s.dueDate!! < s.today) return "Was due ${s.dueDate!!.words()}"
    if (s.milesReached) return "Was due at ${s.dueMiles!!.withCommas()} miles"
    val date = s.dueDate?.let { "Due ${it.words()}" }
    val miles = s.dueMiles?.let { target ->
        val guess = s.estimatedDate?.takeIf { it > s.today }?.let { ", around ${it.words()}" }.orEmpty()
        "at ${target.withCommas()} miles$guess"
    }
    return when {
        date != null && miles != null -> "$date, or $miles"
        date != null -> date
        miles != null -> "Due $miles"
        s.needsMileage -> "Add a mileage to see when it's due"
        s.lastDone == null -> "Log the last time to start tracking"
        else -> "Set how often to see when it's due"
    }
}

fun plural(n: Int, one: String, many: String = one + "s") = if (n == 1) "1 $one" else "$n $many"
