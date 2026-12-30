package app.repairs

import android.app.Application
import android.content.Context
import android.content.res.AssetManager
import androidx.room.Room
import androidx.work.Configuration
import app.repairs.core.Catalog
import app.repairs.core.Category
import app.repairs.data.AppDatabase
import app.repairs.data.RecordsRepository
import app.repairs.remind.Reminders
import app.repairs.sync.OnlineCopy
import app.repairs.sync.SyncWork

class App : Application(), Configuration.Provider {
    override val workManagerConfiguration: Configuration = Configuration.Builder().build()

    val catalog: Catalog by lazy { loadCatalog(assets) }
    val repository: RecordsRepository by lazy {
        RecordsRepository(
            Room.databaseBuilder(this, AppDatabase::class.java, AppDatabase.FILE).build(),
            onChanged = { SyncWork.soon(this, SyncWork.AFTER_CHANGE_SECONDS) },
        )
    }

    val online: OnlineCopy by lazy { OnlineCopy(this, BuildConfig.SYNC_ADDRESS, { catalog }, { repository }, onNews = { Reminders.clear(this, it) }) }

    override fun onCreate() {
        super.onCreate()
        Reminders.start(this)
        if (online.state.value.on) SyncWork.hourly(this)
    }

    companion object {
        fun of(context: Context) = context.applicationContext as App

        fun loadCatalog(assets: AssetManager): Catalog {
            fun text(path: String) = assets.open(path).bufferedReader().use { it.readText() }
            val lines = text("content/index.txt").lines().filter { it.isNotBlank() }
            return Catalog(lines.map { line ->
                val folder = line.removePrefix("sample ")
                val category = Category.entries.first { it.folder == folder.substringBefore('/') }
                Catalog.parse(category, folder, text("content/$folder/model.json"), text("content/$folder/upkeep.json"))
                    .copy(sample = line != folder)
            })
        }
    }
}
