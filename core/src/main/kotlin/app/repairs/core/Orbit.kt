package app.repairs.core

import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt
import kotlin.math.tan

data class Vec3(val x: Float, val y: Float, val z: Float) {
    operator fun plus(o: Vec3) = Vec3(x + o.x, y + o.y, z + o.z)
    operator fun minus(o: Vec3) = Vec3(x - o.x, y - o.y, z - o.z)
    operator fun times(s: Float) = Vec3(x * s, y * s, z * s)
    infix fun dot(o: Vec3) = x * o.x + y * o.y + z * o.z
    infix fun cross(o: Vec3) = Vec3(y * o.z - z * o.y, z * o.x - x * o.z, x * o.y - y * o.x)
    val length get() = sqrt(this dot this)
    fun normalized() = this * (1f / length.coerceAtLeast(1e-9f))
}

data class Bounds(val min: Vec3, val max: Vec3) {
    val center get() = (min + max) * 0.5f
    val radius get() = (max - min).length * 0.5f
    fun union(o: Bounds) = Bounds(
        Vec3(minOf(min.x, o.min.x), minOf(min.y, o.min.y), minOf(min.z, o.min.z)),
        Vec3(maxOf(max.x, o.max.x), maxOf(max.y, o.max.y), maxOf(max.z, o.max.z)),
    )
    fun corners() = List(8) {
        Vec3(if (it and 1 == 0) min.x else max.x, if (it and 2 == 0) min.y else max.y, if (it and 4 == 0) min.z else max.z)
    }
}

/** A camera that circles a point. Angles in degrees: yaw 0 sees the front, 90 the +X side. */
data class Orbit(val target: Vec3, val distance: Float, val yaw: Float, val pitch: Float) {
    /** Direction from the target to the camera. */
    val outward: Vec3 get() {
        val y = Math.toRadians(yaw.toDouble())
        val p = Math.toRadians(pitch.toDouble())
        return Vec3((sin(y) * cos(p)).toFloat(), sin(p).toFloat(), (cos(y) * cos(p)).toFloat())
    }
    val eye get() = target + outward * distance
    private val right get() = (outward * -1f cross Vec3(0f, 1f, 0f)).normalized()
    private val up get() = right cross (outward * -1f)

    /** Turning stops just below level, unless a view already looks from underneath: then it can go on turning down there. */
    fun turned(dYaw: Float, dPitch: Float) =
        copy(yaw = yaw + dYaw, pitch = (pitch + dPitch).coerceIn(if (pitch < MIN_PITCH) -MAX_PITCH else MIN_PITCH, MAX_PITCH))

    fun zoomed(factor: Float, model: Bounds) =
        copy(distance = (distance / factor).coerceIn(model.radius * 0.15f, model.radius * 8f))

    /** Slides sideways by a finger movement in pixels, staying near the model. */
    fun panned(dx: Float, dy: Float, height: Int, model: Bounds): Orbit {
        val perPixel = 2f * distance * tan(FOV_RADIANS / 2) / height.coerceAtLeast(1)
        val t = target + right * (-dx * perPixel) + up * (dy * perPixel)
        return copy(target = Vec3(
            t.x.coerceIn(model.min.x, model.max.x),
            t.y.coerceIn(model.min.y, model.max.y),
            t.z.coerceIn(model.min.z, model.max.z),
        ))
    }

    /** Where a point lands on a view of this size, in pixels, or null if it is behind the camera. */
    fun project(point: Vec3, width: Int, height: Int): Pair<Float, Float>? {
        val v = point - eye
        val depth = v dot (outward * -1f)
        if (depth <= distance * 0.01f) return null
        val scale = height / 2f / (tan(FOV_RADIANS / 2) * depth)
        return (width / 2f + (v dot right) * scale) to (height / 2f - (v dot up) * scale)
    }

    /** Part way to [end], turning the short way round. */
    fun toward(end: Orbit, t: Float): Orbit {
        var turn = (end.yaw - yaw) % 360f
        if (abs(turn) > 180f) turn -= 360f * (if (turn > 0) 1 else -1)
        return Orbit(
            target + (end.target - target) * t,
            distance + (end.distance - distance) * t,
            yaw + turn * t,
            pitch + (end.pitch - pitch) * t,
        )
    }

    companion object {
        const val FOV_DEGREES = 28f
        private val FOV_RADIANS = Math.toRadians(FOV_DEGREES.toDouble()).toFloat()
        const val MIN_PITCH = -10f
        const val MAX_PITCH = 88f

        /** Backs away until the whole box fits the view, with room for labels. */
        fun framing(box: Bounds, width: Int, height: Int, yaw: Float = 35f, pitch: Float = 18f): Orbit {
            val unit = Orbit(box.center, 1f, yaw, pitch)
            val halfV = tan(FOV_RADIANS / 2)
            val halfH = halfV * width / height.coerceAtLeast(1)
            val need = box.corners().maxOf { c ->
                val v = c - box.center
                val toward = v dot unit.outward
                maxOf(toward + abs(v dot unit.right) / halfH, toward + abs(v dot unit.up) / halfV)
            }
            return unit.copy(distance = maxOf(need * 1.02f, 0.05f))
        }

        /**
         * The side to look at a part from: the side of the model it is on, where its broad face shows,
         * and without turning further than needed. A tire is seen from beside the car, not from behind.
         */
        fun bestYaw(part: Bounds, whole: Bounds, now: Float): Float {
            val size = part.max - part.min
            val broadest = maxOf(size.x, size.z).coerceAtLeast(1e-6f)
            val out = (part.center - whole.center) * (1f / whole.radius.coerceAtLeast(1e-6f))
            return (0 until 24).map { now + it * 15f }.maxBy { yaw ->
                val way = Orbit(part.center, 1f, yaw, 0f).outward
                val face = (abs(way.x) * size.z + abs(way.z) * size.x) / broadest
                val turned = abs(((yaw - now + 540f) % 360f) - 180f) / 180f
                face + 1.5f * (way dot out) - 0.2f * turned
            }
        }

        fun of(view: ViewSpec) = Orbit(Vec3(view.target[0], view.target[1], view.target[2]), view.distance, view.yaw, view.pitch)
    }
}
