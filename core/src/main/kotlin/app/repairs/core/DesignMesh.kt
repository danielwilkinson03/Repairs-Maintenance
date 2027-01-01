package app.repairs.core

import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.roundToLong
import kotlin.math.sin
import kotlin.math.sqrt
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

/**
 * Turns a [Design] into a model.glb that follows docs/MODELS.md.
 * The connector draws Claude's preview with the same sums in connector/src/mesh.ts. Change both together;
 * samples/designs/ holds a design and its measurements that both are tested against.
 */
object DesignMesh {
    private const val QUARTER = 12 // steps in a quarter turn
    private const val BEVEL = 4
    private const val CURVE = 8 // steps between two points of a smoothed line
    private const val CREASE = 0.766 // cos 40 degrees: sharper edges than this stay sharp

    private class V(val x: Double, val y: Double, val z: Double) {
        operator fun plus(o: V) = V(x + o.x, y + o.y, z + o.z)
        operator fun minus(o: V) = V(x - o.x, y - o.y, z - o.z)
        operator fun times(k: Double) = V(x * k, y * k, z * k)
        fun dot(o: V) = x * o.x + y * o.y + z * o.z
        fun cross(o: V) = V(y * o.z - z * o.y, z * o.x - x * o.z, x * o.y - y * o.x)
        fun length() = sqrt(dot(this))
        fun unit(): V { val l = length(); return if (l < 1e-12) V(0.0, 1.0, 0.0) else this * (1 / l) }
        /** Turned about X, then Y, then Z. */
        fun turned(d: List<Double>): V {
            val (a, b, c) = d.map { it * PI / 180 }
            val p = V(x, y * cos(a) - z * sin(a), y * sin(a) + z * cos(a))
            val q = V(p.x * cos(b) + p.z * sin(b), p.y, -p.x * sin(b) + p.z * cos(b))
            return V(q.x * cos(c) - q.y * sin(c), q.x * sin(c) + q.y * cos(c), q.z)
        }
    }

    private fun List<Double>.v() = V(this[0], this[1], this[2])

    private class Tri(val a: V, val b: V, val c: V)
    private class Solid(val tris: List<Tri>, val paint: Paint)
    private data class Paint(val color: String, val metal: Double, val rough: Double, val alpha: Double, val open: Boolean)

    /** Bottom-to-top loops of equally many points, joined into a skin and closed at the ends. */
    private fun skin(rings: List<List<V>>, loop: Boolean = false, caps: Boolean = true, flat: Boolean = false): List<Tri> = buildList {
        val n = rings[0].size
        fun join(a: List<V>, b: List<V>) {
            for (i in 0 until n) {
                val j = (i + 1) % n
                add(Tri(a[i], a[j], b[j]))
                add(Tri(a[i], b[j], b[i]))
            }
        }
        for (k in 0 until rings.size - 1) join(rings[k], rings[k + 1])
        if (loop) join(rings.last(), rings[0])
        else if (caps) {
            fun cap(ring: List<V>, up: Boolean) {
                val corners = if (flat) ears(ring) else {
                    val mid = ring.reduce(V::plus) * (1.0 / n)
                    (0 until n).map { Triple(mid, ring[it], ring[(it + 1) % n]) }
                }
                corners.forEach { (a, b, c) -> add(if (up) Tri(a, b, c) else Tri(a, c, b)) }
            }
            cap(rings[0], false)
            cap(rings.last(), true)
        }
    }

    private fun area(p: List<V>) = p.indices.sumOf { val q = p[(it + 1) % p.size]; p[it].x * q.y - q.x * p[it].y } / 2

    /** Cuts a flat outline, which may bend inward, into triangles that run the same way round as the outline. */
    private fun ears(p: List<V>): List<Triple<V, V, V>> = buildList {
        val way = if (area(p) >= 0) 1 else -1
        fun side(a: V, b: V, c: V) = way * ((b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x))
        val left = p.indices.toMutableList()
        while (left.size > 3) {
            val n = left.size
            val ear = (0 until n).firstOrNull { k ->
                val (a, b, c) = listOf(p[left[(k + n - 1) % n]], p[left[k]], p[left[(k + 1) % n]])
                side(a, b, c) > 1e-12 && left.none { i ->
                    val q = p[i]
                    q !== a && q !== b && q !== c && side(a, b, q) >= 0 && side(b, c, q) >= 0 && side(c, a, q) >= 0
                }
            } ?: 0
            add(Triple(p[left[(ear + n - 1) % n]], p[left[ear]], p[left[(ear + 1) % n]]))
            left.removeAt(ear)
        }
        add(Triple(p[left[0]], p[left[1]], p[left[2]]))
    }

