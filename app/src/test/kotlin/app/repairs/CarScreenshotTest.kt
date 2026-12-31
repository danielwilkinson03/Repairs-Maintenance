package app.repairs

import android.content.Context
import androidx.compose.ui.test.hasScrollToKeyAction
import androidx.compose.ui.test.performScrollToKey
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.test.core.app.ApplicationProvider
import app.repairs.core.Action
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
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** Draws the car screens to app/build/screenshots/car-*.png, with made-up records. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(application = android.app.Application::class)
class CarScreenshotTest {
    @get:Rule val compose = createComposeRule()
    private val surface = PreviewSurface()
    private val nothing = Proxy.newProxyInstance(javaClass.classLoader, arrayOf(Actions::class.java)) { me, method, args ->
        when (method.name) { "equals" -> me === args[0]; "hashCode" -> 0; "toString" -> "nothing"; else -> null }
    } as Actions
    private val today = Sample.today
    private val catalog = App.loadCatalog(ApplicationProvider.getApplicationContext<Context>().assets)

    @Before fun setUp() { modelSurface = surface }

    private fun done(task: String, action: Action, daysAgo: Long) =
        ServiceEntry("car-$task", "car", task, action, today.minusDays(daysAgo), null, "", 1)

    private val records = Records(
        things = listOf(Thing("car", "compact_suv", "Sample car", 1)),
        entries = listOf(
            done("change_engine_oil", Action.REPLACE, 20), done("replace_oil_filter", Action.REPLACE, 20),
            done("replace_wiper_left", Action.REPLACE, 400), done("replace_brake_fluid", Action.REPLACE, 690),
            done("rotate_tire_front_left", Action.SERVICE, 150),
        ),
    )

    @OptIn(ExperimentalRoborazziApi::class)
    private fun shoot(name: String, part: String? = null, records: Records = this.records) {
        val state = AppState(catalog, records, StatusEngine.evaluateAll(catalog, records, today), today, true, null)
        compose.setContent { RepairsTheme { AppRoot(state, nothing, emptyFlow(), Place.OneThing("car", part), {}, {}) } }
        compose.waitForIdle()
        surface.refresh()
        compose.waitForIdle()
        captureScreenRoboImage("build/screenshots/car-$name.png")
    }

    @Test fun whole() = shoot("whole")
    @Test fun oilFilter() = shoot("oil-filter", "oil_filter")
    @Test fun coolant() = shoot("coolant", "coolant")
    @Test fun brakeFluid() = shoot("brake-fluid", "brake_fluid")
    @Test fun allWheelDriveUnused() = shoot("awd-unused", "rear_differential")
    @Test fun allWheelDriveUsed() =
        shoot("awd-used", "rear_differential", records.copy(entries = records.entries + done("inspect_rear_differential_oil", Action.INSPECT, 300)))
    @OptIn(ExperimentalRoborazziApi::class)
    @Test fun allWheelDriveList() {
        shoot("whole")
        compose.onNode(hasScrollToKeyAction()).performScrollToKey("All-wheel drive only")
        compose.waitForIdle()
        captureScreenRoboImage("build/screenshots/car-awd-list.png")
    }
    @Test fun longNameBigText() { RuntimeEnvironment.setFontScale(1.6f); shoot("big-text", "intercooler_coolant") }
}
