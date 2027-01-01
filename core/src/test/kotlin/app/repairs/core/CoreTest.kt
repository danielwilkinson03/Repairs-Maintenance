package app.repairs.core

import java.io.File
import java.time.LocalDate
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

private val TODAY: LocalDate = LocalDate.parse("2026-06-15")
private val SOURCE = Source("Made-up test source", "https://example.com", "2026-01-01")
private val CAR = Thing("car", "test", "Test car", 1)

private fun task(
    id: String = "t", every: Interval? = null, miles: Int? = null, action: Action = Action.REPLACE, batch: String? = null,
) = TaskSpec(id, "p", id, action, if (every == null && miles == null) null else Suggested(every, miles, SOURCE), batch = batch)

private fun template(vararg tasks: TaskSpec) =
    Template(Category.VEHICLES, ModelSpec("test", "Test", true, listOf(PartSpec("p", "Part")), credits = emptyList()), tasks.toList(), "")

private fun done(daysAgo: Long, miles: Int? = null, action: Action = Action.REPLACE, id: String = "e$daysAgo", task: String = "t") =
    ServiceEntry(id, "car", task, action, TODAY.minusDays(daysAgo), miles, updatedAt = 1)

private fun reading(daysAgo: Long, miles: Int) = MileageReading("m$daysAgo", "car", TODAY.minusDays(daysAgo), miles, 1)

private fun status(task: TaskSpec, records: Records, today: LocalDate = TODAY) =
    StatusEngine.evaluateAll(Catalog(listOf(template(task))), records.copy(things = listOf(CAR)), today).single()

class StatusTest {
    private val yearly = task(every = Interval(1, IntervalUnit.YEARS))
    private fun yearly(daysAgo: Long) = status(yearly, Records(entries = listOf(done(daysAgo))))

    @Test fun `nothing logged is gray, never green`() {
        val s = status(yearly, Records())
        assertEquals(Level.NO_RECORD, s.level)
        assertNull(s.scale)
        assertEquals(StatusColor.GRAY, StatusColor.rgb(s.scale))
    }

    @Test fun `done but with no schedule is gray and says so`() {
        val s = status(task(), Records(entries = listOf(done(3))))
        assertEquals("No schedule set", s.word)
        assertNull(s.scale)
    }

    @Test fun `a year goes from good to overdue at the right days`() {
        assertEquals("Good", yearly(0).word)
        assertEquals("OK", yearly(200).word)
        assertEquals("OK", yearly(334).word)
        assertEquals("Due soon", yearly(335).word)
        assertEquals("Due soon", yearly(364).word)
        assertEquals("Due today", yearly(365).word)
        assertEquals("Overdue", yearly(366).word)
    }

    @Test fun `the color never moves back toward green as time passes`() {
        for (every in listOf(Interval(3, IntervalUnit.DAYS), Interval(6, IntervalUnit.MONTHS), Interval(10, IntervalUnit.YEARS))) {
            val t = task(every = every)
            val scales = (0..4000L).map { status(t, Records(entries = listOf(done(it)))).scale!! }
            assertEquals(scales.sorted(), scales)
            assertEquals(0.0, scales.first(), 1e-9)
            assertEquals(1.0, scales.last(), 1e-9)
        }
    }

    @Test fun `month ends are handled`() {
        val e = done(0).copy(date = LocalDate.parse("2026-08-31"))
        val s = status(task(every = Interval(6, IntervalUnit.MONTHS)), Records(entries = listOf(e)))
        assertEquals(LocalDate.parse("2027-02-28"), s.dueDate)
    }

    @Test fun `miles win when they run out first, and the reverse`() {
        val t = task(every = Interval(1, IntervalUnit.YEARS), miles = 5000)
        val byMiles = status(t, Records(entries = listOf(done(30, 10_000)), mileage = listOf(reading(0, 15_000))))
        assertEquals("Due now", byMiles.word)
        val byDate = status(t, Records(entries = listOf(done(400, 10_000)), mileage = listOf(reading(0, 10_100))))
        assertEquals("Overdue", byDate.word)
    }

    @Test fun `past driving gives an early warning but never claims it is due`() {
        val t = task(miles = 5000)
        // 50 miles a day, 4,000 used by the last reading 10 days ago: 1,000 left is 20 days, so 10 from now.
        val r = Records(entries = listOf(done(90, 10_000)), mileage = listOf(reading(10, 14_000)))
        assertEquals(TODAY.plusDays(10), status(t, r).estimatedDate)
        assertEquals(Level.SOON, status(t, r).level)
        assertEquals(Level.SOON, status(t, r, TODAY.plusDays(60)).level)
    }

