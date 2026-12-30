package app.repairs

import android.content.Context
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.test.core.app.ApplicationProvider
import app.repairs.core.Action
import app.repairs.core.Category
import app.repairs.core.Records
import app.repairs.core.ServiceEntry
import app.repairs.core.StatusEngine
import app.repairs.core.Thing
import app.repairs.ui.Actions
import app.repairs.ui.AppRoot
import app.repairs.ui.AppState
import app.repairs.ui.Place
import app.repairs.ui.RepairsTheme
import app.repairs.viewer.modelSurface
import com.github.takahirom.roborazzi.ExperimentalRoborazziApi
import com.github.takahirom.roborazzi.captureScreenRoboImage
import java.lang.reflect.Proxy
import kotlinx.coroutines.flow.emptyFlow
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** Draws the People screens to app/build/screenshots/people-*.png, with made-up records. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(application = android.app.Application::class)
class PeopleScreenshotTest {
    @get:Rule val compose = createComposeRule()
    private val surface = PreviewSurface()
    private val nothing = Proxy.newProxyInstance(javaClass.classLoader, arrayOf(Actions::class.java)) { me, method, args ->
        when (method.name) { "equals" -> me === args[0]; "hashCode" -> 0; "toString" -> "nothing"; else -> null }
    } as Actions
    private val today = Sample.today
    private val catalog = App.loadCatalog(ApplicationProvider.getApplicationContext<Context>().assets)
    private val people = listOf("adult_woman_1", "adult_woman_2", "adult_man_1", "adult_man_2")

    @Before fun setUp() { modelSurface = surface }

    private fun visit(thing: String, task: String, daysAgo: Long) =
        ServiceEntry("$thing-$task", thing, task, Action.VISIT, today.minusDays(daysAgo), null, "", 1)

    /** Cleaning just done, eye exam overdue, nothing logged for the rest. */
    private val records = Records(
        things = people.map { Thing(it, it, "Sample person", 1) },
        entries = people.flatMap { listOf(visit(it, "teeth_cleaning", 10), visit(it, "dental_checkup", 170), visit(it, "eye_exam", 800)) },
    )

    @OptIn(ExperimentalRoborazziApi::class)
    private fun shoot(name: String, person: String, part: String? = null) {
        val state = AppState(catalog, records, StatusEngine.evaluateAll(catalog, records, today), today, true, null)
        compose.setContent { RepairsTheme { AppRoot(state, nothing, emptyFlow(), Place.OneThing(person, part), {}, {}) } }
        compose.waitForIdle()
        surface.refresh()
        compose.waitForIdle()
        captureScreenRoboImage("build/screenshots/people-$name.png")
    }

    @Test fun `every person is in the app with the same upkeep`() {
        val found = catalog.templates.filter { it.category == Category.PEOPLE && !it.sample }
        assertEquals(people.toSet(), found.map { it.id }.toSet())
        for (t in found) {
            assertEquals(setOf("doctor_checkup", "dental_checkup", "teeth_cleaning", "eye_exam", "haircut"), t.tasks.map { it.id }.toSet())
            // No reliable source gives a fixed interval for these two, so the app must not suggest one.
            assertEquals(setOf("doctor_checkup", "haircut"), t.tasks.filter { it.suggested == null }.map { it.id }.toSet())
        }
    }

    @Test fun woman1() = shoot("woman-1", "adult_woman_1")
    @Test fun woman2() = shoot("woman-2", "adult_woman_2")
    @Test fun man1() = shoot("man-1", "adult_man_1")
    @Test fun man2() = shoot("man-2", "adult_man_2")
    @Test fun teeth() = shoot("teeth", "adult_woman_2", "teeth")
    @Test fun eyes() = shoot("eyes", "adult_man_1", "eyes")
    @Test fun hair() = shoot("hair", "adult_woman_2", "hair")
    @Test fun checkup() = shoot("checkup", "adult_man_2", "checkup")
}