    /** A rounded rectangle lying flat, [rx] and [rz] being the corner's reach along each side. */
    private fun loop(y: Double, w: Double, d: Double, rx: Double, rz: Double, x: Double, z: Double, steps: Int) = buildList {
        for (q in 0..3) for (i in 0..steps) {
            val a = (q + i.toDouble() / steps) * PI / 2
            val sx = if (q == 0 || q == 3) 1 else -1
            val sz = if (q < 2) 1 else -1
            add(V(x + sx * (w / 2 - rx) + rx * cos(a), y, z + sz * (d / 2 - rz) + rz * sin(a)))
        }
    }

    private fun turnedLoop(r: Double, y: Double) = List(QUARTER * 4) { val a = it * PI / 2 / QUARTER; V(r * cos(a), y, r * sin(a)) }

    /** A curve through every point. */
    private fun curve(p: List<V>, closed: Boolean): List<V> = buildList {
        val n = p.size
        fun at(i: Int) = if (closed) p[(i + n) % n] else p[i.coerceIn(0, n - 1)]
        for (i in 0 until if (closed) n else n - 1) for (s in 0 until CURVE) {
            val t = s.toDouble() / CURVE
            val (a, b, c, d) = listOf(at(i - 1), at(i), at(i + 1), at(i + 2))
            add((b * 2.0 + (c - a) * t + (a * 2.0 - b * 5.0 + c * 4.0 - d) * (t * t) + (b * 3.0 - a - c * 3.0 + d) * (t * t * t)) * 0.5)
        }
        if (!closed) add(p.last())
    }

    private fun smoothed(rings: List<List<V>>): List<List<V>> {
        val lines = rings[0].indices.map { i -> curve(rings.map { it[i] }, false) }
        return lines[0].indices.map { k -> lines.map { it[k] } }
    }

    private fun tube(s: Shape): List<Tri> {
        val given = s.points.map { it.v() }
        val path = if (s.smooth) curve(given, s.closed) else given
        val n = path.size
        fun way(i: Int): V {
            val a = if (s.closed) path[(i + n - 1) % n] else path[max(0, i - 1)]
            val b = if (s.closed) path[(i + 1) % n] else path[min(n - 1, i + 1)]
            return ((path[i] - a).let { if (it.length() < 1e-9) it else it.unit() } + (b - path[i]).let { if (it.length() < 1e-9) it else it.unit() }).unit()
        }
        val first = way(0)
        var side = first.cross(if (abs(first.y) < 0.9) V(0.0, 1.0, 0.0) else V(1.0, 0.0, 0.0)).unit()
        fun carry(t: V) { side = (side - t * side.dot(t)).unit() }
        // Carried once round a loop, the direction can come back turned. That is spread over the whole way round.
        var twist = 0.0
        if (s.closed) {
            carry(first)
            val start = side
            for (i in 1..n) carry(way(i % n))
            twist = atan2(side.dot(first.cross(start)), side.dot(start)) / n
            side = start
        }
        val rings = path.indices.map { i ->
            val t = way(i)
            carry(t)
            val up = t.cross(side)
            val r = if (s.r2 == null || n < 2) s.r else s.r + (s.r2 - s.r) * i / (n - 1)
            List(QUARTER * 2) { k -> val a = k * PI / QUARTER - twist * i; path[i] + side * (r * cos(a)) + up * (r * sin(a)) }
        }
        return skin(rings, loop = s.closed, caps = !s.open)
    }

