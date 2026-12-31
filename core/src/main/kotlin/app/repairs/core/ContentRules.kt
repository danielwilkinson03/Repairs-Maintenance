package app.repairs.core

import java.io.File
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.time.LocalDate
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.int
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/** Checks a content folder against docs/MODELS.md. Used by tests, so a bad model never reaches the app. */
object ContentRules {
    private const val MAX_TRIANGLES = 200_000
    private const val MAX_BYTES = 20 * 1024 * 1024L
    private const val MAX_MATERIALS = 60
    private const val MAX_TEXTURE = 2048
    private val ID = Regex("[a-z][a-z0-9]*(_[a-z0-9]+)*")
    private val EXTENSIONS = setOf(
        "KHR_materials_clearcoat", "KHR_materials_specular", "KHR_materials_ior", "KHR_materials_sheen",
        "KHR_materials_emissive_strength", "KHR_materials_unlit", "KHR_texture_transform",
    )

    /** Every model folder under [root], in a steady order. */
    fun folders(root: File): List<Pair<Category, File>> = Category.entries.flatMap { c ->
        File(root, c.folder).listFiles { f -> f.isDirectory }.orEmpty().sortedBy { it.name }.map { c to it }
    }

    fun load(category: Category, dir: File): Template =
        Catalog.parse(category, "${category.folder}/${dir.name}", File(dir, "model.json").readText(), File(dir, "upkeep.json").readText())

    fun problems(category: Category, dir: File, today: LocalDate = LocalDate.now()): List<String> {
        val missing = listOf("model.glb", "model.json", "upkeep.json").filterNot { File(dir, it).isFile }
        if (missing.isNotEmpty()) return missing.map { "missing $it" }
        val template = try {
            load(category, dir)
        } catch (e: IllegalArgumentException) {
            return listOf("can't be read: ${e.message}")
        }
        val out = mutableListOf<String>()
        val extra = dir.list().orEmpty().toSet() - setOf("model.glb", "model.json", "upkeep.json")
        if (extra.isNotEmpty()) out += "unexpected files: $extra"
        out += facts(template, dir.name, today)
        out += geometry(template.model, File(dir, "model.glb"))
        return out
    }

    private fun facts(t: Template, folder: String, today: LocalDate) = buildList {
        val m = t.model
        if (m.id != folder) add("id ${m.id} doesn't match its folder $folder")
        (listOf(m.id) + m.parts.map { it.id } + m.covers.map { it.id } + m.views.map { it.id } + t.tasks.map { it.id })
            .filterNot { ID.matches(it) }.forEach { add("id '$it' isn't lower_snake_case") }
        for ((what, ids) in listOf("part" to m.parts.map { it.id }, "cover" to m.covers.map { it.id }, "view" to m.views.map { it.id }, "task" to t.tasks.map { it.id })) {
            ids.groupBy { it }.filter { it.value.size > 1 }.keys.forEach { add("$what id $it is used twice") }
        }
        if (m.tracksMileage && t.category != Category.VEHICLES) add("only vehicles track mileage")
        val covers = m.covers.map { it.id }.toSet()
        m.parts.forEach { p -> (p.hiddenBy - covers).forEach { add("part ${p.id} is hidden by unknown cover $it") } }
        m.parts.filter { p -> p.view != null && m.views.none { it.id == p.view } }.forEach { add("part ${it.id} names unknown view ${it.view}") }
        m.parts.filter { it.onlyIf?.isBlank() == true }.forEach { add("part ${it.id} has an empty onlyIf") }
        m.parts.filter { t.tasksOn(it.id).isEmpty() }.forEach { add("part ${it.id} has no upkeep task") }
        m.views.filter { it.target.size != 3 || it.distance <= 0 }.forEach { add("view ${it.id} needs a 3-number target and a distance") }
        if (m.credits.isEmpty()) add("credits are missing")
        m.credits.filter { it.title.isBlank() || it.author.isBlank() || it.license.isBlank() }.forEach { add("a credit lacks a title, author or license") }
        for (task in t.tasks) {
            if (t.part(task.part) == null) add("task ${task.id} is on unknown part ${task.part}")
            if (task.warnDays != null && task.warnDays !in 1..365) add("task ${task.id} has a bad warnDays")
            val s = task.suggested ?: continue
            if (s.every == null && s.miles == null) add("task ${task.id} suggests nothing")
            if (s.miles != null && (s.miles <= 0 || !m.tracksMileage)) add("task ${task.id} can't use miles")
            if (!s.source.url.startsWith("https://") || s.source.title.isBlank()) add("task ${task.id} needs a source title and https link")
            val checked = runCatching { LocalDate.parse(s.source.checked) }.getOrNull()
            if (checked == null || checked > today.plusDays(1)) add("task ${task.id} has a bad source date")
        }
    }