    @Test fun `a missing mileage asks for it instead of guessing`() {
        val s = status(task(miles = 5000), Records(entries = listOf(done(30))))
        assertTrue(s.needsMileage)
        assertEquals("Needs mileage", s.word)
        assertNull(s.scale)
    }

    @Test fun `a repair stays in the history without making a worn part look new`() {
        val s = status(yearly, Records(entries = listOf(done(400), done(10, action = Action.REPAIR))))
        assertEquals("Overdue", s.word)
        assertEquals(2, s.history.size)
    }

    @Test fun `my own schedule replaces the suggestion and its source`() {
        val mine = TaskSetting("car", "t", custom = true, every = Interval(2, IntervalUnit.YEARS), updatedAt = 1)
        val s = status(yearly, Records(entries = listOf(done(400)), settings = listOf(mine)))
        assertEquals("OK", s.word)
        assertNull(s.plan.source)
        assertNotNull(status(yearly, Records()).plan.source)
    }

    @Test fun `a booked visit changes neither the date nor the color`() {
        val r = Records(entries = listOf(done(400)))
        val booked = r.copy(appointments = listOf(Appointment("a", "car", "t", TODAY.plusDays(3), updatedAt = 1)))
        assertEquals(status(yearly, r).scale, status(yearly, booked).scale)
        assertEquals(status(yearly, r).lastDone, status(yearly, booked).lastDone)
        assertNotNull(status(yearly, booked).appointment)
    }

    @Test fun `a part shows its worst task and counts the unknown ones`() {
        val t = template(task("a", Interval(1, IntervalUnit.YEARS)), task("b", Interval(1, IntervalUnit.YEARS)), task("c"))
        val r = Records(listOf(CAR), listOf(done(1, task = "a"), done(500, task = "b", id = "x")))
        val sum = Summary.of(StatusEngine.evaluateAll(Catalog(listOf(t)), r, TODAY))
        assertEquals("Overdue", sum.word)
        assertEquals(1, sum.unknown)
    }

    @Test fun `a part only some versions have stays quiet until something is logged`() {
        val plain = template(task("a", Interval(1, IntervalUnit.YEARS)))
        val t = plain.copy(
            model = plain.model.copy(parts = plain.model.parts + listOf("extra", "extra2").map { PartSpec(it, "Extra", onlyIf = "All-wheel drive only") }),
            tasks = plain.tasks + listOf("x", "y").map { task(it, Interval(1, IntervalUnit.YEARS)).copy(part = "extra") } + task("z", Interval(1, IntervalUnit.YEARS)).copy(part = "extra2"),
        )
        fun all(vararg e: ServiceEntry) = StatusEngine.evaluateAll(Catalog(listOf(t)), Records(listOf(CAR), e.toList()), TODAY)
        val quiet = all(done(1, task = "a"))
        assertEquals(0, Summary.of(quiet).unknown)
        assertEquals(1, Summary.of(quiet).total)
        assertEquals("Optional", Summary.of(quiet.filter { it.task.part == "extra" }).word)
        val used = Summary.of(all(done(1, task = "a"), done(500, task = "x", id = "x")))
        assertEquals("Overdue", used.word)
        assertEquals("its other job and the other part of that kind count too", 2, used.unknown)
        assertEquals(4, used.total)
        val sent = SyncUpload.write(Records(listOf(CAR)), quiet, 0, "UTC")
        assertTrue("Claude is told it may not apply", "Optional: All-wheel drive only" in sent)
    }

    @Test fun `deleted things and entries disappear`() {
        assertEquals(Level.NO_RECORD, status(yearly, Records(entries = listOf(done(1).copy(deleted = true)))).level)
        assertTrue(StatusEngine.evaluateAll(Catalog(listOf(template(yearly))), Records(listOf(CAR.copy(deleted = true))), TODAY).isEmpty())
    }

    @Test fun `scale colors run green, yellow, orange, red`() {
        fun parts(s: Double) = StatusColor.rgb(s).let { Triple(it shr 16 and 255, it shr 8 and 255, it and 255) }
        assertTrue(parts(0.0).let { (r, g, _) -> g > 2 * r })
        assertTrue(parts(0.5).let { (r, g, b) -> r > 200 && g > 150 && b < 60 })
        assertTrue(parts(1.0).let { (r, g, _) -> r > 4 * g })
    }
}

