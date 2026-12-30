package app.repairs.viewer

import android.content.res.AssetManager
import android.os.Handler
import android.os.Looper
import android.view.Choreographer
import android.view.Surface
import android.view.TextureView
import androidx.compose.ui.unit.IntSize
import app.repairs.core.Bounds
import app.repairs.core.Orbit
import app.repairs.core.Vec3
import com.google.android.filament.Box
import com.google.android.filament.Camera
import com.google.android.filament.ColorGrading
import com.google.android.filament.Colors
import com.google.android.filament.Engine
import com.google.android.filament.EntityManager
import com.google.android.filament.IndexBuffer
import com.google.android.filament.LightManager
import com.google.android.filament.Material
import com.google.android.filament.MaterialInstance
import com.google.android.filament.RenderableManager
import com.google.android.filament.SwapChain
import com.google.android.filament.SwapChainFlags
import com.google.android.filament.ToneMapper
import com.google.android.filament.VertexBuffer
import com.google.android.filament.View
import com.google.android.filament.Viewport
import com.google.android.filament.android.DisplayHelper
import com.google.android.filament.android.UiHelper
import com.google.android.filament.gltfio.AssetLoader
import com.google.android.filament.gltfio.FilamentAsset
import com.google.android.filament.gltfio.FilamentInstance
import com.google.android.filament.gltfio.ResourceLoader
import com.google.android.filament.gltfio.UbershaderProvider
import com.google.android.filament.utils.KTX1Loader
import com.google.android.filament.utils.Utils
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.sin

/**
 * Everything the graphics engine holds for one model on screen. Main thread only.
 * tools/preview/preview.cpp draws the same scene on a computer; keep lighting and materials in step.
 */
class ModelScene(private val surface: TextureView, private val state: ModelViewState) {
    private val engine = Engine.create(Engine.Backend.OPENGL)
    private val renderer = engine.createRenderer()
    private val scene = engine.createScene()
    private val view = engine.createView()
    private val cameraEntity = EntityManager.get().create()
    private val camera = engine.createCamera(cameraEntity)
    private val display = DisplayHelper(surface.context)
    private val window = UiHelper(UiHelper.ContextErrorPolicy.DONT_CHECK)
    private var swapChain: SwapChain? = null
    private var destroyed = false

    private val coat = material("coat")
    private val ghost = material("ghost")
    private val ground = material("ground")
    private val ghostPaint = ghost.createInstance().apply { setParameter("tint", 0.45f, 0.6f, 0.75f) }
    private val sun = EntityManager.get().create()
    private val environmentBundle = KTX1Loader.createIndirectLight(engine, direct(surface.context.assets, "viewer/studio_ibl.ktx"))
    private val environment = checkNotNull(environmentBundle.indirectLight)
    private val grading = ColorGrading.Builder().toneMapper(ToneMapper.PBRNeutral()).build(engine)

    private val materials = UbershaderProvider(engine)
    private val loader = AssetLoader(engine, materials, EntityManager.get())
    private val resources = ResourceLoader(engine, true)
    private var asset: FilamentAsset? = null
    private var ready = false
    private var floor: Floor? = null

    /** One drawable piece of the model, with its twin that carries the status coat. */
    private class Piece(
        val entity: Int,
        val coatEntity: Int,
        val part: String?,
        val cover: String?,
        val own: List<MaterialInstance>,
        val coat: MaterialInstance?,
    ) {
        var ghosted = false
        var coated = false
    }

    private class Floor(val entity: Int, val vertices: VertexBuffer, val indices: IndexBuffer, val paint: MaterialInstance)

    private class Hinge(val cover: String, val index: Int, val seconds: Float) { var at = 0f }

    private var pieces = emptyList<Piece>()
    private var byEntity = emptyMap<Int, Piece>()
    private var copies = emptyList<FilamentInstance>()
    private var hinges = emptyList<Hinge>()

