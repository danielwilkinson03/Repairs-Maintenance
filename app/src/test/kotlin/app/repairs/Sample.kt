package app.repairs

import app.repairs.core.Action
import app.repairs.core.Appointment
import app.repairs.core.Interval
import app.repairs.core.IntervalUnit
import app.repairs.core.MileageReading
import app.repairs.core.Records
import app.repairs.core.ServiceEntry
import app.repairs.core.TaskSetting
import app.repairs.core.Thing
import java.time.LocalDate
import java.time.LocalTime

/** Made-up records for tests and screenshots. */
object Sample {
    val today: LocalDate = LocalDate.parse("2026-06-15")
    val bike = Thing("bike", "sample_bicycle", "Blue bike", 1)

    private fun done(task: String, daysAgo: Long, action: Action, miles: Int? = null, note: String = "") =
        ServiceEntry("$task-$daysAgo", "bike", task, action, today.minusDays(daysAgo), miles, note, 1)

    private fun every(task: String, count: Int, unit: IntervalUnit, miles: Int? = null) =
        TaskSetting("bike", task, custom = true, every = Interval(count, unit), miles = miles, updatedAt = 1)

    val records = Records(
        things = listOf(bike, Thing("bike2", "sample_bicycle", "The old bicycle at the back of the garage with a very long name", 1)),
        entries = listOf(
            done("replace_tire_front", 20, Action.REPLACE, 2100),
            done("replace_tire_rear", 800, Action.REPLACE, 400, "Bought on sale"),
            done("replace_tire_rear", 120, Action.REPAIR, 1900, "Patched a puncture"),
            done("replace_tire_rear", 1500, Action.REPLACE),
            done("replace_tire_rear", 2200, Action.REPLACE),
            done("service_brake_front", 150, Action.SERVICE),
            done("service_brake_rear", 345, Action.SERVICE),
            done("clean_chain", 25, Action.CLEAN),
            done("replace_chain", 300, Action.REPLACE, 1200),
            done("inspect_saddle", 5, Action.INSPECT),
            done("inspect_light", 10, Action.INSPECT),
        ),
        settings = listOf(
            every("replace_tire_front", 2, IntervalUnit.YEARS, 3000),
            every("replace_tire_rear", 2, IntervalUnit.YEARS, 3000),
            every("service_brake_front", 1, IntervalUnit.YEARS),
            every("service_brake_rear", 1, IntervalUnit.YEARS),
            every("clean_chain", 1, IntervalUnit.MONTHS),
            every("replace_chain", 18, IntervalUnit.MONTHS, 2000),
            every("inspect_saddle", 6, IntervalUnit.MONTHS),
        ),
        appointments = listOf(Appointment("visit", "bike", "service_brake_rear", today.plusDays(4), LocalTime.of(10, 30), updatedAt = 1)),
        mileage = listOf(MileageReading("m", "bike", today.minusDays(2), 2250, 1)),
    )
}
