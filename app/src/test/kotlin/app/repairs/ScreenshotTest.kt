package app.repairs

import androidx.compose.runtime.Composable
import androidx.compose.ui.test.hasScrollAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollToNode
import androidx.test.core.app.ApplicationProvider
import app.repairs.core.Records
import app.repairs.core.StatusEngine
import app.repairs.ui.AppRoot
import app.repairs.ui.AppState
import app.repairs.ui.Actions
import app.repairs.ui.Place
import app.repairs.ui.RepairsTheme
import app.repairs.sync.SyncProblem
import app.repairs.sync.SyncState
import app.repairs.viewer.modelSurface
import com.github.takahirom.roborazzi.ExperimentalRoborazziApi
import com.github.takahirom.roborazzi.captureScreenRoboImage
import java.lang.reflect.Proxy
import java.time.Instant
import kotlinx.coroutines.flow.emptyFlow
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** Draws the screens to app/build/screenshots at Pixel 9 Pro size, with made-up records. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(application = android.app.Application::class)
class ScreenshotTest {
    @get:Rule val compose = createComposeRule()
    private val surface = PreviewSurface()
    private val nothing = Proxy.newProxyInstance(javaClass.classLoader, arrayOf(Actions::class.java)) { me, method, args ->
        when (method.name) { "equals" -> me === args[0]; "hashCode" -> 0; "toString" -> "nothing"; else -> null }
    } as Actions

    @Before fun setUp() { modelSurface = surface }

    private fun show(records: Records = Sample.records, at: Place.OneThing? = null, remindersOn: Boolean = true, sync: SyncState = SyncState()) {
        val catalog = App.loadCatalog(ApplicationProvider.getApplicationContext<android.content.Context>().assets)
        val state = AppState(catalog, records, StatusEngine.evaluateAll(catalog, records, Sample.today), Sample.today, remindersOn, null, sync)
        compose.setContent { Screen(state, at) }
        compose.waitForIdle()
    }

    @Composable private fun Screen(state: AppState, at: Place.OneThing?) =
        RepairsTheme { AppRoot(state, nothing, emptyFlow(), at, {}, {}) }

    @OptIn(ExperimentalRoborazziApi::class)
    private fun shoot(name: String) {
        compose.waitForIdle()
        if (name.startsWith("thing")) { surface.refresh(); compose.waitForIdle() }
        captureScreenRoboImage("build/screenshots/$name.png")
    }

    @Test fun home() { show(remindersOn = false); shoot("home") }
    @Test fun homeEmpty() { show(Records()); shoot("home-empty") }
    @Test fun homeDark() { RuntimeEnvironment.setQualifiers("+night"); show(); shoot("home-dark") }
    @Test fun homeBigText() { RuntimeEnvironment.setFontScale(1.6f); show(); shoot("home-big-text") }

    @Test fun thing() { show(at = Place.OneThing("bike")); shoot("thing") }
    @Test fun thingDark() { RuntimeEnvironment.setQualifiers("+night"); show(at = Place.OneThing("bike")); shoot("thing-dark") }
    @Test fun thingNothingLogged() { show(at = Place.OneThing("bike2")); shoot("thing-nothing-logged") }
    @Test fun thingInside() {
        show(at = Place.OneThing("bike"))
        compose.onNodeWithText("See inside").performClick()
        shoot("thing-inside")
    }
    @Test fun part() { show(at = Place.OneThing("bike", "tire_rear")); shoot("thing-part") }
    @Test fun partBooked() { show(at = Place.OneThing("bike", "brake_rear")); shoot("thing-part-booked") }
    @Test fun partHidden() { show(at = Place.OneThing("bike", "chain")); shoot("thing-part-hidden") }
    @Test fun partBigText() { RuntimeEnvironment.setFontScale(1.6f); show(at = Place.OneThing("bike", "tire_rear")); shoot("thing-part-big-text") }

    @Test fun logForm() {
        show(at = Place.OneThing("bike", "tire_rear"))
        compose.onNodeWithText("Log replacement").performClick()
        shoot("thing-form-log")
    }
    @Test fun scheduleForm() {
        show(at = Place.OneThing("bike", "tire_rear"))
        compose.onNodeWithText("Change").performClick()
        shoot("thing-form-schedule")
    }
    private fun settings(name: String, sync: SyncState) {
        show(sync = sync)
        compose.onNode(androidx.compose.ui.test.hasContentDescription("Settings")).performClick()
        shoot(name)
    }
    @Test fun settingsAbout() {
        settings("settings", SyncState())
        compose.onNode(hasScrollAction()).performScrollToNode(hasText("Sources and licenses"))
        compose.onNodeWithText("Get the newest version").assertExists()
        shoot("settings-about")
        compose.onNodeWithText("Sources and licenses").performClick()
        shoot("credits")
        compose.onNodeWithText("License texts").performClick()
        compose.onNodeWithText("Apache License 2.0").assertExists()
        shoot("licenses")
    }
    private val synced = SyncState("https://upkeep.example.com", on = true, lastSynced = Instant.parse("2026-06-15T15:05:00Z"))

    @Test fun settings() = settings("settings", SyncState())
    @Test fun settingsSyncing() = settings("settings-syncing", synced)
    @Test fun settingsSyncProblem() {
        RuntimeEnvironment.setFontScale(1.6f)
        settings("settings-sync-problem", synced.copy(problem = SyncProblem.OFFLINE))
    }
    @Test fun settingsSignedOut() {
        RuntimeEnvironment.setQualifiers("+night")
        settings("settings-signed-out", synced.copy(problem = SyncProblem.SIGNED_OUT))
    }
    @Test fun settingsAskToSync() {
        settings("settings", SyncState())
        compose.onNodeWithText("Sync with Claude").performClick()
        shoot("settings-ask-to-sync")
    }
    @Test fun settingsEraseHeld() = settings("settings-erase-held", synced.copy(problem = SyncProblem.TROUBLE, eraseHeld = true))
    @Test fun settingsCopyLeftBy04() {
        settings("settings-copy-left-by-0-4", SyncState(copyLeft = true))
        compose.onNodeWithText("Lets go of the online copy that is still there.").assertExists()
    }
    @Test fun settingsInterrupted() = settings("settings-interrupted", SyncState(interrupted = true))
    @Test fun settingsErasing() = settings("settings-erasing", synced.copy(problem = SyncProblem.OFFLINE, erasing = true))
    @Test fun settingsCopyLeft() {
        settings("settings-copy-left", SyncState("https://upkeep.example.com", copyLeft = true))
        compose.onNodeWithText("Erase the online copy").performClick()
        shoot("settings-ask-to-erase-later")
    }
    @Test fun settingsAskToErase() {
        settings("settings-syncing", synced)
        compose.onNodeWithText("Erase the online copy").performClick()
        shoot("settings-ask-to-erase")
    }
}