    private val clock = Choreographer.getInstance()
    private var framesLeft = 0
    private var lastFrame = 0L
    private var scheduled = false
    private val onFrame = Choreographer.FrameCallback(::frame)

    init {
        environment.intensity = 25_000f
        scene.indirectLight = environment
        LightManager.Builder(LightManager.Type.DIRECTIONAL)
            .color(1.0f, 0.97f, 0.92f).intensity(60_000f).direction(-0.5f, -1f, -0.45f)
            .castShadows(true).shadowOptions(LightManager.ShadowOptions().apply { mapSize = 2048 })
            .build(engine, sun)
        scene.addEntity(sun)

        camera.setExposure(16f, 1f / 125f, 100f)
        view.scene = scene
        view.camera = camera
        view.blendMode = View.BlendMode.TRANSLUCENT
        view.colorGrading = grading
        view.multiSampleAntiAliasingOptions = View.MultiSampleAntiAliasingOptions().apply { enabled = true; sampleCount = 4 }
        view.ambientOcclusionOptions = View.AmbientOcclusionOptions().apply { enabled = true; radius = 0.15f; intensity = 1f }
        view.setShadowType(View.ShadowType.PCF)
        renderer.clearOptions = renderer.clearOptions.apply { clear = true; setClearColor(0.0, 0.0, 0.0, 0.0) }

        window.isOpaque = false
        window.renderCallback = object : UiHelper.RendererCallback {
            override fun onNativeWindowChanged(s: Surface) {
                swapChain?.let(engine::destroySwapChain)
                swapChain = engine.createSwapChain(s, window.swapChainFlags or SwapChainFlags.CONFIG_TRANSPARENT)
                display.attach(renderer, surface.display)
                changed()
            }

            override fun onDetachedFromSurface() {
                display.detach()
                swapChain?.let { engine.destroySwapChain(it); engine.flushAndWait(); swapChain = null }
            }

            override fun onResized(width: Int, height: Int) {
                view.viewport = Viewport(0, 0, width, height)
                state.size = IntSize(width, height)
                state.frameIfNeeded()
                changed()
            }
        }
        window.attachTo(surface)
    }

    /** Throws IllegalStateException if the file can't be used. */
    fun load(glb: ByteBuffer) {
        if (destroyed) return
        // Two copies share one set of shapes: the realistic model, and the status coat over it.
        val pair = arrayOfNulls<FilamentInstance>(2)
        val loaded = checkNotNull(loader.createInstancedAsset(glb, pair)) { "Unreadable model" }
        asset = loaded
        copies = pair.map { checkNotNull(it) { "Unreadable model" } }
        check(resources.asyncBeginLoad(loaded)) { "Model textures failed to load" }
        changed()
    }

    private fun onLoaded(loaded: FilamentAsset) {
        ready = true
        loaded.releaseSourceData()
        val animator = copies[0].animator
        hinges = (0 until animator.animationCount).mapNotNull { i ->
            val name = animator.getAnimationName(i)
            if (name.startsWith("open_")) Hinge(name.removePrefix("open_"), i, animator.getAnimationDuration(i)) else null
        }
        hinges.forEach(::pose)

        val rm = engine.renderableManager
        val twins = copies[1].entities
        pieces = copies[0].entities.toList().mapIndexedNotNull { i, entity ->
            val r = rm.getInstance(entity)
            if (r == 0) return@mapIndexedNotNull null
            val (part, cover) = owner(loaded, entity)
            val twin = twins[i]
            val paint = if (part != null) coat.createInstance() else null
            if (paint != null) {
                val t = rm.getInstance(twin)
                for (p in 0 until rm.getPrimitiveCount(t)) rm.setMaterialInstanceAt(t, p, paint)
                rm.setCastShadows(t, false)
                rm.setPriority(t, 5)
            }
            Piece(entity, twin, part, cover, (0 until rm.getPrimitiveCount(r)).map { rm.getMaterialInstanceAt(r, it) }, paint)
        }
        byEntity = pieces.associateBy { it.entity }
        pieces.forEach { scene.addEntity(it.entity) }
        measure()
        state.whole?.let { floor = floorUnder(it) }
        state.frameIfNeeded()
    }

