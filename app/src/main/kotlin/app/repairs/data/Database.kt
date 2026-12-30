package app.repairs.data

import androidx.room.ColumnInfo
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.RoomDatabase
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

/**
 * One saved record. [body] is the record in the same JSON as the export file, so a new optional field
 * needs no database change. [kind] is one of the names in [RecordsRepository].
 */
@Entity(tableName = "records", primaryKeys = ["kind", "id"])
data class RecordRow(
    val kind: String,
    val id: String,
    val body: String,
    @ColumnInfo(name = "updated_at") val updatedAt: Long,
    val deleted: Boolean,
)

/** What this phone last notified about. Not part of the export, and never synced. */
@Entity(tableName = "reminder_marks")
data class ReminderRow(
    @PrimaryKey val key: String,
    val stage: String?,
    @ColumnInfo(name = "sent_on") val sentOn: String?,
    val cycle: String?,
    @ColumnInfo(name = "snoozed_until") val snoozedUntil: String?,
)

@Dao
interface RecordsDao {
    @Query("SELECT * FROM records")
    fun watch(): Flow<List<RecordRow>>

    @Query("SELECT * FROM records")
    suspend fun all(): List<RecordRow>

    @Upsert
    suspend fun save(rows: List<RecordRow>)

    @Query("SELECT * FROM reminder_marks")
    suspend fun marks(): List<ReminderRow>

    @Upsert
    suspend fun saveMarks(rows: List<ReminderRow>)
}

@Database(entities = [RecordRow::class, ReminderRow::class], version = 1)
abstract class AppDatabase : RoomDatabase() {
    abstract fun records(): RecordsDao

    companion object { const val FILE = "records.db" }
}
