package app.repairs.core

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

object Merge {
    /**
     * The rows of [incoming] that should replace or join [mine]: those not seen before, and those changed
     * more recently. On an exact tie the two sides must agree without talking, so a deletion wins, then
     * the larger text.
     */
    fun changes(mine: Records, incoming: Records) = Records(
        pick(mine.things, incoming.things),
        pick(mine.entries, incoming.entries),
        pick(mine.settings, incoming.settings),
        pick(mine.appointments, incoming.appointments),
        pick(mine.mileage, incoming.mileage),
        pick(mine.models, incoming.models),
    )

    /**
     * Like [changes], for a backup Daniel chose to restore. It also brings back rows deleted since,
     * stamped [now] so the return outlasts the deletion everywhere. Nothing on the phone is removed.
     */
    fun restore(mine: Records, backup: Records, now: Long): Records {
        val old = backup.live()
        return Records(
            revive(mine.things, old.things) { it.copy(updatedAt = now) },
            revive(mine.entries, old.entries) { it.copy(updatedAt = now) },
            revive(mine.settings, old.settings) { it.copy(updatedAt = now) },
            revive(mine.appointments, old.appointments) { it.copy(updatedAt = now) },
            revive(mine.mileage, old.mileage) { it.copy(updatedAt = now) },
            revive(mine.models, old.models) { it.copy(updatedAt = now) },
        )
    }

    private val order = compareBy<SavedRecord>({ it.updatedAt }, { it.deleted }, { it.toString() })

    private fun <T : SavedRecord> pick(mine: List<T>, incoming: List<T>): List<T> {
        val have = mine.associateBy { it.key }
        return incoming.groupBy { it.key }.values.map { it.maxWith(order) }
            .filter { new -> have[new.key]?.let { order.compare(new, it) > 0 } ?: true }
    }

    private fun <T : SavedRecord> revive(mine: List<T>, backup: List<T>, stamp: (T) -> T): List<T> {
        val deleted = mine.filter { it.deleted }.mapTo(HashSet()) { it.key }
        val (gone, kept) = backup.partition { it.key in deleted }
        return pick(mine, kept) + gone.map(stamp)
    }
}

/** The one text format for saved records: the export file, and any later sync. */
object RecordsJson {
    const val FORMAT = "repairs-maintenance"
    const val VERSION = 1

    @Serializable
    private data class File(
        val format: String,
        val version: Int,
        @SerialName("exportedAt") val exportedAt: String,
        val records: Records,
    )

    private val json = Json { prettyPrint = true; ignoreUnknownKeys = true; encodeDefaults = true }

    class UnreadableBackup(message: String, cause: Throwable? = null) : Exception(message, cause)

    fun write(records: Records, exportedAt: String): String =
        json.encodeToString(File.serializer(), File(FORMAT, VERSION, exportedAt, records))

    /** Reads a whole file or throws [UnreadableBackup] with words that can be shown on screen. */
    fun read(text: String): Records {
        val notOurs = "This isn't a Repairs & Maintenance backup file."
        try {
            val top = json.parseToJsonElement(text).jsonObject
            if (top["format"]?.jsonPrimitive?.content != FORMAT) throw UnreadableBackup(notOurs)
            val version = top["version"]?.jsonPrimitive?.intOrNull ?: throw UnreadableBackup(notOurs)
            if (version > VERSION) {
                throw UnreadableBackup("This backup came from a newer version of the app. Update the app, then try again.")
            }
            return json.decodeFromJsonElement(File.serializer(), top).records
        } catch (e: SerializationException) {
            throw UnreadableBackup("This backup file is damaged and can't be read.", e)
        } catch (e: IllegalArgumentException) {
            throw UnreadableBackup(notOurs, e)
        } catch (e: java.time.DateTimeException) {
            throw UnreadableBackup("This backup file is damaged and can't be read.", e)
        }
    }
}