    /** The nearest cover above a mesh, unless a part comes first; and the part it belongs to. */
    private fun owner(asset: FilamentAsset, entity: Int): Pair<String?, String?> {
        val tm = engine.transformManager
        var cover: String? = null
        var at = entity
        while (at != 0) {
            val name = asset.getName(at).orEmpty()
            if (name.startsWith("part_")) return name.removePrefix("part_") to cover
            if (cover == null && name.startsWith("cover_")) cover = name.removePrefix("cover_")
            at = tm.getParent(tm.getInstance(at))
        }
        return null to cover
    }

    private fun measure() {
        val parts = HashMap<String, Bounds>()
        var whole: Bounds? = null
        for (piece in pieces) {
            val b = worldBounds(piece.entity)
            whole = whole?.union(b) ?: b
            piece.part?.let { parts[it] = parts[it]?.union(b) ?: b }
        }
        state.parts = parts
        // Opening a door must not shift the camera limits, so the first measure stands.
        if (state.whole == null) state.whole = whole
    }

    private fun worldBounds(entity: Int): Bounds {
        val rm = engine.renderableManager
        val tm = engine.transformManager
        val box = rm.getAxisAlignedBoundingBox(rm.getInstance(entity), Box())
        val m = tm.getWorldTransform(tm.getInstance(entity), FloatArray(16))
        val c = box.center
        val h = box.halfExtent
        return Bounds(Vec3(c[0] - h[0], c[1] - h[1], c[2] - h[2]), Vec3(c[0] + h[0], c[1] + h[1], c[2] + h[2]))
            .corners().map { p ->
                Vec3(
                    m[0] * p.x + m[4] * p.y + m[8] * p.z + m[12],
                    m[1] * p.x + m[5] * p.y + m[9] * p.z + m[13],
                    m[2] * p.x + m[6] * p.y + m[10] * p.z + m[14],
                )
            }.map { Bounds(it, it) }.reduce(Bounds::union)
    }

    /** Asks for a redraw. A few extra frames let shadows and shaders settle. */
    fun changed() {
        framesLeft = SETTLE_FRAMES
        schedule()
    }

    private fun schedule() {
        if (!scheduled && !destroyed) {
            scheduled = true
            clock.postFrameCallback(onFrame)
        }
    }

    private fun frame(nanos: Long) {
        scheduled = false
        if (destroyed) return
        val loaded = asset
        if (loaded != null && !ready) {
            resources.asyncUpdateLoad()
            if (resources.asyncGetLoadProgress() >= 1f) onLoaded(loaded)
            framesLeft = SETTLE_FRAMES
        }
        val seconds = if (lastFrame == 0L) 0f else ((nanos - lastFrame) / 1e9f).coerceAtMost(0.05f)
        lastFrame = nanos
        if (ready) {
            if (swing(seconds)) framesLeft = SETTLE_FRAMES
            paint()
        }
        val chain = swapChain
        val orbit = state.orbit
        if (ready && chain != null && window.isReadyToRender && orbit != null && view.viewport.height > 0) {
            aim(orbit)
            if (renderer.beginFrame(chain, nanos)) {
                renderer.render(view)
                renderer.endFrame()
                framesLeft--
            }
        } else if (ready) {
            // Nothing to draw on yet. Attaching or resizing the window asks again.
            framesLeft = 0
        }
        if (framesLeft > 0) schedule() else lastFrame = 0L
    }

    /** Moves hinged covers toward open or closed. True while any is moving. */
    private fun swing(seconds: Float): Boolean {
        var moving = false
        for (h in hinges) {
            val goal = if (h.cover in state.away) h.seconds else 0f
            if (h.at == goal) continue
            h.at = if (goal > h.at) (h.at + seconds).coerceAtMost(goal) else (h.at - seconds).coerceAtLeast(goal)
            pose(h)
            if (h.at == goal) measure()
            moving = true
        }
        return moving
    }

