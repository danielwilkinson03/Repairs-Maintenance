package app.repairs.sync

import android.content.Context
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import app.repairs.App
import java.util.concurrent.TimeUnit

/** Decides when to sync: soon after a change, when the app is opened, and every hour for what Claude adds. */
object SyncWork {
    private const val SOON = "sync-soon"
    private const val HOURLY = "sync-hourly"
    /** Gathers changes made close together into one upload. */
    const val AFTER_CHANGE_SECONDS = 5L
    private val online = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()

    fun hourly(context: Context) {
        WorkManager.getInstance(context).enqueueUniquePeriodicWork(
            HOURLY, ExistingPeriodicWorkPolicy.KEEP,
            PeriodicWorkRequestBuilder<SyncWorker>(1, TimeUnit.HOURS).setConstraints(online).build(),
        )
    }

    fun soon(context: Context, delaySeconds: Long = 0) {
        if (!App.of(context).online.state.value.on) return
        WorkManager.getInstance(context).enqueueUniqueWork(
            SOON, ExistingWorkPolicy.REPLACE,
            OneTimeWorkRequestBuilder<SyncWorker>().setConstraints(online).setInitialDelay(delaySeconds, TimeUnit.SECONDS)
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 1, TimeUnit.MINUTES).build(),
        )
    }

    fun stop(context: Context) {
        WorkManager.getInstance(context).cancelUniqueWork(SOON)
        WorkManager.getInstance(context).cancelUniqueWork(HOURLY)
    }
}

class SyncWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        val online = App.of(applicationContext).online
        val problem = online.sync()
        if (!online.state.value.on) SyncWork.stop(applicationContext)
        val worthRetrying = problem == SyncProblem.OFFLINE || problem == SyncProblem.TROUBLE
        return if (worthRetrying && runAttemptCount < MAX_RETRIES) Result.retry() else Result.success()
    }

    private companion object { const val MAX_RETRIES = 3 }
}
