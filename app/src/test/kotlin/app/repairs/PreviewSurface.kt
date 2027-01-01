package app.repairs

import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Box
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.unit.IntSize
import app.repairs.core.Bounds
import app.repairs.core.DesignMesh
import app.repairs.core.Orbit
import app.repairs.core.Vec3
import app.repairs.viewer.ModelSurface
import app.repairs.viewer.ModelViewState
import app.repairs.viewer.Tapped
import java.io.File
import kotlin.math.pow

/** Stands in for the phone's 3D view by asking tools/preview for the same picture. */
class PreviewSurface : ModelSurface {
    private val root = File(System.getProperty("repo.root")!!)
    private val home = run {
        val version = Regex("filament = \"(.*)\"").find(File(root, "gradle/libs.versions.toml").readText())!!.groupValues[1]
        File(System.getenv("PREVIEW_HOME") ?: "${System.getProperty("user.home")}/.cache/repairs-preview", version)
    }
    val realPicture = File(home, "preview").exists()
    lateinit var state: ModelViewState
    lateinit var tap: (Tapped) -> Unit
    private var image by mutableStateOf<ImageBitmap?>(null)

    @Composable
    override fun Draw(state: ModelViewState, onTap: (Tapped) -> Unit, modifier: Modifier) {
        this.state = state
        tap = onTap
        LaunchedEffect(state) {
            image = null
            if (realPicture) run(16, 16, null) else {
                val ids = state.spec.parts.map { it.id }
                state.parts = ids.withIndex().associate { (i, id) ->
                    val at = Vec3((i % 3) * 0.4f - 0.4f, (i / 3) * 0.3f, 0f)
                    id to Bounds(at, at + Vec3(0.1f, 0.1f, 0.1f))
                }
                state.whole = state.parts.values.reduce(Bounds::union)
            }
            state.frameIfNeeded()
        }
        Box(modifier.onSizeChanged { state.size = it; state.frameIfNeeded() }) {
            image?.let { Image(it, null, Modifier.matchParentSize(), contentScale = ContentScale.FillBounds) }
        }
    }

    /** Draws the model as the screen now wants it. */
    fun refresh() {
        val size: IntSize = state.size
        if (realPicture) state.orbit?.let { image = run(size.width, size.height, it) }
    }

    private fun run(w: Int, h: Int, orbit: Orbit?): ImageBitmap {
        val dir = kotlin.io.path.createTempDirectory().toFile()
        val glb = state.design?.let { d -> File(dir, "model.glb").apply { writeBytes(DesignMesh.glb(d)) } } ?: listOf("content", "samples").map { File(root, "$it/${state.folder}/model.glb") }.first { it.exists() }
        val hinged = String(glb.readBytes(), Charsets.ISO_8859_1).let { text -> state.spec.covers.map { it.id }.filter { "open_$it" in text } }
        val lines = buildList {
            add("glb $glb")
            add("env ${File(root, "app/src/main/assets/viewer/studio_ibl.ktx")}")
            add("materials ${File(home, "materials")}")
            add("out ${File(dir, "image")}")
            add("bounds ${File(dir, "bounds")}")
            add("size $w $h")
            state.away.forEach { add(if (it in hinged) "open $it" else "ghost $it") }
            state.paints.forEach { (id, p) ->
                val c = listOf(16, 8, 0).map { linear((p.rgb shr it and 255) / 255.0) }
                add("coat $id ${c.joinToString(" ")} ${p.strength} ${if (p.selected) 1 else 0}")
            }
            if (orbit != null) {
                val e = orbit.eye
                val t = orbit.target
                add("camera ${e.x} ${e.y} ${e.z} ${t.x} ${t.y} ${t.z} ${Orbit.FOV_DEGREES} ${orbit.distance * 0.02} ${orbit.distance + state.whole!!.radius * 8}")
            }
        }
        val scene = File(dir, "scene").apply { writeText(lines.joinToString("\n")) }
        val process = ProcessBuilder(File(home, "preview").path, scene.path).redirectErrorStream(true).apply {
            val icd = File("/opt/lavapipe/lvp_icd.json")
            if (icd.exists()) environment().putIfAbsent("VK_ICD_FILENAMES", icd.path)
        }.start()
        val said = process.inputStream.bufferedReader().readText()
        check(process.waitFor() == 0) { said.takeLast(1500) }
        val bounds = File(dir, "bounds").readLines().map { it.split(' ') }.associate { (id, a, b, c, d, e, f) ->
            id to Bounds(Vec3(a.toFloat(), b.toFloat(), c.toFloat()), Vec3(d.toFloat(), e.toFloat(), f.toFloat()))
        }
        state.parts = bounds - "__model__"
        if (state.whole == null) state.whole = bounds.getValue("__model__")
        // Straight colors for setPixels; the picture's are already multiplied by how solid they are.
        val raw = File(dir, "image").readBytes()
        val pixels = IntArray(w * h) { i ->
            val a = raw[i * 4 + 3].toInt() and 255
            fun c(k: Int) = if (a == 0) 0 else minOf(255, (raw[i * 4 + k].toInt() and 255) * 255 / a)
            (a shl 24) or (c(0) shl 16) or (c(1) shl 8) or c(2)
        }
        val bitmap = Bitmap.createBitmap(pixels, w, h, Bitmap.Config.ARGB_8888)
        dir.deleteRecursively()
        return bitmap.asImageBitmap()
    }

    private fun linear(c: Double) = if (c <= 0.04045) c / 12.92 else ((c + 0.055) / 1.055).pow(2.4)
    private operator fun <T> List<T>.component6() = this[5]
    private operator fun <T> List<T>.component7() = this[6]
}
