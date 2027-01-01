package app.repairs.data

import androidx.room.withTransaction
import app.repairs.core.Action
import app.repairs.core.Appointment
import app.repairs.core.AppointmentStatus
import app.repairs.core.Catalog
import app.repairs.core.Merge
import app.repairs.core.MileageReading
import app.repairs.core.OwnModel
import app.repairs.core.Records
import app.repairs.core.ReminderMark
import app.repairs.core.ReminderStage
import app.repairs.core.SavedRecord
import app.repairs.core.ServiceEntry
import app.repairs.core.TaskSetting
import app.repairs.core.Thing
import java.time.LocalDate
import java.time.LocalTime
import java.util.UUID
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.serialization.KSerializer
import kotlinx.serialization.json.Json

/** The only way records are read or changed: by the screens, the reminders, and syncing. */
class RecordsRepository(
    private val db: AppDatabase,
    /** Called after each change made on this phone, but not after [merge]. */
    private val onChanged: () -> Unit = {},
    private val now: () -> Long = System::currentTimeMillis,
) {
    private val dao = db.records()

    /** Everything not deleted, again after every change. */
    val live: Flow<Records> = dao.watch().map { decode(it).live() }

    /** Everything, including rows marked deleted. */
    suspend fun everything(): Records = decode(dao.all())

    suspend fun addThing(templateId: String, name: String): Thing =
        Thing(newId(), templateId, name.trim(), now()).also { save(it) }

    suspend fun renameThing(id: String, name: String) =
        change { r -> r.things.filter { it.id == id }.map { it.copy(name = name.trim(), updatedAt = after(it)) } }

    /**
     * Things added without a name took their model's. When a model is renamed, they follow, numbered if two would end up
     * the same. The row gets the smallest later time, so a name someone typed on another phone still wins.
     */
    suspend fun followModelNames(catalog: Catalog): Int = change { r ->
        val taken = r.things.filterNot { it.deleted }.map { it.name }.toMutableSet()
        r.things.sortedBy { it.updatedAt }.mapNotNull { thing ->
            val model = catalog[thing.templateId]?.model
            if (model == null || thing.deleted || thing.name !in model.formerNames) return@mapNotNull null
            val name = generateSequence(1) { it + 1 }.map { if (it == 1) model.name else "${model.name} $it" }.first(taken::add)
            thing.copy(name = name, updatedAt = thing.updatedAt + 1)
        }
    }

    suspend fun deleteThing(id: String) =
        change { r ->
            val gone = r.things.filter { it.id == id }
            val others = r.things.filter { it.id != id && !it.deleted }.map { it.templateId }
            gone.map { it.copy(deleted = true, updatedAt = after(it)) } +
                // A model Claude built for it goes too, and its text, which would otherwise be sent with every sync.
                r.models.filter { m -> gone.any { it.templateId == m.id } && m.id !in others && !m.deleted }
                    .map { it.copy(design = "", deleted = true, updatedAt = after(it)) }
        }

    /**
     * Records finished work on one or more tasks, and closes the visit it was booked as. Work is sometimes done a
     * little before its booked day, so a visit up to [EARLY_DAYS] later closes too, unless this was only a repair.
     */
    suspend fun log(thingId: String, taskIds: Collection<String>, action: Action, date: LocalDate, miles: Int?, note: String) =
        change { r ->
            taskIds.map { ServiceEntry(newId(), thingId, it, action, date, miles, note.trim(), now()) } +
                r.appointments.filter {
                    it.thingId == thingId && it.taskId in taskIds && !it.deleted &&
                        it.status == AppointmentStatus.BOOKED && it.date <= (if (action == Action.REPAIR) date else date.plusDays(EARLY_DAYS))
                }.map { it.copy(status = AppointmentStatus.DONE, updatedAt = after(it)) }
        }

    suspend fun updateEntry(entry: ServiceEntry) =
        change { r -> r.entries.filter { it.id == entry.id }.map { entry.copy(updatedAt = after(it)) } }

    suspend fun deleteEntry(id: String) =
        change { r -> r.entries.filter { it.id == id }.map { it.copy(deleted = true, updatedAt = after(it)) } }

    suspend fun saveSetting(setting: TaskSetting) = change { r ->
        val old = r.settings.firstOrNull { it.key == setting.key }
        listOf(setting.copy(updatedAt = old?.let(::after) ?: now(), deleted = false))
    }

    /** Books a visit, replacing one already booked for the same task. */
    suspend fun book(thingId: String, taskId: String, date: LocalDate, time: LocalTime?, outsideRef: String? = null) =
        change { r ->
            openVisits(r, thingId, taskId).map { it.copy(status = AppointmentStatus.CANCELLED, updatedAt = after(it)) } +
                Appointment(newId(), thingId, taskId, date, time, AppointmentStatus.BOOKED, outsideRef, now())
        }

    suspend fun cancelVisit(thingId: String, taskId: String) = change { r ->
        openVisits(r, thingId, taskId).map { it.copy(status = AppointmentStatus.CANCELLED, updatedAt = after(it)) }
    }

    suspend fun addMileage(thingId: String, date: LocalDate, miles: Int) =
        save(MileageReading(newId(), thingId, date, miles, now()))

    /** Takes in changes made elsewhere; the newest version of each row wins. Returns how many rows changed. */
    suspend fun merge(incoming: Records): Int = write { Merge.changes(it, incoming).all() }

    /** Brings back a backup. Nothing already on the phone is removed. Returns how many rows changed. */
    suspend fun restore(backup: Records): Int = change { mine ->
        val newest = mine.all().maxOfOrNull { it.updatedAt } ?: 0
        Merge.restore(mine, backup, maxOf(now(), newest + 1)).all()
    }

    suspend fun marks(): Map<String, ReminderMark> = dao.marks().associate { row ->
        row.key to ReminderMark(
            row.key, row.stage?.let(ReminderStage::valueOf), row.sentOn?.let(LocalDate::parse), row.cycle,
            row.snoozedUntil?.let(LocalDate::parse),
        )
    }

    suspend fun saveMarks(marks: List<ReminderMark>) = dao.saveMarks(
        marks.map { ReminderRow(it.key, it.stage?.name, it.sentOn?.toString(), it.cycle, it.snoozedUntil?.toString()) },
    )

    private fun openVisits(r: Records, thingId: String, taskId: String) = r.appointments.filter {
        it.thingId == thingId && it.taskId == taskId && !it.deleted && it.status == AppointmentStatus.BOOKED
    }

    private suspend fun save(vararg records: SavedRecord) { change { records.toList() } }

    private suspend fun change(edit: (Records) -> List<SavedRecord>): Int = write(edit).also { if (it > 0) onChanged() }

    private suspend fun write(edit: (Records) -> List<SavedRecord>): Int = db.withTransaction {
        val rows = edit(everything()).map(::encode)
        if (rows.isNotEmpty()) dao.save(rows)
        rows.size
    }

    /** Later than the row it replaces, even if the phone's clock was set back. */
    private fun after(old: SavedRecord) = maxOf(now(), old.updatedAt + 1)

    private companion object {
        val json = Json { ignoreUnknownKeys = true }
        const val EARLY_DAYS = 14L
        const val THING = "thing"
        const val ENTRY = "entry"
        const val SETTING = "setting"
        const val APPOINTMENT = "appointment"
        const val MILEAGE = "mileage"
        const val MODEL = "model"

        fun newId() = UUID.randomUUID().toString()

        fun encode(r: SavedRecord): RecordRow {
            val (kind, body) = when (r) {
                is Thing -> THING to json.encodeToString(Thing.serializer(), r)
                is ServiceEntry -> ENTRY to json.encodeToString(ServiceEntry.serializer(), r)
                is TaskSetting -> SETTING to json.encodeToString(TaskSetting.serializer(), r)
                is Appointment -> APPOINTMENT to json.encodeToString(Appointment.serializer(), r)
                is MileageReading -> MILEAGE to json.encodeToString(MileageReading.serializer(), r)
                is OwnModel -> MODEL to json.encodeToString(OwnModel.serializer(), r)
            }
            return RecordRow(kind, r.key, body, r.updatedAt, r.deleted)
        }

        fun decode(rows: List<RecordRow>): Records {
            val byKind = rows.groupBy { it.kind }
            fun <T> read(kind: String, s: KSerializer<T>) = byKind[kind].orEmpty().map { json.decodeFromString(s, it.body) }
            return Records(
                read(THING, Thing.serializer()),
                read(ENTRY, ServiceEntry.serializer()),
                read(SETTING, TaskSetting.serializer()),
                read(APPOINTMENT, Appointment.serializer()),
                read(MILEAGE, MileageReading.serializer()),
                read(MODEL, OwnModel.serializer()),
            )
        }
    }
}
