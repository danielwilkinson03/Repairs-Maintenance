package app.repairs

import android.content.Context
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.test.core.app.ApplicationProvider
import app.repairs.core.Action
import app.repairs.core.OwnModel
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
import java.io.File
import java.lang.reflect.Proxy
import kotlinx.coroutines.flow.emptyFlow
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** Draws the screens for a model Claude built to app/build/screenshots/own-*.png. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(application = android.app.Application::class)
class OwnModelScreenshotTest {
    @get:Rule val compose = createComposeRule()
    private val surface = PreviewSurface()
    private val nothing = Proxy.newProxyInstance(javaClass.classLoader, arrayOf(Actions::class.java)) { me, method, args ->
        when (method.name) { "equals" -> me === args[0]; "hashCode" -> 0; "toString" -> "nothing"; else -> null }
    } as Actions
    private val today = Sample.today
    private val design = File(System.getProperty("repo.root")!!, "samples/designs/portable_generator.json").readText()

    private fun done(task: String, action: Action, daysAgo: Long) = ServiceEntry(task, "t", task, action, today.minusDays(daysAgo), null, "", 1)
    private val records = Records(
        things = listOf(Thing("t", "own_1", "Sample generator", 1)),
        entries = listOf(done("change_oil", Action.REPLACE, 40), done("replace_air_filter", Action.REPLACE, 40)),
        models = listOf(OwnModel("own_1", design, 1)),
    )

    @Before fun setUp() { modelSurface = surface }

    @OptIn(ExperimentalRoborazziApi::class)
    private fun shoot(name: String, place: Place.OneThing?) {
        val catalog = App.loadCatalog(ApplicationProvider.getApplicationContext<Context>().assets).with(records)
        val state = AppState(catalog, records, StatusEngine.evaluateAll(catalog, records, today), today, true, null)
        compose.setContent { RepairsTheme { AppRoot(state, nothing, emptyFlow(), place, {}, {}) } }
        compose.waitForIdle()
        if (place != null) surface.refresh()
        compose.waitForIdle()
        captureScreenRoboImage("build/screenshots/own-$name.png")
    }

    @Test fun whole() = shoot("whole", Place.OneThing("t", null))
    @Test fun airFilter() = shoot("part", Place.OneThing("t", "air_filter"))
    @Test fun home() = shoot("home", null)
}
