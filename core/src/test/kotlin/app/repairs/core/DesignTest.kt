package app.repairs.core

import java.io.File
import java.time.LocalDate
import kotlin.math.round
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.double
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Models Claude builds. The connector's copy of the same sums is tested in connector/test/mesh.test.mjs. */
class DesignTest {
    private val samples = File(System.getProperty("repo.root")!!, "samples/designs")
    private fun text(name: String) = File(samples, "$name.json").readText()
    private fun design(name: String) = Design.parse(text(name))!!

    @Test fun `designs measure the same as in the connector`() {
        for ((name, want) in Json.parseToJsonElement(text("measures")).jsonObject) {
            val got = DesignMesh.measure(design(name))
            fun list(key: String) = want.jsonObject.getValue(key).jsonArray.map { it.jsonPrimitive.double }
            assertEquals(name, want.jsonObject.getValue("triangles").jsonPrimitive.int, got.triangles)
            assertEquals(name, list("low"), got.low.map { round(it * 1000) / 1000 })
            assertEquals(name, list("high"), got.high.map { round(it * 1000) / 1000 })
        }
    }

    @Test fun `the 3D file follows the rules for built-in models`() {
        for (name in listOf("every_kind", "portable_generator")) {
            val d = design(name)
            val t = d.template(name)!!
            val dir = File(kotlin.io.path.createTempDirectory().toFile(), name).apply { mkdirs() }
            File(dir, "model.glb").writeBytes(DesignMesh.glb(d))
            File(dir, "model.json").writeText(Json.encodeToString(ModelSpec.serializer(), t.model))
            File(dir, "upkeep.json").writeText(Json.encodeToString(UpkeepSpec.serializer(), UpkeepSpec(t.tasks)))
            assertEquals(emptyList<String>(), ContentRules.problems(t.category, dir, LocalDate.parse("2027-01-02")))
        }
    }

    private val model = OwnModel("own_1", text("portable_generator"), 1)
    private val thing = Thing("t", "own_1", "Sample generator", 1)
    private val today = LocalDate.parse("2027-01-02")

    @Test fun `a saved model brings its parts, and is not offered for adding`() {
        val records = Records(things = listOf(thing), models = listOf(model))
        val catalog = Catalog(emptyList()).with(records)
        assertEquals(Category.APPLIANCES, catalog["own_1"]!!.category)
        assertEquals(emptyList<Template>(), catalog.offered(Category.APPLIANCES, samples = true))
        val statuses = StatusEngine.evaluateAll(Catalog(emptyList()), records, today)
        assertEquals(catalog["own_1"]!!.tasks.map { it.id }, statuses.map { it.task.id })
    }

    @Test fun `a model that can't be read, or was deleted, is left out`() {
        val bad = listOf(
            model.copy(id = "own_2", design = "{"), model.copy(id = "own_3", design = """{"name":"x","category":"boats","parts":[]}"""),
            model.copy(id = "own_4", deleted = true),
        )
        assertTrue(Catalog(emptyList()).with(Records(models = bad)).templates.isEmpty())
    }

    @Test fun `fields from a newer connector are passed over`() {
        assertNotNull(Design.parse(text("portable_generator").replaceFirst("{", """{"glow":1,""")))
        val odd = design("every_kind").copy(body = listOf(Shape("spiral")))
        assertTrue(DesignMesh.glb(odd).isNotEmpty())
    }

    @Test fun `backups carry models, and older backups still open`() {
        val records = Records(things = listOf(thing), models = listOf(model))
        assertEquals(records, RecordsJson.read(RecordsJson.write(records, "2027-01-02")))
        val old = """{"format":"repairs-maintenance","version":1,"exportedAt":"2026-12-31","records":{"things":[],"entries":[],"settings":[],"appointments":[],"mileage":[]}}"""
        assertEquals(Records(), RecordsJson.read(old))
        assertEquals(listOf(model), Merge.changes(Records(), records).models)
        assertNull(Merge.restore(Records(models = listOf(model.copy(deleted = true, updatedAt = 5))), records, 9).models.single().takeIf { it.deleted })
    }
}
