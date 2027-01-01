package app.repairs.ui

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.asPaddingValues
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import app.repairs.BuildConfig
import app.repairs.core.Catalog
import app.repairs.core.Credit
import app.repairs.core.Source
import app.repairs.core.SyncAddress
import app.repairs.sync.SyncProblem
import app.repairs.sync.SyncState
import java.time.LocalDate

@Composable
private fun Page(title: String, back: () -> Unit, content: LazyListScope.() -> Unit) {
    val safe = WindowInsets.safeDrawing.asPaddingValues()
    LazyColumn(
        contentPadding = PaddingValues(16.dp, safe.calculateTopPadding() + 4.dp, 16.dp, safe.calculateBottomPadding() + 24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                IconButton(back) { Icon(Icons.Back, "Back") }
                Text(title, Modifier.padding(start = 4.dp).semantics { heading() }, style = MaterialTheme.typography.titleLarge)
            }
        }
        content()
    }
}

@Composable
private fun Option(title: String, text: String, onClick: (() -> Unit)? = null) = Column(
    Modifier.fillMaxWidth().then(if (onClick != null) Modifier.clickable(onClick = onClick) else Modifier).padding(16.dp, 14.dp),
    Arrangement.spacedBy(2.dp),
) {
    Text(title, style = MaterialTheme.typography.titleMedium)
    Text(text, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
}

@Composable
fun SettingsScreen(state: AppState, actions: Actions, back: () -> Unit, open: (Place) -> Unit, turnOnReminders: () -> Unit) {
    var confirming by rememberSaveable { mutableStateOf(false) }
    /** Whether the open sign-in form is for erasing. Null when it is closed. */
    var connecting by rememberSaveable { mutableStateOf<Boolean?>(null) }
    var asking by rememberSaveable { mutableStateOf<Ask?>(null) }
    val saveTo = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/json")) { it?.let(actions::export) }
    // Some file apps label a .json file as plain text or unknown, so any file can be picked and is checked when read.
    val openFrom = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { it?.let(actions::restore) }
    Page("Settings", back) {
        item {
            Panel {
                Option(
                    "Notifications",
                    if (state.remindersOn) "On. You'll hear when something is due soon, due, or overdue." else "Off. Tap to turn them on.",
                    turnOnReminders,
                )
            }
        }
        item { SectionTitle("Claude", Modifier.padding(top = 8.dp)) }
        item { Panel { SyncOptions(state.sync, actions, { asking = it }) { connecting = it } } }
        item { SectionTitle("Backup", Modifier.padding(top = 8.dp)) }
        item {
            Text(
                (if (state.sync.on) "Your records are on this phone, with a private copy online." else "New records are saved only on this phone.") +
                    " Save a backup file somewhere safe, so a lost phone doesn't lose your history.",
                style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        item {
            Panel {
                Option(
                    "Save a backup",
                    state.lastBackup?.let { "Last saved ${it.words()}. The file isn't locked, so keep it private." }
                        ?: "Never saved. The file isn't locked, so keep it private.",
                ) { saveTo.launch("repairs-backup-${LocalDate.now()}.json") }
                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                Option("Restore a backup", "Bring records back from a backup file.") { confirming = true }
            }
        }
        item { SectionTitle("About", Modifier.padding(top = 8.dp)) }
        item {
            Panel {
                val links = LocalUriHandler.current
                Option(
                    "Get the newest version",
                    "You have version ${BuildConfig.VERSION_NAME}. Opens the download page. Installing over this app keeps your records, but uninstalling first erases them.",
                ) { runCatching { links.openUri(DOWNLOAD_PAGE) } }
                HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                Option("Sources and licenses", "Where the models, pictures and suggested schedules come from.") { open(Place.Credits) }
            }
        }
    }
    asking?.let { ask ->
        ConfirmDialog(ask.title, ask.text, ask.yes, { asking = null }) {
            asking = null
            when (ask) {
                Ask.FORGET -> actions.forgetOnlineCopy()
                Ask.STOP -> actions.stopSync()
                Ask.ERASE -> actions.eraseOnline()
                Ask.ERASE_ANYWAY -> actions.eraseOnline(anyway = true)
            }
        }
    }
    connecting?.let { toErase ->
        ConnectForm(state.sync, toErase, { connecting = null }) { actions.startSync(it, toErase); connecting = null }
    }
    if (confirming) {
        ConfirmDialog(
            "Restore a backup?",
            "Records in the file are added to what's here, including any you deleted since. Nothing on this phone is removed.",
            "Choose file", { confirming = false },
        ) { confirming = false; openFrom.launch(arrayOf("*/*")) }
    }
}

private const val DOWNLOAD_PAGE = "https://github.com/danielwilkinson03/Repairs-Maintenance/releases/latest"

/** Questions asked before a change to syncing. */
private enum class Ask(val title: String, val text: String, val yes: String) {
    STOP(
        "Turn off syncing?",
        "Claude will still see the online copy as it is now, but nothing new. Erase the online copy instead if you want it gone.",
        "Turn off",
    ),
    FORGET(
        "Use a different connector?",
        "The copy on the old connector stays online, and this app can no longer erase it. If that connector still works, erase the copy first.",
        "Let go of it",
    ),
    ERASE(
        "Erase the online copy?",
        "Claude will no longer see any records, and syncing turns off. Everything on this phone stays. " +
            "For 7 days, someone with access to your Cloudflare account could still bring the copy back.",
        "Erase",
    ),
    ERASE_ANYWAY(
        "Erase without Claude's latest changes?",
        "Anything Claude added since the last sync would be lost for good. Everything on this phone stays, and syncing turns off.",
        "Erase anyway",
    ),
}

@Composable
private fun SyncOptions(sync: SyncState, actions: Actions, ask: (Ask) -> Unit, connect: (toErase: Boolean) -> Unit) {
    val line = @Composable { HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant) }
    if (sync.interrupted) {
        Option("Reconnect syncing", "Updating the app stopped syncing. Enter your connector's address once to carry on. Nothing was lost.") { connect(false) }
        line()
        Option("Erase the online copy", "Claude can still see it as it was when syncing stopped.") { connect(true) }
        return
    }
    if (!sync.on) {
        Option("Sync with Claude", "Off. For people who run their own connector, which takes some technical setup.") { connect(false) }
        if (sync.copyLeft) {
            line()
            Option("Erase the online copy", "Claude can still see it as it was when syncing stopped.") { connect(true) }
            line()
            Option("Use a different connector", sync.address?.let { "Lets go of the one at ${it.removePrefix("https://")}." }
                // Version 0.4 never saved the address.
                ?: "Lets go of the online copy that is still there.") { ask(Ask.FORGET) }
        }
        return
    }
    if (sync.erasing) {
        Option("Finish erasing the online copy", "It hasn't been confirmed as erased yet. The app keeps trying, and uploads nothing. Tap to try now.") {
            if (sync.problem == SyncProblem.SIGNED_OUT) connect(true) else actions.eraseOnline()
        }
        return
    }
    if (sync.problem == SyncProblem.SIGNED_OUT) {
        Option("Sign in again", SyncProblem.SIGNED_OUT.words()) { connect(false) }
    } else {
        val last = sync.lastSynced?.let { "Last synced ${it.words()}." } ?: "Not synced yet."
        Option("Sync now", listOfNotNull(sync.problem?.words(), last).joinToString(" ")) { actions.syncNow() }
    }
    line()
    Option("Turn off syncing", "Keeps the online copy as it is.") { ask(Ask.STOP) }
    line()
    when {
        sync.problem == SyncProblem.SIGNED_OUT ->
            Option("Erase the online copy", "Your records on this phone stay.") { connect(true) }
        sync.eraseHeld ->
            Option("Erase anyway", "Not erased yet, because Claude's latest changes couldn't be fetched first.") { ask(Ask.ERASE_ANYWAY) }
        else -> Option("Erase the online copy", "Your records on this phone stay.") { ask(Ask.ERASE) }
    }
}

/** Asks for the address of this person's own connector, and says what signing in to it will do. */
@Composable
private fun ConnectForm(sync: SyncState, toErase: Boolean, onClose: () -> Unit, onConnect: (String) -> Unit) {
    var typed by rememberSaveable { mutableStateOf(sync.address.orEmpty()) }
    val address = SyncAddress.parse(typed)
    FormDialog(
        if (toErase) "Sign in to erase the online copy?" else "Sync with Claude?", onClose, "Continue",
        enabled = address != null, onSave = { address?.let(onConnect) },
    ) {
        Text(
            if (toErase) {
                "Your browser opens to check it's you. Its page asks about turning on syncing, but nothing is uploaded: the copy is erased and syncing stays off.\n\n" +
                    "Anything Claude added since the last sync would be lost. Everything on this phone stays. " +
                    "For 7 days, someone with access to your Cloudflare account could still bring the copy back."
            } else {
                "This needs a connector that you set up in your own Cloudflare account. The app works fully without it.\n\n" +
                    "All your records go to a private copy there, including notes and people's visits. " +
                    "Claude can read it, add appointments and log finished work, but can't delete anything."
            },
            style = MaterialTheme.typography.bodyLarge,
        )
        if (!toErase && sync.copyAt == null) LinkText("How to set up a connector", SETUP_GUIDE)
        OutlinedTextField(
            typed, { typed = it.take(300) }, Modifier.fillMaxWidth(), label = { Text("Your connector's address") }, singleLine = true,
            // A copy is there. Another address would leave it online with nothing here to erase it.
            readOnly = sync.copyAt != null,
            isError = typed.isNotBlank() && address == null,
            supportingText = { Text(if (typed.isNotBlank() && address == null) "This isn't a full web address yet." else "Your browser opens next to sign in.") },
            keyboardOptions = KeyboardOptions(KeyboardCapitalization.None, autoCorrectEnabled = false, keyboardType = KeyboardType.Uri),
        )
    }
}

private const val SETUP_GUIDE = "https://github.com/danielwilkinson03/Repairs-Maintenance/blob/main/docs/CONNECTOR.md"

/** Parts of the app itself that came from outside. Models list their own in model.json. */
private val appCredits = listOf(
    Credit("Monochrome Studio 02 (lighting around the models)", "Grzegorz Wronkowski, Poly Haven", "CC0", "https://polyhaven.com/a/monochrome_studio_02", "2026-12-30"),
    Credit("Filament 3D engine", "Google", "Apache License 2.0", "https://github.com/google/filament", "2026-12-30"),
    Credit("Material Icons", "Google", "Apache License 2.0", "https://github.com/google/material-design-icons", "2026-12-30"),
    Credit("AndroidX, Jetpack Compose and Kotlin", "Google and JetBrains", "Apache License 2.0", "https://developer.android.com/jetpack", "2026-12-30"),
)

@Composable
fun CreditsScreen(catalog: Catalog, back: () -> Unit, open: (Place) -> Unit) = Page("Sources and licenses", back) {
    item { SectionTitle("The app") }
    item {
        Panel {
            CreditList(appCredits)
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Option("License texts", "The full licenses of the software inside this app.") { open(Place.Licenses) }
        }
    }
    // A replaced model shares everything with the one that took its place.
    items(catalog.templates.filter { it.model.replacedBy == null }, key = { it.id }) { t ->
        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
            SectionTitle(t.model.name, Modifier.padding(top = 8.dp))
            Panel { CreditList(t.model.credits) }
            val sources = t.tasks.filter { it.suggested != null }
            if (sources.isNotEmpty()) {
                Panel {
                    Column(Modifier.padding(16.dp), Arrangement.spacedBy(12.dp)) {
                        sources.forEach { task ->
                            Column {
                                Text(task.name, style = MaterialTheme.typography.titleMedium)
                                SourceLine(task.suggested!!.source)
                            }
                        }
                    }
                }
            }
        }
    }
}

/** Software licenses that must travel with the app, from assets/licenses.txt. */
@Composable
fun LicensesScreen(back: () -> Unit) {
    val context = LocalContext.current
    val paragraphs = remember {
        context.assets.open("licenses.txt").bufferedReader().use { it.readText() }
            .split(Regex("\n\\s*\n")).map { p -> p.lines().joinToString(" ") { it.trim() }.trim() }.filter { it.isNotEmpty() }
    }
    Page("License texts", back) {
        items(paragraphs) { p ->
            if (p.startsWith("## ")) SectionTitle(p.removePrefix("## "), Modifier.padding(top = 12.dp))
            else Text(p, style = MaterialTheme.typography.bodySmall)
        }
    }
}

/** Where to read each license that credits name in short. */
private val licensePages = mapOf(
    "CC BY 4.0" to "https://creativecommons.org/licenses/by/4.0/",
    "CC0" to "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC0 1.0" to "https://creativecommons.org/publicdomain/zero/1.0/",
    "ODC-By 1.0" to "https://opendatacommons.org/licenses/by/1-0/",
    "Apache License 2.0" to "https://www.apache.org/licenses/LICENSE-2.0",
)

@Composable
private fun CreditList(credits: List<Credit>) = Column(Modifier.padding(16.dp), Arrangement.spacedBy(12.dp)) {
    credits.forEach { c ->
        Column {
            LinkText(c.title, c.url)
            val page = licensePages[c.license]
            Text(
                if (page == null) "${c.author} · ${c.license}" else c.author,
                style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            if (page != null) LinkText("License: ${c.license}", page)
        }
    }
}

@Composable
fun SourceLine(source: Source) = Column {
    LinkText("Source: ${source.title}", source.url)
    val checked = runCatching { LocalDate.parse(source.checked).words() }.getOrDefault(source.checked)
    Text("Checked $checked", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
}

@Composable
private fun LinkText(text: String, url: String) {
    val links = LocalUriHandler.current
    if (url.isBlank()) Text(text, style = MaterialTheme.typography.bodyMedium)
    else Text(
        text, Modifier.clickable(onClickLabel = "Open in browser") { runCatching { links.openUri(url) } }.padding(vertical = 3.dp),
        style = MaterialTheme.typography.bodyMedium.copy(textDecoration = TextDecoration.Underline), color = MaterialTheme.colorScheme.primary,
    )
}
