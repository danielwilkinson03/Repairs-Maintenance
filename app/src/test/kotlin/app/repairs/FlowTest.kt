package app.repairs

import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createAndroidComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performTextInput
import app.repairs.viewer.Tapped
import app.repairs.viewer.modelSurface
import org.junit.Rule
import org.junit.Test
import org.junit.rules.ExternalResource
import org.junit.rules.RuleChain
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

/** Uses the real app the way Daniel would, from an empty start. */
@OptIn(ExperimentalTestApi::class)
@RunWith(RobolectricTestRunner::class)
class FlowTest {
    private val surface = PreviewSurface()
    private val compose = createAndroidComposeRule<MainActivity>()
    @get:Rule val rules: RuleChain = RuleChain.outerRule(object : ExternalResource() {
        override fun before() { modelSurface = surface }
    }).around(compose)

    private fun tap(text: String) = compose.onNodeWithText(text).performClick()
    private fun wait(text: String) = compose.waitUntilAtLeastOneExists(hasText(text), 10_000)

    private fun chooseSample() {
        val choice = compose.onAllNodesWithText("Sample bicycle")
        if (choice.fetchSemanticsNodes().isNotEmpty()) choice.onFirst().performClick()
    }

    @Test fun `add, tap a part, log it, set how often, undo`() {
        wait("Add a vehicle")
        tap("Add a vehicle")
        chooseSample()
        compose.onNode(hasSetTextAction()).performTextInput("Test bike")
        tap("Add")
        wait("Test bike")
        compose.waitUntil(10_000) { surface.state.orbit != null }

        compose.runOnIdle { surface.tap(Tapped.Part("grips")) }
        wait("Log replacement")
        compose.onNodeWithText("Log the last time to start tracking").assertExists()
        tap("Log replacement")
        tap("Save")
        wait("No schedule set")

        compose.onAllNodesWithText("Set").onFirst().performClick()
        compose.onNodeWithText("Every").performTextInput("2")
        tap("years")
        tap("Save")
        wait("Every 2 years")
        wait("Good")

        compose.activityRule.scenario.recreate()
        wait("Every 2 years")

        compose.onNode(hasContentDescription("Options for", substring = true)).performScrollTo().performClick()
        tap("Delete")
        compose.onAllNodesWithText("Delete").onFirst().performClick()
        wait("Log the last time to start tracking")

        compose.runOnIdle { compose.activity.onBackPressedDispatcher.onBackPressed() }
        wait("Handlebar grips")
        compose.runOnIdle { compose.activity.onBackPressedDispatcher.onBackPressed() }
        wait("Nothing logged yet")
        compose.onNodeWithText("Test bike").assertIsDisplayed()

        // The same part again, by notification: it must open the part each time, even when already on screen.
        val id = compose.activity.let { kotlinx.coroutines.runBlocking { App.of(it).repository.everything().things.single().id } }
        repeat(2) {
            compose.activityRule.scenario.onActivity { a -> a.startActivity(MainActivity.open(a, id, "grips")) }
            compose.activityRule.scenario.onActivity { a ->
                org.robolectric.Shadows.shadowOf(a).nextStartedActivity?.let { next -> org.robolectric.util.ReflectionHelpers.callInstanceMethod<Unit>(a, "onNewIntent", org.robolectric.util.ReflectionHelpers.ClassParameter.from(android.content.Intent::class.java, next)) }
            }
            wait("Log replacement")
            compose.runOnIdle { compose.activity.onBackPressedDispatcher.onBackPressed() }
            wait("Gray means nothing is logged yet.")
        }

        tap("Add mileage")
        compose.onNode(hasSetTextAction()).performTextInput("12345.6")
        tap("Save")
        wait("12,345 miles")
    }

    @Test fun `tapping a cover opens it and tapping nothing goes back`() {
        wait("Add a vehicle")
        tap("Add a vehicle")
        chooseSample()
        tap("Add")
        wait("Gray means nothing is logged yet.")
        compose.waitUntil(10_000) { surface.state.orbit != null }
        compose.runOnIdle { surface.tap(Tapped.Cover("box_lid")) }
        compose.runOnIdle { check(surface.state.away == setOf("box_lid")) }
        compose.runOnIdle { surface.tap(Tapped.Part("chain")) }
        wait("Clean and oil chain")
        compose.runOnIdle { check("chain_guard" in surface.state.away) }
        compose.runOnIdle { surface.tap(Tapped.Nothing) }
        wait("Gray means nothing is logged yet.")
    }

    @Test fun `a person with a very long name, and one dentist visit logged for both tasks`() {
        val name = "Someone With A Very Long Made Up Name ".repeat(6).trim()
        wait("Add a person")
        tap("Add a person")
        compose.onAllNodesWithText("Woman", substring = true).onFirst().performClick()
        compose.onNode(hasSetTextAction()).performTextInput(name)
        tap("Add")
        wait("Gray means nothing is logged yet.")
        compose.waitUntil(10_000) { surface.state.orbit != null }

        compose.runOnIdle { surface.tap(Tapped.Part("teeth")) }
        compose.waitUntilAtLeastOneExists(hasText("Log visit"), 10_000)
        val repository = App.of(compose.activity).repository

        // One appointment can cover both, so that booking it quiets the reminders for both.
        compose.onAllNodesWithText("I booked it").onFirst().performClick()
        wait("Same appointment for these too?")
        compose.onNode(androidx.compose.ui.test.isToggleable()).performClick()
        tap("Save")
        compose.waitUntil(10_000) { kotlinx.coroutines.runBlocking { repository.everything().appointments.map { it.taskId }.toSet() == setOf("dental_checkup", "teeth_cleaning") } }
        compose.waitUntilDoesNotExist(hasText("Same appointment for these too?"), 10_000)

        compose.onAllNodesWithText("Log visit").onFirst().performClick()
        wait("Done at the same time?")
        // Leaving halfway: turning the phone must neither lose the form nor save anything.
        compose.activityRule.scenario.recreate()
        wait("Done at the same time?")
        check(kotlinx.coroutines.runBlocking { repository.everything().entries.isEmpty() })

        compose.onNode(androidx.compose.ui.test.isToggleable()).performClick()
        tap("Save")
        compose.waitUntil(10_000) { kotlinx.coroutines.runBlocking { repository.everything().entries.size == 2 } }
        val saved = kotlinx.coroutines.runBlocking { repository.everything() }
        check(saved.entries.map { it.taskId }.toSet() == setOf("dental_checkup", "teeth_cleaning"))
        wait("Good")
    }
}
