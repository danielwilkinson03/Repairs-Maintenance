package app.repairs

import androidx.compose.foundation.layout.size
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.test.getBoundsInRoot
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import app.repairs.core.Bounds
import app.repairs.core.ModelSpec
import app.repairs.core.PartSpec
import app.repairs.core.Summary
import app.repairs.core.Vec3
import app.repairs.ui.RepairsTheme
import app.repairs.viewer.ModelViewState
import app.repairs.viewer.PartLabels
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/** The label as it really lands on screen when a small part is selected. */
@RunWith(RobolectricTestRunner::class)
@Config(application = android.app.Application::class)
class SelectedLabelTest {
    @get:Rule val compose = createComposeRule()

    @Test fun `the selected small part stays uncovered`() {
        val part = Bounds(Vec3(-0.03f, -0.01f, 0.9f), Vec3(0.03f, 0.01f, 1f))
        val model = ModelViewState("sample", ModelSpec("sample", "Sample", parts = listOf(PartSpec("small", "Small part")), credits = emptyList()))
        model.whole = Bounds(Vec3(-1f, -1f, -1f), Vec3(1f, 1f, 1f))
        model.parts = mapOf("small" to part)
        var middle = 0f
        var half = 0f
        compose.setContent {
            val density = LocalDensity.current
            val size = with(density) { IntSize(400.dp.roundToPx(), 400.dp.roundToPx()) }
            model.size = size
            model.frameIfNeeded()
            val ys = part.corners().map { model.orbit!!.project(it, size.width, size.height)!!.second / density.density }
            middle = (ys.min() + ys.max()) / 2
            half = (ys.max() - ys.min()) / 2
            RepairsTheme { PartLabels(model, mapOf("small" to Summary(null, 1, 1)), "small", true, Modifier.size(400.dp)) {} }
        }
        val label = compose.onNodeWithText("Small part").getBoundsInRoot()
        assertTrue("label $label, part $middle ± $half", label.bottom.value <= middle - half || label.top.value >= middle + half)
    }
}
