package app.repairs.viewer

import androidx.annotation.VisibleForTesting
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.tween
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Stable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.IntSize
import app.repairs.core.Bounds
import app.repairs.core.Design
import app.repairs.core.ModelSpec
import app.repairs.core.Orbit
import app.repairs.core.ViewSpec

/** How one part is painted: an sRGB color, how strong the coat is, and whether it's the selected part. */
data class Paint(val rgb: Int, val strength: Float, val selected: Boolean)

sealed interface Tapped {
    data class Part(val id: String) : Tapped
    data class Cover(val id: String) : Tapped
    data object Nothing : Tapped
}

/** What the model on screen should look like. Screens change this; a [ModelSurface] draws it. */
@Stable
class ModelViewState(val folder: String, val spec: ModelSpec, val design: Design? = null) {
    var paints by mutableStateOf<Map<String, Paint>>(emptyMap())
    /** Covers opened or faded so the parts behind them show. */
    var away by mutableStateOf<Set<String>>(emptySet())
    var size by mutableStateOf(IntSize.Zero)

    // Filled in by the surface.
    var parts by mutableStateOf<Map<String, Bounds>>(emptyMap())
    var whole by mutableStateOf<Bounds?>(null)
    var failed by mutableStateOf(false)

    /** Null until the model has loaded and the first view is chosen. */
    var orbit by mutableStateOf<Orbit?>(null)
        private set
    private val travel = Animatable(1f)

    fun frameIfNeeded() {
        val box = whole ?: return
        if (orbit == null && size != IntSize.Zero) orbit = Orbit.framing(box, size.width, size.height)
    }

    fun turn(dx: Float, dy: Float) = move { it.turned(-dx * DEGREES_PER_WIDTH / size.width, dy * DEGREES_PER_WIDTH / size.width) }
    fun zoom(factor: Float) = move { it.zoomed(factor, whole!!) }
    fun pan(dx: Float, dy: Float) = move { it.panned(dx, dy, size.height, whole!!) }

    private fun move(change: (Orbit) -> Orbit) { if (whole != null) orbit = orbit?.let(change) }

    suspend fun showWhole() {
        val box = whole ?: return
        val now = orbit ?: return
        flyTo(Orbit.framing(box, size.width, size.height, now.yaw, now.pitch.coerceIn(10f, 40f)))
    }

    suspend fun show(view: ViewSpec) = flyTo(Orbit.of(view))

    /** Moves in on a part: to the view the model has for it if there is one, or else to a fair guess. */
    suspend fun showPart(id: String) {
        spec.viewFor(id)?.let { return show(it) }
        val part = parts[id] ?: return
        val box = whole ?: return
        val now = orbit ?: return
        val yaw = Orbit.bestYaw(part, box, now.yaw)
        val pitch = now.pitch.coerceIn(8f, 45f)
        val far = Orbit.framing(box, size.width, size.height, yaw, pitch).distance
        val near = Orbit.framing(part, size.width, size.height, yaw, pitch).distance
        flyTo(Orbit(part.center, (near * 2.2f).coerceIn(far * 0.15f, far), yaw, pitch))
    }

    private suspend fun flyTo(end: Orbit) {
        val start = orbit ?: return
        travel.snapTo(0f)
        travel.animateTo(1f, tween(550, easing = FastOutSlowInEasing)) { orbit = start.toward(end, value) }
    }

    private companion object { const val DEGREES_PER_WIDTH = 220f }
}

/** Draws a [ModelViewState]. The app uses the phone's graphics chip; screenshot tests use a desktop stand-in. */
fun interface ModelSurface {
    @Composable
    fun Draw(state: ModelViewState, onTap: (Tapped) -> Unit, modifier: Modifier)
}

/** The surface in use. Tests swap it, because the real one needs an Android graphics chip. */
var modelSurface: ModelSurface = ModelSurface { state, onTap, modifier -> FilamentSurface(state, onTap, modifier) }
    @VisibleForTesting set
