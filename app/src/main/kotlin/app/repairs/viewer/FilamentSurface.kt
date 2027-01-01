package app.repairs.viewer

import android.view.TextureView
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.calculateCentroid
import androidx.compose.foundation.gestures.calculatePan
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChanged
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.viewinterop.AndroidView
import app.repairs.core.DesignMesh
import java.io.IOException
import java.nio.ByteBuffer
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

/** The real viewer: Google's Filament engine drawing into the screen. */
@Composable
fun FilamentSurface(state: ModelViewState, onTap: (Tapped) -> Unit, modifier: Modifier) {
    val context = LocalContext.current
    var scene by remember(state) { mutableStateOf<ModelScene?>(null) }
    val tap by rememberUpdatedState(onTap)

    AndroidView(
        factory = { TextureView(it).apply { isOpaque = false } },
        modifier = modifier.modelGestures(state) { at, reach -> scene?.pick(at.x, at.y, reach) { tap(it) } },
        update = { view -> if (scene == null && !state.failed) scene = ModelScene(view, state) },
    )
    DisposableEffect(state) { onDispose { scene?.destroy(); scene = null } }

    LaunchedEffect(scene) {
        val s = scene ?: return@LaunchedEffect
        try {
            val model = withContext(Dispatchers.IO) {
                val bytes = state.design?.let(DesignMesh::glb) ?: context.assets.open("content/${state.folder}/model.glb").use { it.readBytes() }
                ByteBuffer.allocateDirect(bytes.size).apply { put(bytes); flip() }
            }
            s.load(model)
        } catch (e: CancellationException) {
            throw e
        } catch (e: IOException) {
            state.failed = true
        } catch (e: RuntimeException) {
            // A model that can't be drawn must not take its records down with it.
            state.failed = true
        }
    }
    LaunchedEffect(scene) {
        val s = scene ?: return@LaunchedEffect
        // Redraw only when something changed, so a still model uses no battery.
        snapshotFlow { listOf(state.orbit, state.paints, state.away, state.size, state.whole) }.collect { s.changed() }
    }
}

/** One finger turns, two fingers zoom and slide, a tap picks. */
private fun Modifier.modelGestures(state: ModelViewState, onTap: (Offset, reach: Float) -> Unit) =
    pointerInput(state) {
        awaitEachGesture {
            val down = awaitFirstDown(requireUnconsumed = false)
            var moved = false
            var travelled = Offset.Zero
            do {
                val event = awaitPointerEvent()
                val fingers = event.changes.count { it.pressed }
                val pan = event.calculatePan()
                travelled += pan
                if (fingers > 1 || travelled.getDistance() > viewConfiguration.touchSlop) {
                    if (fingers > 1) {
                        state.zoom(event.calculateZoom())
                        if (event.calculateCentroid() != Offset.Unspecified) state.pan(pan.x, pan.y)
                    } else if (fingers == 1) {
                        state.turn(pan.x, pan.y)
                    }
                    moved = true
                }
                event.changes.forEach { if (it.positionChanged()) it.consume() }
            } while (event.changes.any { it.pressed })
            if (!moved) onTap(down.position, 22 * density)
        }
    }