    private fun plate(s: Shape): List<Tri> {
        val line = s.points.map { V(it[0], it[1], 0.0) }.let { if (s.smooth) curve(it, true) else it }
        val n = line.size
        val way = if (area(line) >= 0) 1.0 else -1.0
        /** The outline pulled in by [d]. */
        fun inset(d: Double, z: Double) = List(n) { i ->
            val a = (line[i] - line[(i + n - 1) % n]).unit()
            val b = (line[(i + 1) % n] - line[i]).unit()
            val inward = V(-a.y - b.y, a.x + b.x, 0.0)
            val k = max(0.5, 1 + a.dot(b))
            line[i] + inward * (way * d / k) + V(0.0, 0.0, z)
        }
        // A narrow outline has no room for a wide bevel: its edges would cross and run backward.
        fun fits(d: Double) = inset(d, 0.0).let { p -> (0 until n).all { i -> val j = (i + 1) % n; (line[j] - line[i]).dot(p[j] - p[i]) >= 0 } }
        var r = min(s.round, s.depth / 2)
        for (k in 1..8) if (r > 0 && !fits(r)) r = if (k < 8) r / 2 else 0.0
        val rings = if (r <= 0) listOf(inset(0.0, -s.depth / 2), inset(0.0, s.depth / 2)) else buildList {
            for (i in 0..BEVEL) { val a = i * PI / 2 / BEVEL; add(inset(r * (1 - sin(a)), -s.depth / 2 + r * (1 - cos(a)))) }
            for (i in 0..BEVEL) { val a = i * PI / 2 / BEVEL; add(inset(r * (1 - cos(a)), s.depth / 2 - r * (1 - sin(a)))) }
        }
        return skin(rings, flat = true)
    }

    private fun solid(s: Shape): List<Tri> = when (s.kind) {
        "box" -> {
            val (w, h, d) = s.size
            val r = min(s.round, minOf(w, h, d) / 2)
            val rings = (if (r <= 0) listOf(-90, 90) else (0..BEVEL).map { -90 + it * 90 / BEVEL } + (0..BEVEL).map { it * 90 / BEVEL })
            skin(rings.mapIndexed { i, deg ->
                val a = deg * PI / 180
                val reach = r * cos(a)
                loop((if (i < rings.size / 2) -1 else 1) * (h / 2 - r) + r * sin(a), w - 2 * (r - reach), d - 2 * (r - reach), reach, reach, 0.0, 0.0, if (r <= 0) 1 else BEVEL)
            })
        }
        "cylinder" -> {
            val top = s.r2 ?: s.r
            val r = min(s.round, min(s.h / 2, max(s.r, top)))
            fun edge(radius: Double, end: Int): List<List<V>> {
                val b = min(r, radius)
                if (b <= 0) return listOf(turnedLoop(radius, end * s.h / 2))
                return (0..BEVEL).map { i ->
                    val a = (if (end < 0) i else BEVEL - i) * PI / 2 / BEVEL
                    turnedLoop(radius - b * (1 - sin(a)), end * (s.h / 2 - b * (1 - cos(a))))
                }
            }
            skin(edge(s.r, -1) + edge(top, 1), caps = !s.open)
        }
        "ball" -> {
            val (w, h, d) = s.size
            skin((0..QUARTER * 2).map { i ->
                val a = (i.toDouble() / QUARTER - 1) * PI / 2
                turnedLoop(1.0, 0.0).map { V(it.x * cos(a) * w / 2, sin(a) * h / 2, it.z * cos(a) * d / 2) }
            })
        }
        "ring" -> skin(List(QUARTER * 2) { val a = it * PI / QUARTER; turnedLoop(s.r + s.thick * cos(a), s.thick * sin(a)) }, loop = true)
        "lathe" -> {
            val line = s.points.map { V(it[0], it[1], 0.0) }.let { if (s.smooth) curve(it, s.closed) else it }
            skin(line.map { turnedLoop(max(0.0, it.x), it.y) }, loop = s.closed, caps = !s.open)
        }
        "loft" -> {
            val rings = s.sections.map { c ->
                loop(c.y, c.size[0], c.size[1], c.round * c.size[0] / 2, c.round * c.size[1] / 2, c.x, c.z, QUARTER)
            }
            skin(if (s.smooth) smoothed(rings) else rings, caps = !s.open)
        }
        "plate" -> plate(s)
        "tube" -> tube(s)
        else -> emptyList() // From a newer connector.
    }

    private fun volume(t: List<Tri>): Double {
        val o = t[0].a
        return t.sumOf { (it.a - o).dot((it.b - o).cross(it.c - o)) }
    }

