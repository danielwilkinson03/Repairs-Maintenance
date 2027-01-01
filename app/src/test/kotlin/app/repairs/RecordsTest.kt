package app.repairs

import android.app.NotificationManager
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import app.repairs.core.Action
import app.repairs.core.Appointment
import app.repairs.core.AppointmentStatus
import app.repairs.core.Interval
import app.repairs.core.IntervalUnit
import app.repairs.core.OwnModel
import app.repairs.core.Records
import app.repairs.core.RecordsJson
import app.repairs.core.ServiceEntry
import app.repairs.core.TaskSetting
import app.repairs.core.Thing
import app.repairs.data.AppDatabase
import app.repairs.data.RecordsRepository
import app.repairs.remind.Reminders
import java.time.LocalDate
import java.time.LocalTime
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(application = android.app.Application::class)
class RecordsTest {
    private val context: Context = ApplicationProvider.getApplicationContext()
    private var now = 1000L
    private lateinit var db: AppDatabase
    private lateinit var repo: RecordsRepository
    private var changes = 0
    private val day = LocalDate.parse("2026-06-15")

    @Before fun open() {
        db = Room.databaseBuilder(context, AppDatabase::class.java, "test.db").allowMainThreadQueries().build()
        repo = RecordsRepository(db, onChanged = { changes++ }) { now }
    }
    @After fun close() = db.close()

    @Test fun `records survive closing the app`() = runBlocking {
        val bike = repo.addThing("sample_bicycle", "  Bike  ")
        repo.log(bike.id, listOf("a", "b"), Action.REPLACE, day, 500, "note")
        repo.saveSetting(TaskSetting(bike.id, "a", true, Interval(2, IntervalUnit.YEARS), updatedAt = 0))
        repo.addMileage(bike.id, day, 501)
        repo.book(bike.id, "a", day.plusDays(1), LocalTime.of(9, 0))
        val before = repo.everything()
        db.close(); open()
        assertEquals(before, repo.everything())
        assertEquals("Bike", before.things.single().name)
        assertEquals(2, before.entries.size)
    }

    @Test fun `a model Claude built goes when its thing does, and comes back with it`() = runBlocking {
        val model = OwnModel("own_1", "{}", 1)
        repo.merge(Records(things = listOf(Thing("t", "own_1", "Sample", 1)), models = listOf(model)))
        assertEquals(listOf(model), repo.live.first().models)
        val backup = repo.everything()
        repo.deleteThing("t")
        assertEquals(Records(), repo.live.first())
        assertTrue(repo.everything().models.single().deleted)
        repo.restore(backup)
        assertEquals(listOf("t", "own_1"), repo.live.first().all().map { it.key })
    }

    @Test fun `a changed row always gets a later time, even if the clock went back`() = runBlocking {
        val bike = repo.addThing("sample_bicycle", "A")
        now = 5
        repo.renameThing(bike.id, "B")
        assertEquals(1001L, repo.everything().things.single().updatedAt)
    }

    @Test fun `people added without a name follow the model's new name, and keep their dates`() = runBlocking {
        val catalog = App.loadCatalog(context.assets)
        val old = repo.addThing("adult_woman_2", "Woman, brown bob")
        val named = repo.addThing("adult_woman_2", "Sam")
        now++
        val second = repo.addThing("adult_woman_1", "Woman, dark hair in a bun")
        repo.log(old.id, listOf("haircut"), Action.VISIT, day, null, "")
        assertEquals(2, repo.followModelNames(catalog))
        assertEquals(0, repo.followModelNames(catalog))
        val after = repo.everything()
        assertEquals(
            mapOf(old.id to "Mannequin, woman's shape", named.id to "Sam", second.id to "Mannequin, woman's shape 2"), after.things.associate { it.id to it.name },
        )
        assertEquals("adult_woman_2", after.things.single { it.id == old.id }.templateId)
        assertEquals(old.id, after.entries.single().thingId)
        // A name typed on another phone, before this one was updated, still wins.
        assertEquals(1, repo.merge(Records(listOf(old.copy(name = "Alex", updatedAt = old.updatedAt + 50)))))
    }

    @Test fun `logging closes the visit, booking replaces the old one`() = runBlocking {
        val bike = repo.addThing("sample_bicycle", "A")
        repo.book(bike.id, "a", day, null)
        repo.book(bike.id, "a", day.plusDays(1), null)
        assertEquals(1, repo.everything().appointments.count { it.status == AppointmentStatus.BOOKED })
        repo.log(bike.id, listOf("a"), Action.SERVICE, day.plusDays(1), null, "")
        assertEquals(1, repo.everything().appointments.count { it.status == AppointmentStatus.DONE })
        assertEquals(0, repo.everything().appointments.count { it.status == AppointmentStatus.BOOKED })
    }

    @Test fun `work done a day early closes the visit, but old history and repairs leave it`() = runBlocking {
        val bike = repo.addThing("sample_bicycle", "A")
        suspend fun open() = repo.everything().appointments.count { it.status == AppointmentStatus.BOOKED }
        repo.book(bike.id, "a", day, null)
        repo.log(bike.id, listOf("a"), Action.SERVICE, day.minusDays(200), null, "")
        repo.log(bike.id, listOf("a"), Action.REPAIR, day.minusDays(3), null, "")
        assertEquals(1, open())
        repo.log(bike.id, listOf("a"), Action.SERVICE, day.minusDays(1), null, "")
        assertEquals(0, open())
    }

