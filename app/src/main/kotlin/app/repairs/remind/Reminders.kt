package app.repairs.remind

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import app.repairs.App
import app.repairs.MainActivity
import app.repairs.R
import app.repairs.core.AppointmentStatus
import app.repairs.core.Records
import app.repairs.core.Reminder
import app.repairs.core.ReminderPolicy
import app.repairs.core.ReminderStage
import app.repairs.core.StatusEngine
import app.repairs.ui.dueText
import java.time.LocalDate
import java.time.LocalTime
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

object Reminders {
    private const val CHANNEL = "due"
    private const val GROUP = "due"
    private const val SUMMARY_ID = 0
    private const val SNOOZE_DAYS = 7L
    private val WAKING_HOURS = 8..20

    fun start(context: Context) {
        val channel = NotificationChannel(CHANNEL, "Things coming due", NotificationManager.IMPORTANCE_DEFAULT)
        channel.description = "Tells you when something is due soon, due, or overdue"
        context.getSystemService(NotificationManager::class.java).createNotificationChannel(channel)
        // Checks a few times a day and only speaks in waking hours. Survives restarts of the phone.
        WorkManager.getInstance(context).enqueueUniquePeriodicWork(
            "reminders", ExistingPeriodicWorkPolicy.KEEP,
            PeriodicWorkRequestBuilder<ReminderWorker>(4, TimeUnit.HOURS).build(),
        )
    }

    fun allowed(context: Context) =
        context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED &&
            context.getSystemService(NotificationManager::class.java).let { m ->
                m.areNotificationsEnabled() &&
                    m.getNotificationChannel(CHANNEL)?.importance != NotificationManager.IMPORTANCE_NONE
            }

    suspend fun check(context: Context, today: LocalDate, time: LocalTime) {
        if (time.hour !in WAKING_HOURS || !allowed(context)) return
        val app = App.of(context)
        val statuses = StatusEngine.evaluateAll(app.catalog, app.repository.everything(), today)
        val marks = app.repository.marks()
        app.repository.saveMarks(ReminderPolicy.outdated(statuses, marks))
        val due = ReminderPolicy.due(statuses, marks, today)
        if (due.isEmpty()) return
        val manager = context.getSystemService(NotificationManager::class.java)
        // Reversed so the most urgent one is posted last and sits on top.
        due.reversed().forEach { manager.notify(it.status.key, 1, build(context, it)) }
        if (due.size > 1) manager.notify(SUMMARY_ID, summary(context, due.size))
        app.repository.saveMarks(due.map { ReminderPolicy.sent(it, today) })
    }

    suspend fun snooze(context: Context, key: String, today: LocalDate) {
        val app = App.of(context)
        val status = StatusEngine.evaluateAll(app.catalog, app.repository.everything(), today).firstOrNull { it.key == key }
        if (status != null) app.repository.saveMarks(listOf(ReminderPolicy.snoozed(status, today, SNOOZE_DAYS)))
        cancel(context, setOf(key))
    }

    /** Clears notifications about a task once Daniel has dealt with it. */
    fun clear(context: Context, thingId: String, taskIds: Collection<String>) =
        cancel(context, taskIds.mapTo(HashSet()) { "$thingId/$it" })

    /** Clears notifications about work or visits that Claude just added. */
    fun clear(context: Context, news: Records) = cancel(
        context,
        (news.entries.filterNot { it.deleted }.map { "${it.thingId}/${it.taskId}" } +
            news.appointments.filter { !it.deleted && it.status == AppointmentStatus.BOOKED }.map { "${it.thingId}/${it.taskId}" }).toSet(),
    )

    private fun cancel(context: Context, keys: Set<String>) {
        val manager = context.getSystemService(NotificationManager::class.java)
        keys.forEach { manager.cancel(it, 1) }
        // The heading above a group goes with the last item in it.
        if (manager.activeNotifications.none { it.tag != null && it.tag !in keys }) manager.cancel(SUMMARY_ID)
    }

    private fun build(context: Context, r: Reminder): Notification {
        val s = r.status
        val open = PendingIntent.getActivity(
            context, 0, MainActivity.open(context, s.thing.id, s.task.part),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        val later = PendingIntent.getBroadcast(
            context, 0, Intent(context, SnoozeReceiver::class.java).setData(Uri.fromParts("task", s.key, null)),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        val text = if (r.stage == ReminderStage.CONFIRM) "${s.thing.name}. Tap to log it." else "${s.thing.name}. ${dueText(s)}"
        return base(context)
            .setContentTitle(r.title)
            .setContentText(text)
            .setStyle(Notification.BigTextStyle().bigText(text))
            .setContentIntent(open)
            .addAction(Notification.Action.Builder(null, "Remind me in a week", later).build())
            .setPublicVersion(base(context).setContentTitle("Something needs attention").build())
            .build()
    }

    private fun summary(context: Context, count: Int) = base(context)
        .setGroupSummary(true)
        .setContentTitle("$count things need attention")
        .setContentIntent(
            PendingIntent.getActivity(context, 0, Intent(context, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE),
        )
        .setPublicVersion(base(context).setContentTitle("Things need attention").build())
        .build()

    /** Details are hidden on a locked screen, because they can include health visits. */
    private fun base(context: Context) = Notification.Builder(context, CHANNEL)
        .setSmallIcon(R.drawable.ic_notification)
        .setColor(0xFF1F5A73.toInt())
        .setGroup(GROUP)
        .setAutoCancel(true)
        .setVisibility(Notification.VISIBILITY_PRIVATE)
}

class ReminderWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        Reminders.check(applicationContext, LocalDate.now(), LocalTime.now())
        return Result.success()
    }
}

class SnoozeReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val key = intent.data?.schemeSpecificPart ?: return
        val pending = goAsync()
        CoroutineScope(Dispatchers.IO).launch {
            try {
                Reminders.snooze(context, key, LocalDate.now())
            } finally {
                pending.finish()
            }
        }
    }
}