    private fun place(s: Shape): List<Solid> {
        val paint = Paint(s.color.lowercase(), s.metal, s.rough, s.alpha, s.open)
        val one = solid(s)
        if (one.isEmpty()) return emptyList()
        val at = s.at.v()
        val copies = s.copies ?: Copies(1)
        val moves = (0 until copies.count).map { k ->
            { p: V ->
                val around = copies.around.v()
                (p.turned(s.turn) + at - around).turned(copies.turn.map { it * k }) + around + copies.move.v() * k.toDouble()
            }
        }
        val flip: (V) -> V = { p -> V(if (s.mirror == "x") -p.x else p.x, if (s.mirror == "y") -p.y else p.y, if (s.mirror == "z") -p.z else p.z) }
        val all = if (s.mirror == null) moves else moves + moves.map { m -> { p: V -> flip(m(p)) } }
        return all.map { move ->
            val moved = one.map { Tri(move(it.a), move(it.b), move(it.c)) }
                .filter { (it.b - it.a).cross(it.c - it.a).length() > 1e-9 }
            // Whichever way the corners ran, the outside ends up outside.
            Solid(if (moved.isNotEmpty() && volume(moved) < 0) moved.map { Tri(it.a, it.c, it.b) } else moved, paint)
        }.filter { it.tris.isNotEmpty() }
    }

    /** Numbers that the connector's copy of this code must match. */
    data class Measure(val triangles: Int, val low: List<Double>, val high: List<Double>)

    fun measure(d: Design): Measure {
        val t = nodes(d).flatMap { it.second }.flatMap { it.tris }
        val (low, high) = bounds(t)
        return Measure(t.size, listOf(low.x, low.y, low.z), listOf(high.x, high.y, high.z))
    }

    private fun bounds(t: List<Tri>): Pair<V, V> {
        val p = t.flatMap { listOf(it.a, it.b, it.c) }
        return V(p.minOf { it.x }, p.minOf { it.y }, p.minOf { it.z }) to V(p.maxOf { it.x }, p.maxOf { it.y }, p.maxOf { it.z })
    }

    private fun nodes(d: Design): List<Pair<String, List<Solid>>> =
        (listOf("body_main" to d.body) + d.parts.map { "part_${it.id}" to it.shapes } + d.covers.map { "cover_${it.id}" to it.shapes })
            .map { (name, shapes) -> name to shapes.flatMap(::place) }

    /** Corner normals: smooth across gentle bends, sharp at edges. */
    private fun normals(t: List<Tri>): List<Array<V>> {
        fun key(p: V) = Triple((p.x * 1e4).roundToLong(), (p.y * 1e4).roundToLong(), (p.z * 1e4).roundToLong())
        val faces = t.map { (it.b - it.a).cross(it.c - it.a) }
        val units = faces.map { it.unit() }
        val at = HashMap<Triple<Long, Long, Long>, MutableList<Int>>()
        t.forEachIndexed { i, f -> for (p in listOf(f.a, f.b, f.c)) at.getOrPut(key(p)) { mutableListOf() }.add(i) }
        return t.mapIndexed { i, f ->
            Array(3) { c ->
                var sum = V(0.0, 0.0, 0.0)
                for (o in at.getValue(key(listOf(f.a, f.b, f.c)[c]))) if (units[o].dot(units[i]) > CREASE) sum += faces[o]
                sum.unit()
            }
        }
    }

    private fun linear(hex: String): List<Double> = listOf(1, 3, 5).map {
        val v = hex.substring(it, it + 2).toInt(16) / 255.0
        if (v <= 0.04045) v / 12.92 else ((v + 0.055) / 1.055).pow(2.4)
    }