class ReminderTest {
    private val yearly = task(every = Interval(1, IntervalUnit.YEARS))
    private fun at(day: LocalDate, records: Records) = listOf(status(yearly, records, day))
    private val records = Records(entries = listOf(done(0)))

    @Test fun `speaks up once when soon, once when due, then weekly`() {
        val marks = mutableMapOf<String, ReminderMark>()
        val days = (0..400L).filter { d ->
            val day = TODAY.plusDays(d)
            val out = ReminderPolicy.due(at(day, records), marks, day)
            out.forEach { marks[it.status.key] = ReminderPolicy.sent(it, day) }
            out.isNotEmpty()
        }
        assertEquals(listOf(335L, 365, 372, 379, 386, 393, 400), days)
    }

    @Test fun `snooze is quiet for a week, then speaks once more`() {
        val day = TODAY.plusDays(340)
        val s = at(day, records)
        val marks = mutableMapOf(s[0].key to ReminderPolicy.snoozed(s[0], day, 7))
        val days = (0..20L).filter { d ->
            val now = day.plusDays(d)
            val out = ReminderPolicy.due(at(now, records), marks, now)
            out.forEach { marks[it.status.key] = ReminderPolicy.sent(it, now) }
            out.isNotEmpty()
        }
        assertEquals(listOf(7L), days)
    }

    @Test fun `new work clears old marks`() {
        val old = at(TODAY.plusDays(365), records)
        val mark = ReminderPolicy.sent(ReminderPolicy.due(old, emptyMap(), TODAY.plusDays(365)).single(), TODAY.plusDays(365))
        val again = done(0).copy(id = "new", date = TODAY.plusDays(365))
        val later = TODAY.plusDays(730)
        val s = at(later, Records(entries = records.entries + again))
        assertEquals(1, ReminderPolicy.due(s, mapOf(mark.key to mark), later).size)
    }

    @Test fun `a booked visit is quiet until it passes, then asks`() {
        val day = TODAY.plusDays(370)
        val r = records.copy(appointments = listOf(Appointment("a", "car", "t", day.plusDays(2), updatedAt = 1)))
        assertTrue(ReminderPolicy.due(at(day, r), emptyMap(), day).isEmpty())
        val after = day.plusDays(3)
        assertEquals(ReminderStage.CONFIRM, ReminderPolicy.due(at(after, r), emptyMap(), after).single().stage)
    }

    @Test fun `a longer schedule warns again when it comes round`() {
        fun plan(years: Int) = records.copy(settings = listOf(TaskSetting("car", "t", true, Interval(years, IntervalUnit.YEARS), updatedAt = 1)))
        val first = TODAY.plusDays(340)
        val mark = ReminderPolicy.sent(ReminderPolicy.due(at(first, plan(1)), emptyMap(), first).single(), first)
        val later = TODAY.plusDays(705)
        assertEquals(ReminderStage.SOON, ReminderPolicy.due(at(later, plan(2)), mapOf(mark.key to mark), later).single().stage)
    }

    @Test fun `going quiet wipes the mark, so a cancelled visit warns again`() {
        val day = TODAY.plusDays(340)
        val mark = ReminderPolicy.sent(ReminderPolicy.due(at(day, records), emptyMap(), day).single(), day)
        val booked = records.copy(appointments = listOf(Appointment("a", "car", "t", day.plusDays(2), updatedAt = 1)))
        val wiped = ReminderPolicy.outdated(at(day, booked), mapOf(mark.key to mark)).single()
        assertEquals(1, ReminderPolicy.due(at(day, records), mapOf(wiped.key to wiped), day).size)
        assertTrue(ReminderPolicy.outdated(at(day, records), mapOf(mark.key to mark)).isEmpty())
    }

    @Test fun `turned off means silent`() {
        val off = records.copy(settings = listOf(TaskSetting("car", "t", remind = false, updatedAt = 1)))
        assertTrue(ReminderPolicy.due(at(TODAY.plusDays(500), off), emptyMap(), TODAY.plusDays(500)).isEmpty())
    }
}

class SaveFormatTest {
    private val full = Records(
        listOf(CAR.copy(name = "Näme with \"quotes\" 🚲")),
        listOf(done(1, 100).copy(note = "line one\nline two")),
        listOf(TaskSetting("car", "t", true, Interval(3, IntervalUnit.WEEKS), 500, 9, false, 5)),
        listOf(Appointment("a", "car", "t", TODAY, java.time.LocalTime.of(9, 30), AppointmentStatus.CANCELLED, "ref", 6, true)),
        listOf(reading(4, 12)),
    )

