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

class App : Application(), Configuration.Provider {
    override val workManagerConfiguration: Configuration = Configuration.Builder().build()

    val catalog: Catalog by lazy { loadCatalog(assets) }
    val repository: RecordsRepository by lazy {
        RecordsRepository(Room.databaseBuilder(this, AppDatabase::class.java, AppDatabase.FILE).build())
    }

    override fun onCreate() {
        super.onCreate()
        Reminders.start(this)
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
