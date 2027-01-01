package app.repairs.core

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/** The four groups the app covers. Adding or dropping one needs Daniel's OK (docs/PRODUCT.md). */
enum class Category(val folder: String, val title: String, val thing: String) {
    VEHICLES("vehicles", "Vehicles", "vehicle"),
    HOME("home", "Home", "home"),
    APPLIANCES("appliances", "Appliances", "appliance"),
    PEOPLE("people", "People", "person"),
}

@Serializable
enum class Action(val done: String, val button: String) {
    @SerialName("replace") REPLACE("Replaced", "Log replacement"),
    @SerialName("repair") REPAIR("Repaired", "Log repair"),
    @SerialName("service") SERVICE("Serviced", "Log service"),
    @SerialName("inspect") INSPECT("Checked", "Log check"),
    @SerialName("clean") CLEAN("Cleaned", "Log cleaning"),
    @SerialName("visit") VISIT("Visited", "Log visit"),
}

/** Contents of model.json. See docs/MODELS.md. */
@Serializable
data class ModelSpec(
    val id: String,
    val name: String,
    val tracksMileage: Boolean = false,
    val parts: List<PartSpec>,
    val covers: List<CoverSpec> = emptyList(),
    val views: List<ViewSpec> = emptyList(),
    val credits: List<Credit>,
    /** Another model that is offered instead of this one. This one stays readable for anyone who already added it. */
    val replacedBy: String? = null,
    /** What [name] used to be. A saved thing still called one of these was never given a name of its own. */
    val formerNames: List<String> = emptyList(),
) {
    /** The camera view made for a part: the one it names, or one with its own id. */
    fun viewFor(partId: String): ViewSpec? {
        val wanted = parts.firstOrNull { it.id == partId }?.view ?: partId
        return views.firstOrNull { it.id == wanted }
    }
}

@Serializable
data class PartSpec(
    val id: String,
    val name: String,
    val group: String? = null,
    val hiddenBy: List<String> = emptyList(),
    /** The view the camera flies to when the part is selected. */
    val view: String? = null,
    /** Set when only some versions of the thing have this part, such as "All-wheel drive only". Quiet until something is logged. */
    val onlyIf: String? = null,
)

@Serializable
data class CoverSpec(val id: String, val name: String)

@Serializable
data class ViewSpec(
    val id: String,
    val name: String,
    val target: List<Float>,
    val distance: Float,
    val yaw: Float,
    val pitch: Float,
)

@Serializable
data class Credit(
    val title: String,
    val author: String,
    val license: String,
    val url: String = "",
    val retrieved: String = "",
)

/** Contents of upkeep.json. */
@Serializable
data class UpkeepSpec(val tasks: List<TaskSpec>)

@Serializable
data class TaskSpec(
    val id: String,
    val part: String,
    val name: String,
    val action: Action,
    val suggested: Suggested? = null,
    val warnDays: Int? = null,
    val professional: String? = null,
    val batch: String? = null,
)

@Serializable
data class Suggested(val every: Interval? = null, val miles: Int? = null, val source: Source)

@Serializable
data class Source(val title: String, val url: String, val checked: String)

/** One thing the app can show, with everything there is to track on it. */
data class Template(
    val category: Category,
    val model: ModelSpec,
    val tasks: List<TaskSpec>,
    val folder: String,
    val sample: Boolean = false,
    /** Set when Claude built this model for the person using the app. Otherwise the 3D file is in [folder]. */
    val design: Design? = null,
) {
    val id: String get() = model.id

    private val parts = model.parts.associateBy { it.id }
    private val byId = tasks.associateBy { it.id }
    private val byPart = tasks.groupBy { it.part }

    fun part(id: String): PartSpec? = parts[id]
    fun task(id: String): TaskSpec? = byId[id]
    fun tasksOn(partId: String): List<TaskSpec> = byPart[partId].orEmpty()

    /** Other tasks that are usually done at the same time, such as the other three tires. */
    fun batchMates(task: TaskSpec): List<TaskSpec> =
        if (task.batch == null) emptyList() else tasks.filter { it.batch == task.batch && it.id != task.id }
}

class Catalog(val templates: List<Template>) {
    private val byId = templates.associateBy { it.id }
    operator fun get(templateId: String): Template? = byId[templateId]
    fun of(category: Category): List<Template> = templates.filter { it.category == category }

    /** With the models saved in [records] added. */
    fun with(records: Records): Catalog {
        val own = records.models.filter { !it.deleted && it.id !in byId }.mapNotNull { m -> Design.parse(m.design)?.template(m.id) }
        return if (own.isEmpty()) this else Catalog(templates + own)
    }

    /**
     * What can be added. Replaced models and the sample stay readable for anyone who used them, but aren't offered next to real models.
     * A model Claude built already has its thing.
     */
    fun offered(category: Category, samples: Boolean): List<Template> {
        val showSamples = samples || templates.all { it.sample || it.design != null }
        return of(category).filter { it.design == null && it.model.replacedBy == null && (showSamples || !it.sample) }
    }

    companion object {
        // Strict on purpose: a misspelled field in a content file must fail the tests, not vanish.
        private val json = Json

        fun parse(category: Category, folder: String, modelJson: String, upkeepJson: String): Template =
            Template(
                category,
                json.decodeFromString<ModelSpec>(modelJson),
                json.decodeFromString<UpkeepSpec>(upkeepJson).tasks,
                folder,
            )
    }
}