    private fun pose(h: Hinge) = copies.forEach { it.animator.applyAnimation(h.index, h.at) }

    private fun paint() {
        val rm = engine.renderableManager
        for (p in pieces) {
            val ghosted = p.cover != null && p.cover in state.away && hinges.none { it.cover == p.cover }
            if (ghosted != p.ghosted) {
                p.ghosted = ghosted
                val r = rm.getInstance(p.entity)
                p.own.forEachIndexed { i, own -> rm.setMaterialInstanceAt(r, i, if (ghosted) ghostPaint else own) }
                rm.setCastShadows(r, !ghosted)
                rm.setPriority(r, if (ghosted) 6 else 4)
            }
            val coat = p.coat ?: continue
            val look = state.paints[p.part]
            val coated = look != null && !ghosted
            if (look != null) {
                val rgb = Colors.toLinear(
                    Colors.RgbType.SRGB, (look.rgb shr 16 and 255) / 255f, (look.rgb shr 8 and 255) / 255f, (look.rgb and 255) / 255f, FloatArray(3),
                )
                coat.setParameter("tint", rgb[0], rgb[1], rgb[2])
                coat.setParameter("strength", look.strength)
                coat.setParameter("highlight", if (look.selected) 1f else 0f)
            }
            if (coated != p.coated) {
                p.coated = coated
                if (coated) scene.addEntity(p.coatEntity) else scene.removeEntities(intArrayOf(p.coatEntity))
            }
        }
    }

    private fun aim(orbit: Orbit) {
        val eye = orbit.eye
        val at = orbit.target
        val size = (state.whole?.radius ?: 1f) * 2
        val port = view.viewport
        camera.setProjection(
            Orbit.FOV_DEGREES.toDouble(), port.width.toDouble() / port.height,
            orbit.distance * 0.02, (orbit.distance + size * 4).toDouble(), Camera.Fov.VERTICAL,
        )
        camera.lookAt(eye.x.toDouble(), eye.y.toDouble(), eye.z.toDouble(), at.x.toDouble(), at.y.toDouble(), at.z.toDouble(), 0.0, 1.0, 0.0)
    }

    /**
     * Finds what is under a finger. Looks in rings around it too, because some parts are thinner than a fingertip.
     * Faded covers and coats are see-through, so the engine skips them.
     */
    fun pick(x: Float, y: Float, reach: Float, onResult: (Tapped) -> Unit) {
        if (!ready || swapChain == null) return
        val port = view.viewport
        val spots = buildList {
            add(0f to 0f)
            for (ring in listOf(0.5f, 1f)) for (i in 0 until 8) {
                val a = i * Math.PI.toFloat() / 4
                add(reach * ring * cos(a) to reach * ring * sin(a))
            }
        }
        val found = arrayOfNulls<Piece>(spots.size)
        var waiting = spots.size
        val handler = Handler(Looper.getMainLooper())
        spots.forEachIndexed { i, (dx, dy) ->
            val px = (x + dx).toInt().coerceIn(0, port.width - 1)
            val py = (port.height - 1 - (y + dy).toInt()).coerceIn(0, port.height - 1)
            view.pick(px, py, handler) { result ->
                found[i] = byEntity[result.renderable]
                if (--waiting == 0 && !destroyed) onResult(decide(found))
            }
        }
        changed()
    }

    private fun decide(found: Array<Piece?>): Tapped {
        found[0]?.part?.let { return Tapped.Part(it) }
        found[0]?.cover?.let { return Tapped.Cover(it) }
        val near = found.firstOrNull { it?.part != null }?.part
        return if (near != null) Tapped.Part(near) else Tapped.Nothing
    }