    /** The whole model as a binary glTF file, standing on the ground and centred. Throws if there is nothing to draw. */
    fun glb(d: Design): ByteArray {
        val nodes = nodes(d).filter { it.second.isNotEmpty() }
        require(nodes.isNotEmpty()) { "Nothing to draw" }
        val (low, high) = bounds(nodes.flatMap { it.second }.flatMap { it.tris })
        val shift = V(-(low.x + high.x) / 2, -low.y, -(low.z + high.z) / 2)

        val bin = ByteArrayOutputStream()
        val views = mutableListOf<JsonElement>()
        val accessors = mutableListOf<JsonElement>()
        val paints = nodes.flatMap { it.second }.map { it.paint }.distinct()
        fun nums(v: List<Number>) = JsonArray(v.map { JsonPrimitive(it) })

        fun store(bytes: ByteBuffer, count: Int, type: String, component: Int, target: Int, range: Pair<V, V>? = null): Int {
            views += buildJsonObject { put("buffer", 0); put("byteOffset", bin.size()); put("byteLength", bytes.capacity()); put("target", target) }
            bin.write(bytes.array())
            accessors += buildJsonObject {
                put("bufferView", views.size - 1); put("componentType", component); put("count", count); put("type", type)
                range?.let { (lo, hi) ->
                    put("min", nums(listOf(lo.x.toFloat(), lo.y.toFloat(), lo.z.toFloat())))
                    put("max", nums(listOf(hi.x.toFloat(), hi.y.toFloat(), hi.z.toFloat())))
                }
            }
            return accessors.size - 1
        }

        fun piece(solids: List<Solid>): JsonObject {
            val seen = HashMap<List<Float>, Int>()
            val corners = mutableListOf<List<Float>>()
            val order = mutableListOf<Int>()
            for (s in solids) {
                val tris = s.tris.map { Tri((it.a + shift) * 0.01, (it.b + shift) * 0.01, (it.c + shift) * 0.01) }
                // Smoothed per solid, so two that touch keep the line between them.
                normals(s.tris).forEachIndexed { i, n ->
                    listOf(tris[i].a, tris[i].b, tris[i].c).forEachIndexed { c, p ->
                        val corner = listOf(p.x, p.y, p.z, n[c].x, n[c].y, n[c].z).map { it.toFloat() }
                        order += seen.getOrPut(corner) { corners += corner; corners.size - 1 }
                    }
                }
            }
            fun floats(from: Int) = ByteBuffer.allocate(corners.size * 12).order(ByteOrder.LITTLE_ENDIAN)
                .apply { corners.forEach { c -> for (k in from..from + 2) putFloat(c[k]) } }
            fun edge(pick: (Float, Float) -> Float) = (0..2).map { k -> corners.map { it[k] }.reduce(pick).toDouble() }.v()
            val index = ByteBuffer.allocate(order.size * 4).order(ByteOrder.LITTLE_ENDIAN).apply { order.forEach { putInt(it) } }
            return buildJsonObject {
                put("attributes", buildJsonObject {
                    put("POSITION", store(floats(0), corners.size, "VEC3", 5126, 34962, edge(::minOf) to edge(::maxOf)))
                    put("NORMAL", store(floats(3), corners.size, "VEC3", 5126, 34962))
                })
                put("indices", store(index, order.size, "SCALAR", 5125, 34963))
                put("material", paints.indexOf(solids[0].paint))
            }
        }

        val meshes = nodes.map { (_, solids) ->
            buildJsonObject { put("primitives", JsonArray(solids.groupBy { it.paint }.values.map(::piece))) }
        }
        val top = buildJsonObject {
            put("asset", buildJsonObject { put("version", "2.0") })
            put("scene", 0)
            put("scenes", JsonArray(listOf(buildJsonObject { put("nodes", nums(nodes.indices.toList())) })))
            put("nodes", JsonArray(nodes.mapIndexed { i, n -> buildJsonObject { put("name", n.first); put("mesh", i) } }))
            put("meshes", JsonArray(meshes))
            put("materials", JsonArray(paints.map { p ->
                buildJsonObject {
                    put("pbrMetallicRoughness", buildJsonObject {
                        put("baseColorFactor", nums(linear(p.color) + p.alpha)); put("metallicFactor", p.metal); put("roughnessFactor", p.rough)
                    })
                    if (p.alpha < 1) put("alphaMode", "BLEND")
                    if (p.open) put("doubleSided", true)
                }
            }))
            put("accessors", JsonArray(accessors))
            put("bufferViews", JsonArray(views))
            put("buffers", JsonArray(listOf(buildJsonObject { put("byteLength", bin.size()) })))
        }
        val text = top.toString().toByteArray().let { it + ByteArray((4 - it.size % 4) % 4) { 32 } }
        return ByteBuffer.allocate(28 + text.size + bin.size()).order(ByteOrder.LITTLE_ENDIAN).apply {
            putInt(0x46546C67); putInt(2); putInt(capacity())
            putInt(text.size); putInt(0x4E4F534A); put(text)
            putInt(bin.size()); putInt(0x004E4942); put(bin.toByteArray())
        }.array()
    }
}
