package app.repairs.ui

import android.content.ContentResolver
import android.content.Context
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

    val state: StateFlow<AppState?> = combine(repo.live, phone) { records, phone ->
        val catalog = app.catalog
        AppState(
            catalog, records, StatusEngine.evaluateAll(catalog, records, phone.today),
            phone.today, phone.remindersOn, phone.lastBackup,
        )
    }.flowOn(Dispatchers.Default).stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), null)

    /** Picks up a new day or a changed notification setting when the app comes back on screen. */
    fun refresh() { phone.value = readPhone() }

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

    private fun run(work: suspend () -> Unit) { viewModelScope.launch { work() } }

    private companion object {
        const val LAST_BACKUP = "last_backup"
        const val MAX_BACKUP_BYTES = 50 * 1024 * 1024
    }
}
