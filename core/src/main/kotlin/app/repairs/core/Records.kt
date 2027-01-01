package app.repairs.core

import java.time.LocalDate
import java.time.LocalTime
import java.time.temporal.ChronoUnit
import kotlinx.serialization.KSerializer
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.descriptors.PrimitiveKind
import kotlinx.serialization.descriptors.PrimitiveSerialDescriptor
import kotlinx.serialization.encoding.Decoder
import kotlinx.serialization.encoding.Encoder

@Serializable
enum class IntervalUnit(val chrono: ChronoUnit, val word: String) {
    @SerialName("days") DAYS(ChronoUnit.DAYS, "day"),
    @SerialName("weeks") WEEKS(ChronoUnit.WEEKS, "week"),
    @SerialName("months") MONTHS(ChronoUnit.MONTHS, "month"),
    @SerialName("years") YEARS(ChronoUnit.YEARS, "year"),
}

@Serializable
data class Interval(val count: Int, val unit: IntervalUnit) {
    init { require(count in 1..MAX) { "An interval must be between 1 and $MAX, was $count" } }

    fun after(date: LocalDate): LocalDate = date.plus(count.toLong(), unit.chrono)
    /** For after the word "every". */
    fun each() = if (count == 1) unit.word else toString()
    override fun toString() = if (count == 1) "1 ${unit.word}" else "$count ${unit.word}s"

    companion object { const val MAX = 999 }
}

object LocalDateSerializer : KSerializer<LocalDate> {
    override val descriptor = PrimitiveSerialDescriptor("LocalDate", PrimitiveKind.STRING)
    override fun serialize(encoder: Encoder, value: LocalDate) = encoder.encodeString(value.toString())
    override fun deserialize(decoder: Decoder): LocalDate = LocalDate.parse(decoder.decodeString())
}

object LocalTimeSerializer : KSerializer<LocalTime> {
    override val descriptor = PrimitiveSerialDescriptor("LocalTime", PrimitiveKind.STRING)
    override fun serialize(encoder: Encoder, value: LocalTime) = encoder.encodeString(value.toString())
    override fun deserialize(decoder: Decoder): LocalTime = LocalTime.parse(decoder.decodeString())
}

/**
 * One saved row. Rows can be changed on more than one device, so each has an id that never changes,
 * the time it last changed, and a deleted mark in place of removal.
 */
sealed interface SavedRecord {
    val key: String
    val updatedAt: Long
    val deleted: Boolean
}

/** Something Daniel tracks: one car, one house, one person. */
@Serializable
data class Thing(
    val id: String,
    val templateId: String,
    val name: String,
    override val updatedAt: Long,
    override val deleted: Boolean = false,
) : SavedRecord {
    override val key get() = id
}

/** Work that was actually done. */
@Serializable
data class ServiceEntry(
    val id: String,
    val thingId: String,
    val taskId: String,
    val action: Action,
    @Serializable(LocalDateSerializer::class) val date: LocalDate,
    val miles: Int? = null,
    val note: String = "",
    override val updatedAt: Long,
    override val deleted: Boolean = false,
) : SavedRecord {
    override val key get() = id
}

/** Daniel's own choices for one task on one thing. When [custom] is false the suggested interval applies. */
@Serializable
data class TaskSetting(
    val thingId: String,
    val taskId: String,
    val custom: Boolean = false,
    val every: Interval? = null,
    val miles: Int? = null,
    val warnDays: Int? = null,
    val remind: Boolean = true,
    override val updatedAt: Long,
    override val deleted: Boolean = false,
) : SavedRecord {
    override val key get() = "$thingId/$taskId"
}

@Serializable
enum class AppointmentStatus {
    @SerialName("booked") BOOKED,
    @SerialName("done") DONE,
    @SerialName("cancelled") CANCELLED,
}

/** A planned visit. It never changes the last-done date or the color; only a [ServiceEntry] does. */
@Serializable
data class Appointment(
    val id: String,
    val thingId: String,
    val taskId: String,
    @Serializable(LocalDateSerializer::class) val date: LocalDate,
    @Serializable(LocalTimeSerializer::class) val time: LocalTime? = null,
    val status: AppointmentStatus = AppointmentStatus.BOOKED,
    val outsideRef: String? = null,
    override val updatedAt: Long,
    override val deleted: Boolean = false,
) : SavedRecord {
    override val key get() = id
}

@Serializable
data class MileageReading(
    val id: String,
    val thingId: String,
    @Serializable(LocalDateSerializer::class) val date: LocalDate,
    val miles: Int,
    override val updatedAt: Long,
    override val deleted: Boolean = false,
) : SavedRecord {
    override val key get() = id
}

/**
 * A model Claude built, for one [Thing] whose templateId is this [id]. [design] is a [Design] kept as the text it
 * arrived as, so a phone with an older app version passes on fields it doesn't know.
 */
@Serializable
data class OwnModel(
    val id: String,
    val design: String,
    override val updatedAt: Long,
    override val deleted: Boolean = false,
) : SavedRecord {
    override val key get() = id
}

/** Everything saved. Lists may include rows marked deleted; [live] drops them. */
@Serializable
data class Records(
    val things: List<Thing> = emptyList(),
    val entries: List<ServiceEntry> = emptyList(),
    val settings: List<TaskSetting> = emptyList(),
    val appointments: List<Appointment> = emptyList(),
    val mileage: List<MileageReading> = emptyList(),
    val models: List<OwnModel> = emptyList(),
) {
    fun all(): List<SavedRecord> = things + entries + settings + appointments + mileage + models

    /** Without deleted rows, and without anything that belongs to a deleted thing. */
    fun live(): Records {
        val things = things.filterNot { it.deleted }
        val ids = things.mapTo(HashSet()) { it.id }
        return Records(
            things,
            entries.filter { !it.deleted && it.thingId in ids },
            settings.filter { !it.deleted && it.thingId in ids },
            appointments.filter { !it.deleted && it.thingId in ids },
            mileage.filter { !it.deleted && it.thingId in ids },
            models.filter { m -> !m.deleted && things.any { it.templateId == m.id } },
        )
    }

    fun ofThing(thingId: String) = Records(
        things.filter { it.id == thingId },
        entries.filter { it.thingId == thingId },
        settings.filter { it.thingId == thingId },
        appointments.filter { it.thingId == thingId },
        mileage.filter { it.thingId == thingId },
    )
}
