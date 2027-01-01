package app.repairs.ui

import android.content.ActivityNotFoundException
import android.content.ContentResolver
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import app.repairs.App
import app.repairs.core.Action
import app.repairs.core.Catalog
import app.repairs.core.Records
import app.repairs.core.RecordsJson
import app.repairs.core.ServiceEntry
import app.repairs.core.StatusEngine
import app.repairs.core.TaskSetting
import app.repairs.core.TaskStatus
import app.repairs.data.RecordsRepository
import app.repairs.remind.Reminders
import app.repairs.sync.SyncProblem
import app.repairs.sync.SyncState
import app.repairs.sync.SyncWork
import java.io.IOException
import java.time.LocalDate
import java.time.LocalTime
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

/** Everything the screens show, worked out from the saved records. */
data class AppState(
    val catalog: Catalog,
    val records: Records,
    val statuses: List<TaskStatus>,
    val today: LocalDate,
    val remindersOn: Boolean,
    val lastBackup: LocalDate?,
    val sync: SyncState = SyncState(),
) {
    private val byThing = statuses.groupBy { it.thing.id }
    fun of(thingId: String): List<TaskStatus> = byThing[thingId].orEmpty()
    val attention: List<TaskStatus> get() =
        statuses.filter { it.level.needsAttention || it.appointmentPassed }
            .sortedWith(compareByDescending<TaskStatus> { it.level }.thenBy { it.nextDate ?: LocalDate.MAX })
    val next: TaskStatus? get() =
        statuses.filter { it.level.known && !it.level.needsAttention && it.nextDate != null }.minByOrNull { it.nextDate!! }
}

/** What the screens can do. */
interface Actions {
    fun addThing(templateId: String, name: String, onAdded: (String) -> Unit)
    fun renameThing(id: String, name: String)
    fun deleteThing(id: String)
    fun log(thingId: String, taskIds: Collection<String>, action: Action, date: LocalDate, miles: Int?, note: String)
    fun updateEntry(entry: ServiceEntry)
    fun deleteEntry(id: String)
    fun saveSetting(setting: TaskSetting)
    fun book(thingId: String, taskId: String, date: LocalDate, time: LocalTime?)
    fun cancelVisit(thingId: String, taskId: String)
    fun addMileage(thingId: String, date: LocalDate, miles: Int)
    fun export(to: Uri)
    fun restore(from: Uri)
    /** [address] as given by SyncAddress. */
    fun startSync(address: String, toErase: Boolean = false)
    fun syncNow()
    fun forgetOnlineCopy()
    fun stopSync()
    fun eraseOnline(anyway: Boolean = false)
}

class AppViewModel(private val app: App) : ViewModel(), Actions {
    private val repo: RecordsRepository get() = app.repository
    private val resolver: ContentResolver get() = app.contentResolver
    private val prefs = app.getSharedPreferences("app", Context.MODE_PRIVATE)

    private data class Phone(val today: LocalDate, val remindersOn: Boolean, val lastBackup: LocalDate?)

    private val phone = MutableStateFlow(readPhone())
    private val said = Channel<String>(Channel.BUFFERED)

    /** Short results to show at the bottom of the screen. */
    val messages = said.receiveAsFlow()

