package app.repairs.core

import kotlinx.serialization.Serializable
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json

/**
 * A model Claude built through the connector from someone's description or photo: simple solids instead of a 3D file.
 * The connector checks it (connector/src/design.ts) and explains the fields to Claude. [DesignMesh] turns it into a 3D file.
 * Lengths are centimetres, Y up, front facing +Z.
 */
@Serializable
data class Design(
    val name: String,
    val category: String,
    val body: List<Shape> = emptyList(),
    val parts: List<DesignPart>,
    val covers: List<DesignCover> = emptyList(),
) {
    /** What the screens need to know, or null if this names a category the app doesn't have. */
    fun template(id: String): Template? {
        val category = Category.entries.firstOrNull { it.folder == category } ?: return null
        val spec = ModelSpec(
            id, name, tracksMileage = category == Category.VEHICLES,
            parts = parts.map { PartSpec(it.id, it.name, it.group, it.hiddenBy) },
            covers = covers.map { CoverSpec(it.id, it.name) },
            credits = listOf(Credit("$name model", "Made by Claude from your description", "Yours")),
        )
        return Template(category, spec, parts.flatMap { p -> p.tasks.map { it.on(p.id) } }, "own/$id", design = this)
    }

    companion object {
        // A newer connector may send fields this version doesn't know. The saved row keeps them.
        private val json = Json { ignoreUnknownKeys = true }

        fun parse(text: String): Design? = try {
            json.decodeFromString<Design>(text)
        } catch (e: SerializationException) {
            null
        } catch (e: IllegalArgumentException) {
            null
        }
    }
}

@Serializable
data class DesignPart(
    val id: String,
    val name: String,
    val group: String? = null,
    val hiddenBy: List<String> = emptyList(),
    val shapes: List<Shape>,
    val tasks: List<DesignTask>,
)

@Serializable
data class DesignCover(val id: String, val name: String, val shapes: List<Shape>)

@Serializable
data class DesignTask(
    val id: String,
    val name: String,
    val action: Action,
    val suggested: Suggested? = null,
    val warnDays: Int? = null,
    val professional: String? = null,
) {
    fun on(part: String) = TaskSpec(id, part, name, action, suggested, warnDays, professional)
}

/** One solid. Which fields count depends on [kind]; connector/src/design.ts lists them. */
@Serializable
data class Shape(
    val kind: String,
    val at: List<Double> = listOf(0.0, 0.0, 0.0),
    val turn: List<Double> = listOf(0.0, 0.0, 0.0),
    val size: List<Double> = emptyList(),
    val r: Double = 0.0,
    val r2: Double? = null,
    val h: Double = 0.0,
    val round: Double = 0.0,
    val thick: Double = 0.0,
    val depth: Double = 0.0,
    val points: List<List<Double>> = emptyList(),
    val sections: List<Section> = emptyList(),
    val smooth: Boolean = false,
    val closed: Boolean = false,
    val open: Boolean = false,
    val copies: Copies? = null,
    val mirror: String? = null,
    val color: String = "#cccccc",
    val metal: Double = 0.0,
    val rough: Double = 0.5,
    val alpha: Double = 1.0,
)

/** One level of a loft: a width and depth at a height, with corners from square (0) to fully round (1). */
@Serializable
data class Section(val y: Double, val size: List<Double>, val round: Double = 1.0, val x: Double = 0.0, val z: Double = 0.0)

@Serializable
data class Copies(
    val count: Int,
    val move: List<Double> = listOf(0.0, 0.0, 0.0),
    val turn: List<Double> = listOf(0.0, 0.0, 0.0),
    val around: List<Double> = listOf(0.0, 0.0, 0.0),
)