    @Test fun `a new phone gets everything back from a backup`() = runBlocking {
        val bike = repo.addThing("sample_bicycle", "A")
        repo.log(bike.id, listOf("a"), Action.REPLACE, day, 1, "x")
        val file = RecordsJson.write(repo.everything(), "x")
        db.clearAllTables()
        assertEquals(Records(), repo.everything())
        assertEquals(2, repo.restore(RecordsJson.read(file)))
        assertEquals(RecordsJson.read(file), repo.everything())
        assertEquals("a second restore changes nothing", 0, repo.restore(RecordsJson.read(file)))
        repo.deleteThing(bike.id)
        assertTrue(repo.live.first().entries.isEmpty())
        repo.restore(RecordsJson.read(file))
        assertEquals("A", repo.live.first().things.single().name)
        assertEquals(1, repo.live.first().entries.size)
    }

    @Test fun `changes from another device merge in`() = runBlocking {
        val bike = repo.addThing("sample_bicycle", "A")
        val changed = repo.merge(Records(listOf(bike.copy(name = "Renamed", updatedAt = 2000), Thing("other", "x", "New", 1))))
        assertEquals(2, changed)
        assertEquals(setOf("Renamed", "New"), repo.everything().things.map { it.name }.toSet())
        assertEquals(0, repo.merge(Records(listOf(bike))))
        assertEquals("only the change made here asks for a sync", 1, changes)
    }
}

/** With the whole app running, as on the phone. */
@RunWith(RobolectricTestRunner::class)
class RemindersTest {
    private val app: App = ApplicationProvider.getApplicationContext()
    private val manager = app.getSystemService(NotificationManager::class.java)
    private val today = LocalDate.parse("2026-06-15")
    private val noon = LocalTime.NOON

    private fun prepare(): String = runBlocking {
        shadowOf(app).grantPermissions(android.Manifest.permission.POST_NOTIFICATIONS)
        val bike = app.repository.addThing("sample_bicycle", "Bike")
        app.repository.log(bike.id, listOf("replace_grips"), Action.REPLACE, today.minusDays(400), null, "")
        app.repository.saveSetting(TaskSetting(bike.id, "replace_grips", true, Interval(1, IntervalUnit.YEARS), updatedAt = 0))
        "${bike.id}/replace_grips"
    }
    private fun titles() = manager.activeNotifications.map { it.notification.extras.getString("android.title") }

    @Test fun `an overdue item notifies once, in the day, without details on a locked screen`() = runBlocking {
        prepare()
        Reminders.check(app, today, LocalTime.of(3, 0))
        assertTrue(titles().isEmpty())
        Reminders.check(app, today, noon)
        assertEquals(listOf("Replace grips: overdue"), titles())
        val n = manager.activeNotifications.single().notification
        assertEquals("Something needs attention", n.publicVersion.extras.getString("android.title"))
        manager.cancelAll()
        Reminders.check(app, today, noon)
        assertTrue(titles().isEmpty())
        Reminders.check(app, today.plusDays(7), noon)
        assertEquals(1, titles().size)
    }

    @Test fun `snooze and logging both clear it`() = runBlocking {
        val key = prepare()
        Reminders.check(app, today, noon)
        Reminders.snooze(app, key, today)
        assertTrue(titles().isEmpty())
        Reminders.check(app, today.plusDays(3), noon)
        assertTrue(titles().isEmpty())
        Reminders.check(app, today.plusDays(7), noon)
        assertEquals(1, titles().size)
        app.repository.log(key.substringBefore('/'), listOf("replace_chain"), Action.REPLACE, today.minusDays(900), null, "")
        app.repository.saveSetting(TaskSetting(key.substringBefore('/'), "replace_chain", true, Interval(1, IntervalUnit.YEARS), updatedAt = 0))
        Reminders.check(app, today.plusDays(14), noon)
        assertEquals("two items and their summary", 3, titles().size)
        Reminders.clear(app, key.substringBefore('/'), listOf("replace_chain"))
        Reminders.clear(app, key.substringBefore('/'), listOf("replace_grips"))
        assertTrue(titles().isEmpty())
    }

    @Test fun `work logged or booked through Claude clears its notification`() = runBlocking {
        val key = prepare()
        val (thing, task) = key.split('/')
        for (news in listOf(
            Records(entries = listOf(ServiceEntry("e", thing, task, Action.REPLACE, today, updatedAt = 1))),
            Records(appointments = listOf(Appointment("v", thing, task, today.plusDays(2), updatedAt = 1))),
        )) {
            Reminders.check(app, today, noon)
            assertEquals(1, titles().size)
            Reminders.clear(app, news)
            assertTrue(titles().isEmpty())
            app.repository.saveMarks(app.repository.marks().values.map { it.copy(sentOn = null, stage = null) })
        }
    }

    @Test fun `no permission means no crash and nothing marked as sent`() = runBlocking {
        prepare()
        shadowOf(app).denyPermissions(android.Manifest.permission.POST_NOTIFICATIONS)
        Reminders.check(app, today, noon)
        assertTrue(app.repository.marks().isEmpty())
    }
}