    @Test fun `a backup reads back exactly`() = assertEquals(full, RecordsJson.read(RecordsJson.write(full, "2026-06-15")))

    @Test fun `bad files are refused with plain words`() {
        val good = RecordsJson.write(full, "x")
        val bad = listOf("", "hello", "[]", "{}", "null", good.dropLast(20), good.replace("\"2026-06-14\"", "\"2026-99-99\""), good.replace("\"count\": 3", "\"count\": 0"))
        for (text in bad) assertThrows(RecordsJson.UnreadableBackup::class.java) { RecordsJson.read(text) }
        val newer = assertThrows(RecordsJson.UnreadableBackup::class.java) { RecordsJson.read(good.replace("\"version\": 1", "\"version\": 2")) }
        assertTrue(newer.message!!.contains("newer version"))
    }

    @Test fun `version 1 files from the first release still open`() {
        val text = javaClass.getResource("/backup-v1.json")!!.readText()
        val r = RecordsJson.read(text)
        assertEquals("Sample car", r.things.single().name)
        assertEquals(LocalDate.parse("2026-03-01"), r.entries.single().date)
        assertEquals(Interval(6, IntervalUnit.MONTHS), r.settings.single().every)
    }

    @Test fun `newest change wins, whichever side merges`() {
        val a = Records(things = listOf(CAR.copy(name = "A", updatedAt = 5)))
        val b = Records(things = listOf(CAR.copy(name = "B", updatedAt = 9)))
        assertEquals("B", Merge.changes(a, b).things.single().name)
        assertTrue(Merge.changes(b, a).things.isEmpty())
        val tie = Records(things = listOf(CAR.copy(name = "C", updatedAt = 9)))
        assertEquals(1, Merge.changes(b, tie).things.size + Merge.changes(tie, b).things.size)
    }

    @Test fun `restoring brings back deleted rows and removes nothing`() {
        val backup = Records(listOf(CAR), listOf(done(1)))
        val mine = Records(listOf(CAR.copy(updatedAt = 50, deleted = true)), listOf(done(2).copy(updatedAt = 60)))
        val r = Merge.restore(mine, backup, 100)
        assertFalse(r.things.single().deleted)
        assertEquals(100, r.things.single().updatedAt)
        assertEquals(listOf("e1"), r.entries.map { it.id })
    }
}

class SyncAddressTest {
    @Test fun `an address is taken however it was pasted, and nothing else is`() {
        for (typed in listOf("https://upkeep.example.com", " HTTPS://Upkeep.example.com/ ", "upkeep.example.com", "https://upkeep.example.com/mcp"))
            assertEquals("https://upkeep.example.com", SyncAddress.parse(typed))
        for (typed in listOf("", "upkeep", "http://upkeep.example.com", "https://a.com@evil.com", "a.com/x?y", "a b.com", "10.0.0.1", "https://-a.com"))
            assertNull(typed, SyncAddress.parse(typed))
    }
}

class OrbitTest {
    private val box = Bounds(Vec3(-1f, 0f, -2f), Vec3(1f, 1.5f, 2f))

    @Test fun `turning a view from underneath keeps it underneath`() {
        val start = Orbit(Vec3(0f, 0f, 0f), 2f, 0f, 20f)
        assertEquals(-47f, start.copy(pitch = -48f).turned(5f, 1f).pitch, 0.01f)
        assertEquals(-10f, start.turned(0f, -90f).pitch, 0.01f)
    }

    @Test fun `framing keeps every corner on screen from every side`() {
        for (yaw in 0..350 step 10) for (pitch in listOf(-10f, 20f, 85f)) for ((w, h) in listOf(1280 to 1200, 600 to 1400)) {
            val o = Orbit.framing(box, w, h, yaw.toFloat(), pitch)
            for (c in box.corners()) {
                val (x, y) = o.project(c, w, h)!!
                assertTrue("$yaw $pitch $x $y", x in 0f..w.toFloat() && y in 0f..h.toFloat())
            }
        }
    }

    @Test fun `yaw 90 looks at the plus X side`() {
        val o = Orbit(Vec3(0f, 0f, 0f), 5f, 90f, 0f)
        assertEquals(5f, o.eye.x, 1e-4f)
        // Seen from +X with Y up, the front (+Z) is on the left.
        assertTrue(o.project(Vec3(0f, 0f, 1f), 100, 100)!!.first < 50)
    }

