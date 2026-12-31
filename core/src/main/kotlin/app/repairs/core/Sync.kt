package app.repairs.core

import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/** The address of someone's own connector, as they might type or paste it. */
object SyncAddress {
    private val host = Regex("([a-z0-9]([a-z0-9-]*[a-z0-9])?\\.)+[a-z][a-z0-9-]*[a-z0-9]")

    /** `https://` and the host, or null if this can't be one. Claude's version of it, ending in /mcp, works too. */
    fun parse(typed: String): String? {
        val text = typed.trim().lowercase().removePrefix("https://").removeSuffix("/").removeSuffix("/mcp")
        return if (host.matches(text)) "https://$text" else null
    }
}

/** What the phone sends to the online copy. The reply is in the [RecordsJson] format. Mirrored in connector/src/store.ts. */
object SyncUpload {
    @Serializable
    private data class Body(val format: String, val version: Int, val records: Records, val snapshot: Snapshot)

    /** What is due as this phone worked it out, so those rules live only here. */
    @Serializable
    private data class Snapshot(val asOf: Long, val zone: String, val items: List<Item>)

    @Serializable
    private data class Item(
        val thingId: String,
        val taskId: String,
        val part: String,
        val task: String,
        val action: Action,
        val schedule: String,
        val status: String,
        val dueDate: String?,
        val dueMiles: Int?,
        val estimatedDate: String?,
        val warnDays: Int,
    )

    private val json = Json { encodeDefaults = true }

    /** [records] includes rows marked deleted, so a deletion reaches the online copy too. */
    fun write(records: Records, statuses: List<TaskStatus>, asOf: Long, zone: String): String {
        val items = statuses.map {
            Item(
                it.thing.id, it.task.id, it.part?.name ?: it.task.name, it.task.name, it.task.action, it.plan.describe(),
                if (it.optional) "${it.word}: ${it.part?.onlyIf}" else it.word,
                it.dueDate?.toString(), it.dueMiles, it.estimatedDate?.toString(), it.plan.warnDays,
            )
        }
        return json.encodeToString(Body.serializer(), Body(RecordsJson.FORMAT, RecordsJson.VERSION, records, Snapshot(asOf, zone, items)))
    }
}