    private fun floorUnder(box: Bounds): Floor {
        val radius = max(box.radius * 2, 0.1f) * 1.8f
        val corners = floatArrayOf(-radius, 0f, -radius, -radius, 0f, radius, radius, 0f, -radius, radius, 0f, radius)
        val vertices = VertexBuffer.Builder().vertexCount(4).bufferCount(2)
            .attribute(VertexBuffer.VertexAttribute.POSITION, 0, VertexBuffer.AttributeType.FLOAT3)
            .attribute(VertexBuffer.VertexAttribute.TANGENTS, 1, VertexBuffer.AttributeType.FLOAT4).build(engine)
        vertices.setBufferAt(engine, 0, ByteBuffer.allocateDirect(48).order(ByteOrder.nativeOrder()).apply { asFloatBuffer().put(corners) })
        // Four times the turn that points a flat surface straight up.
        val up = FloatArray(16) { i -> when (i % 4) { 0 -> -HALF_ROOT; 3 -> HALF_ROOT; else -> 0f } }
        vertices.setBufferAt(engine, 1, ByteBuffer.allocateDirect(64).order(ByteOrder.nativeOrder()).apply { asFloatBuffer().put(up) })
        val indices = IndexBuffer.Builder().indexCount(6).bufferType(IndexBuffer.Builder.IndexType.USHORT).build(engine)
        indices.setBuffer(
            engine,
            ByteBuffer.allocateDirect(12).order(ByteOrder.nativeOrder()).apply { asShortBuffer().put(shortArrayOf(0, 1, 2, 2, 1, 3)) },
        )
        val paint = ground.createInstance()
        paint.setParameter("strength", 0.32f)
        paint.setParameter("radius", radius)
        val entity = EntityManager.get().create()
        RenderableManager.Builder(1).boundingBox(Box(0f, 0f, 0f, radius, 0.001f, radius))
            .material(0, paint).geometry(0, RenderableManager.PrimitiveType.TRIANGLES, vertices, indices)
            .receiveShadows(true).castShadows(false).priority(3).build(engine, entity)
        scene.addEntity(entity)
        return Floor(entity, vertices, indices, paint)
    }

    fun destroy() {
        if (destroyed) return
        destroyed = true
        clock.removeFrameCallback(onFrame)
        window.detach()
        engine.flushAndWait()
        asset?.let {
            if (!ready) resources.asyncCancelLoad()
            scene.removeEntities(it.entities)
            loader.destroyAsset(it)
        }
        floor?.let {
            engine.destroyEntity(it.entity)
            EntityManager.get().destroy(it.entity)
            engine.destroyMaterialInstance(it.paint)
            engine.destroyVertexBuffer(it.vertices)
            engine.destroyIndexBuffer(it.indices)
        }
        pieces.forEach { p -> p.coat?.let(engine::destroyMaterialInstance) }
        engine.destroyMaterialInstance(ghostPaint)
        listOf(coat, ghost, ground).forEach(engine::destroyMaterial)
        materials.destroyMaterials()
        materials.destroy()
        loader.destroy()
        resources.destroy()
        engine.destroyEntity(sun)
        EntityManager.get().destroy(sun)
        engine.destroyIndirectLight(environment)
        environmentBundle.cubemap?.let(engine::destroyTexture)
        engine.destroyView(view)
        engine.destroyColorGrading(grading)
        engine.destroyScene(scene)
        engine.destroyCameraComponent(cameraEntity)
        EntityManager.get().destroy(cameraEntity)
        engine.destroyRenderer(renderer)
        engine.destroy()
    }

    private fun material(name: String): Material {
        val data = direct(surface.context.assets, "viewer/$name.filamat")
        return Material.Builder().payload(data, data.remaining()).build(engine)
    }

    private companion object {
        const val SETTLE_FRAMES = 4
        const val HALF_ROOT = 0.70710678f

        init { Utils.init() }

        fun direct(assets: AssetManager, path: String): ByteBuffer {
            val bytes = assets.open(path).use { it.readBytes() }
            return ByteBuffer.allocateDirect(bytes.size).order(ByteOrder.nativeOrder()).apply { put(bytes); flip() }
        }
    }
}