    @Test fun `a part is seen from its own side, broad face on`() {
        val car = Bounds(Vec3(-0.9f, 0f, -2.3f), Vec3(0.9f, 1.5f, 2.3f))
        fun way(part: Bounds, now: Float) = Orbit(part.center, 1f, Orbit.bestYaw(part, car, now), 0f).outward
        for (now in listOf(35f, -120f, 400f)) {
            val tire = Bounds(Vec3(0.7f, 0f, -1.7f), Vec3(0.9f, 0.65f, -1.05f))
            assertTrue(way(tire, now).x > 0.6f)
            val grille = Bounds(Vec3(-0.5f, 0.4f, 2.2f), Vec3(0.5f, 0.7f, 2.3f))
            assertTrue(way(grille, now).z > 0.8f)
        }
    }

    @Test fun `turns the short way`() = assertEquals(-10f, Orbit(box.min, 1f, 10f, 0f).toward(Orbit(box.min, 1f, 330f, 0f), 0.5f).yaw, 1e-3f)
}

class ContentTest {
    private val root = File(System.getProperty("repo.root"))

    @Test fun `every model folder follows the rules`() {
        val folders = ContentRules.folders(File(root, "content")) + ContentRules.folders(File(root, "samples"))
        assertTrue(folders.isNotEmpty())
        val problems = folders.flatMap { (c, dir) -> ContentRules.problems(c, dir).map { "${dir.path}: $it" } }
        assertEquals("", problems.joinToString("\n"))
        val ids = folders.map { it.second.name }
        assertEquals("two models share an id", ids.distinct(), ids)
        val stray = File(root, "content").listFiles { f -> f.isDirectory }.orEmpty().map { it.name } - Category.entries.map { it.folder }.toSet()
        assertEquals(emptyList<String>(), stray)
    }

    @Test fun `a replaced model still opens with the same upkeep, but only the new one is offered`() {
        val catalog = Catalog(ContentRules.folders(File(root, "content")).map { (c, dir) -> ContentRules.load(c, dir) })
        val replaced = catalog.templates.filter { it.model.replacedBy != null }
        assertEquals(setOf("adult_woman_2", "adult_man_2"), replaced.map { it.id }.toSet())
        for (old in replaced) {
            val new = checkNotNull(catalog[old.model.replacedBy!!])
            assertNull(new.model.replacedBy)
            assertEquals(new.category, old.category)
            assertEquals(new.model.parts, old.model.parts)
            assertEquals(new.model.credits, old.model.credits)
            assertEquals(new.tasks, old.tasks)
        }
        for (samples in listOf(true, false)) {
            assertEquals(setOf("adult_woman_1", "adult_man_1"), catalog.offered(Category.PEOPLE, samples).map { it.id }.toSet())
        }
    }

    @Test fun `the checker catches mistakes`() {
        val dir = File(root, "samples/vehicles/sample_bicycle")
        val tmp = File(kotlin.io.path.createTempDirectory().toFile(), "sample_bicycle").apply { mkdirs() }
        fun check(edit: () -> Unit): String {
            dir.copyRecursively(tmp, overwrite = true)
            edit()
            return ContentRules.problems(Category.VEHICLES, tmp).joinToString()
        }
        fun swap(file: String, a: String, b: String) = File(tmp, file).run { require(a in readText()); writeText(readText().replaceFirst(a, b)) }
        assertEquals("", check {})
        assertTrue("no node part_seat" in check { swap("model.json", "\"id\": \"saddle\"", "\"id\": \"seat\"") })
        assertTrue("unknown cover" in check { swap("model.json", "[\"box_lid\"]", "[\"nope\"]") })
        assertTrue("unknown view" in check { swap("model.json", "\"name\": \"Saddle\"", "\"name\": \"Saddle\", \"view\": \"nope\"") })
        assertTrue("https" in check {
            swap("upkeep.json", "\"action\": \"replace\" }", "\"action\": \"replace\", \"suggested\": {\"miles\": 5, \"source\": {\"title\": \"\", \"url\": \"\", \"checked\": \"2026-01-01\"}} }")
        })
        assertTrue("can't be read" in check { swap("upkeep.json", "\"action\"", "\"acton\"") })
        assertTrue("isn't a binary" in check { File(tmp, "model.glb").writeText("not a model, just some text") })
    }
}
