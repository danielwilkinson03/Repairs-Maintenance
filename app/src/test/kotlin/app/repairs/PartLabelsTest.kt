package app.repairs

import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import app.repairs.core.Bounds
import app.repairs.core.Orbit
import app.repairs.core.Vec3
import app.repairs.viewer.SelectedPlace
import app.repairs.viewer.outline
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PartLabelsTest {
    private val area = Rect(18f, 260f, 1262f, 1000f)
    private val label = Size(500f, 80f)

    private fun spotBeside(part: Rect, label: Size, area: Rect, gap: Float) = SelectedPlace().beside(part, part.center, label, area, gap)
    private fun inside(r: Rect) = r.left >= area.left && r.top >= area.top && r.right <= area.right && r.bottom <= area.bottom

    @Test fun `the label never covers a small part, wherever it is`() {
        for (x in 0..1200 step 40) for (y in 260..960 step 20) {
            val part = Rect(x.toFloat(), y.toFloat(), x + 80f, y + 40f)
            val spot = spotBeside(part, label, area, 18f)
            assertFalse("$part $spot", spot.overlaps(part))
            assertTrue("$spot", inside(spot))
        }
    }

    @Test fun `above first, below when there is no room above`() {
        assertTrue(spotBeside(Rect(600f, 600f, 700f, 640f), label, area, 18f).bottom <= 600f)
        assertTrue(spotBeside(Rect(600f, 280f, 700f, 320f), label, area, 18f).top >= 320f)
    }

    @Test fun `beside a part as tall as the view`() {
        assertTrue(spotBeside(Rect(700f, 0f, 900f, 1300f), label, area, 18f).right <= 700f)
    }

    @Test fun `on the middle of a part too big to leave room, and always on screen`() {
        assertEquals(Rect(390f, 590f, 890f, 670f), spotBeside(Rect(0f, 0f, 1280f, 1260f), label, area, 18f))
        assertTrue(inside(spotBeside(Rect(-500f, -500f, 3000f, 3000f), label, area, 18f)))
        assertTrue(inside(spotBeside(Rect(0f, 0f, 100f, 100f), Size(1244f, 80f), area, 18f)))
    }

    @Test fun `stays on its side of the part while that still fits`() {
        val place = SelectedPlace()
        fun at(y: Float) = Rect(600f, y, 700f, y + 40f).let { place.beside(it, it.center, label, area, 18f) }
        assertTrue(at(600f).bottom <= 600f)
        assertTrue(at(300f).top >= 340f)
        assertTrue(at(400f).top >= 440f)
        assertTrue(at(950f).bottom <= 950f)
    }

    @Test fun `stays with a part too close to outline`() {
        val spot = SelectedPlace().beside(null, Offset(1000f, 400f), label, area, 18f)
        assertEquals(1000f, spot.center.x, 15f)
        assertEquals(400f, spot.center.y, 1f)
    }

    @Test fun `the outline holds every corner, and is unknown up close`() {
        val part = Bounds(Vec3(-1f, -1f, -1f), Vec3(1f, 1f, 1f))
        val far = outline(part, Orbit(part.center, 20f, 0f, 0f), 1280, 1200)!!
        assertEquals(640f, far.center.x, 1f)
        assertEquals(600f, far.center.y, 1f)
        assertTrue(far.width in 100f..300f)
        assertNull(outline(part, Orbit(part.center, 0.5f, 0f, 0f), 1280, 1200))
    }
}