    val state: StateFlow<AppState?> = combine(repo.live, phone, app.online.state) { records, phone, sync ->
        val catalog = app.catalog.with(records)
        AppState(
            catalog, records, StatusEngine.evaluateAll(catalog, records, phone.today),
            phone.today, phone.remindersOn, phone.lastBackup, sync,
        )
    }.flowOn(Dispatchers.Default).stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), null)

    init {
        // After every change, because old names can also arrive by syncing or from a backup.
        viewModelScope.launch(Dispatchers.Default) { repo.live.collect { repo.followModelNames(app.catalog) } }
    }

    /** Picks up a new day, a changed notification setting or Claude's changes when the app comes back on screen. */
    fun refresh() {
        phone.value = readPhone()
        SyncWork.soon(app)
    }

    private fun readPhone() = Phone(
        LocalDate.now(), Reminders.allowed(app), prefs.getString(LAST_BACKUP, null)?.let(LocalDate::parse),
    )

    override fun addThing(templateId: String, name: String, onAdded: (String) -> Unit) {
        viewModelScope.launch {
            val id = repo.addThing(templateId, name).id
            // Its screen can only open once the new record has reached the screens.
            state.first { s -> s != null && s.records.things.any { it.id == id } }
            onAdded(id)
        }
    }

    override fun renameThing(id: String, name: String) = run { repo.renameThing(id, name) }

    override fun deleteThing(id: String) = run {
        Reminders.clear(app, id, state.value?.of(id).orEmpty().map { it.task.id })
        repo.deleteThing(id)
    }

    override fun log(thingId: String, taskIds: Collection<String>, action: Action, date: LocalDate, miles: Int?, note: String) = run {
        repo.log(thingId, taskIds, action, date, miles, note)
        Reminders.clear(app, thingId, taskIds)
        said.send(if (taskIds.size == 1) "Saved" else "Saved for ${taskIds.size} items")
    }

    override fun updateEntry(entry: ServiceEntry) = run { repo.updateEntry(entry) }
    override fun deleteEntry(id: String) = run { repo.deleteEntry(id) }
    override fun saveSetting(setting: TaskSetting) = run { repo.saveSetting(setting) }

    override fun book(thingId: String, taskId: String, date: LocalDate, time: LocalTime?) = run {
        repo.book(thingId, taskId, date, time)
        Reminders.clear(app, thingId, listOf(taskId))
    }

    override fun cancelVisit(thingId: String, taskId: String) = run { repo.cancelVisit(thingId, taskId) }
    override fun addMileage(thingId: String, date: LocalDate, miles: Int) = run { repo.addMileage(thingId, date, miles) }

    override fun export(to: Uri) = run {
        try {
            val today = LocalDate.now()
            val text = RecordsJson.write(repo.everything(), today.toString())
            withContext(Dispatchers.IO) {
                val out = resolver.openOutputStream(to, "wt") ?: throw IOException("No file")
                out.use { it.write(text.toByteArray()) }
            }
            prefs.edit().putString(LAST_BACKUP, today.toString()).apply()
            refresh()
            said.send("Backup saved")
        } catch (e: IOException) {
            said.send("The backup couldn't be saved. Try another place.")
        } catch (e: SecurityException) {
            said.send("The backup couldn't be saved. Try another place.")
        }
    }

    override fun restore(from: Uri) = run {
        try {
            val text = withContext(Dispatchers.IO) {
                val file = resolver.openInputStream(from) ?: throw IOException("No file")
                file.use { String(it.readNBytes(MAX_BACKUP_BYTES)) }
            }
            val changed = repo.restore(withContext(Dispatchers.Default) { RecordsJson.read(text) })
            said.send(if (changed == 0) "Everything in that backup is already here" else "Restored ${plural(changed, "record")}")
        } catch (e: RecordsJson.UnreadableBackup) {
            said.send(e.message!!)
        } catch (e: IOException) {
            said.send("That file couldn't be opened.")
        } catch (e: SecurityException) {
            said.send("That file couldn't be opened.")
        }
    }

    override fun startSync(address: String, toErase: Boolean) = run {
        val problem = app.online.beginSignIn(address, toErase) { page ->
            try {
                app.startActivity(Intent(Intent.ACTION_VIEW, page).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            } catch (e: ActivityNotFoundException) {
                said.trySend("No web browser was found to sign in with.")
            }
        }
        when (problem) {
            null -> Unit
            SyncProblem.OFFLINE -> said.send("That address couldn't be reached. Check it, and your internet.")
            else -> said.send("No connector answered at that address. Check it and try again.")
        }
    }

    fun returnFromSignIn(uri: Uri) {
        if (!app.online.isReturn(uri)) return
        run {
            when (app.online.finishSignIn(uri)) {
                true -> {
                    val erasing = app.online.state.value.erasing
                    SyncWork.hourly(app)
                    report(app.online.sync(), if (erasing) ERASED else "Syncing is on")
                }
                false -> said.send("Sign-in didn't finish. Try again.")
                null -> Unit // An old link, already used.
            }
        }
    }

    override fun forgetOnlineCopy() = run { app.online.forgetCopy() }
    override fun syncNow() = run { report(app.online.sync(), "Synced") }

    override fun stopSync() = run {
        SyncWork.stop(app)
        app.online.turnOff()
        said.send("Syncing is off")
    }

    override fun eraseOnline(anyway: Boolean) = run {
        val problem = app.online.erase(anyway)
        if (problem == null) SyncWork.stop(app)
        if (app.online.state.value.eraseHeld) said.send("Not erased yet, because Claude's latest changes couldn't be fetched first.")
        else report(problem, ERASED)
    }

    private suspend fun report(problem: SyncProblem?, done: String) = said.send(problem?.words() ?: done)

    private fun run(work: suspend () -> Unit) { viewModelScope.launch { work() } }

    private companion object {
        const val ERASED = "The online copy is erased and syncing is off"
        const val LAST_BACKUP = "last_backup"
        const val MAX_BACKUP_BYTES = 50 * 1024 * 1024
    }
}