    private fun geometry(m: ModelSpec, file: File) = buildList {
        if (file.length() > MAX_BYTES) add("model.glb is ${file.length() / 1024 / 1024} MB, over the 20 MB limit")
        val bytes = ByteBuffer.wrap(file.readBytes()).order(ByteOrder.LITTLE_ENDIAN)
        if (bytes.limit() < 20 || bytes.getInt(0) != 0x46546C67 || bytes.getInt(4) != 2) {
            add("model.glb isn't a binary glTF 2.0 file")
            return@buildList
        }
        val jsonSize = bytes.getInt(12)
        val gltf = Json.parseToJsonElement(String(bytes.array(), 20, jsonSize)).jsonObject
        val binStart = 20 + jsonSize + 8
        fun list(o: JsonObject, name: String) = o[name]?.jsonArray?.map { it.jsonObject }.orEmpty()
        fun text(o: JsonObject, name: String) = o[name]?.jsonPrimitive?.content

        val nodes = list(gltf, "nodes")
        val names = nodes.map { text(it, "name").orEmpty() }
        fun check(kind: String, wanted: List<String>) {
            val found = names.filter { it.startsWith("${kind}_") }.map { it.removePrefix("${kind}_") }
            (wanted - found.toSet()).forEach { add("model.glb has no node ${kind}_$it") }
            (found - wanted.toSet()).forEach { add("node ${kind}_$it isn't listed in model.json") }
            found.groupBy { it }.filter { it.value.size > 1 }.keys.forEach { add("node ${kind}_$it appears twice") }
        }
        check("part", m.parts.map { it.id })
        check("cover", m.covers.map { it.id })

        val meshes = list(gltf, "meshes")
        val materials = list(gltf, "materials")
        fun children(i: Int) = nodes[i]["children"]?.jsonArray?.map { it.jsonPrimitive.int }.orEmpty()
        fun visit(i: Int, part: String?, onMesh: (JsonObject, String?) -> Unit) {
            val here = names[i].takeIf { it.startsWith("part_") }
            if (here != null && part != null) add("$here is inside $part")
            val owner = here ?: part
            nodes[i]["mesh"]?.jsonPrimitive?.int?.let { onMesh(meshes[it], owner) }
            children(i).forEach { visit(it, owner, onMesh) }
        }
        val accessors = list(gltf, "accessors")
        var triangles = 0
        val drawn = mutableSetOf<String>()
        val allChildren = nodes.indices.flatMap { children(it) }.toSet()
        nodes.indices.filterNot { it in allChildren }.forEach { root ->
            visit(root, null) { mesh, part ->
                for (p in list(mesh, "primitives")) {
                    val accessor = p["indices"] ?: p.getValue("attributes").jsonObject.getValue("POSITION")
                    triangles += accessors[accessor.jsonPrimitive.int].getValue("count").jsonPrimitive.int / 3
                    if ("targets" in p) add("has morph targets")
                    if (part != null) {
                        drawn += part
                        val mode = p["material"]?.jsonPrimitive?.int?.let { text(materials[it], "alphaMode") }
                        if (mode != null && mode != "OPAQUE") add("$part has a see-through surface")
                    }
                }
            }
        }
        m.parts.map { "part_${it.id}" }.filter { it in names && it !in drawn }.forEach { add("$it has no mesh") }
        if (triangles > MAX_TRIANGLES) add("$triangles triangles, over the $MAX_TRIANGLES limit")
        if (materials.size > MAX_MATERIALS) add("${materials.size} materials, over the $MAX_MATERIALS limit")
        if (list(gltf, "skins").isNotEmpty()) add("has skins")
        val used = gltf["extensionsUsed"]?.jsonArray?.map { it.jsonPrimitive.content }.orEmpty()
        (used - EXTENSIONS).forEach { add("uses unsupported extension $it") }
        list(gltf, "animations").map { text(it, "name").orEmpty() }
            .filterNot { a -> a.startsWith("open_") && m.covers.any { "open_${it.id}" == a } }
            .forEach { add("animation '$it' doesn't match open_<cover id>") }

        val views = list(gltf, "bufferViews")
        for (image in list(gltf, "images")) {
            val view = image["bufferView"]?.jsonPrimitive?.int
            val type = text(image, "mimeType")
            if (view == null) { add("a texture isn't packed inside model.glb"); continue }
            if (type != "image/jpeg" && type != "image/png") { add("a texture is $type, not JPEG or PNG"); continue }
            val at = binStart + (views[view]["byteOffset"]?.jsonPrimitive?.intOrNull ?: 0)
            val (w, h) = if (type == "image/png") pngSize(bytes, at) else jpegSize(bytes, at)
            if (w > MAX_TEXTURE || h > MAX_TEXTURE) add("a texture is $w x $h, over $MAX_TEXTURE")
        }
    }

    private fun pngSize(b: ByteBuffer, at: Int): Pair<Int, Int> =
        Integer.reverseBytes(b.getInt(at + 16)) to Integer.reverseBytes(b.getInt(at + 20))

    private fun jpegSize(b: ByteBuffer, start: Int): Pair<Int, Int> {
        fun u8(i: Int) = b.get(i).toInt() and 0xFF
        fun u16(i: Int) = (u8(i) shl 8) or u8(i + 1)
        var at = start + 2
        while (true) {
            val marker = u8(at + 1)
            if (marker in 0xC0..0xCF && marker != 0xC4 && marker != 0xC8 && marker != 0xCC) return u16(at + 7) to u16(at + 5)
            at += 2 + u16(at + 2)
        }
    }
}
