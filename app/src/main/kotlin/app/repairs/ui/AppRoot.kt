package app.repairs.ui

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.provider.Settings
import androidx.activity.compose.BackHandler
import androidx.activity.compose.LocalActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.listSaver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import kotlinx.coroutines.flow.Flow

/** The screens. */
sealed interface Place {
    data object Home : Place
    /** [visit] tells apart two trips to the same place, so each starts fresh. */
    data class OneThing(val thingId: String, val partId: String? = null, val visit: Int = 0) : Place
    data object Settings : Place
    data object Credits : Place
    data object Licenses : Place
}

private val PlacesSaver = listSaver<List<Place>, String>(
    save = { places ->
        places.map {
            when (it) {
                Place.Home -> "home"
                Place.Settings -> "settings"
                Place.Credits -> "credits"
                Place.Licenses -> "licenses"
                is Place.OneThing -> "thing/${it.thingId}/${it.partId.orEmpty()}/${it.visit}"
            }
        }
    },
    restore = { saved ->
        saved.map {
            when (it) {
                "home" -> Place.Home
                "settings" -> Place.Settings
                "credits" -> Place.Credits
                "licenses" -> Place.Licenses
                else -> it.split('/').let { (_, thing, part, visit) -> Place.OneThing(thing, part.ifEmpty { null }, visit.toInt()) }
            }
        }
    },
)

@Composable
fun AppRoot(
    state: AppState?,
    actions: Actions,
    messages: Flow<String>,
    goTo: Place.OneThing?,
    onArrived: () -> Unit,
    onPhoneChanged: () -> Unit,
) {
    var places by rememberSaveable(stateSaver = PlacesSaver) { mutableStateOf(listOf<Place>(Place.Home)) }
    var visits by rememberSaveable { mutableIntStateOf(0) }
    fun fresh(place: Place) = if (place is Place.OneThing) place.copy(visit = ++visits) else place
    fun open(place: Place) { places = places + fresh(place) }
    fun back() { if (places.size > 1) places = places.dropLast(1) }
    BackHandler(places.size > 1) { back() }
    LaunchedEffect(goTo) {
        if (goTo != null) { places = listOf(Place.Home, fresh(goTo)); onArrived() }
    }
    val snackbar = remember { SnackbarHostState() }
    LaunchedEffect(messages) { messages.collect { snackbar.showSnackbar(it) } }

    Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        Box {
            if (state != null) {
                val place = places.last()
                val kept = rememberSaveableStateHolder()
                kept.SaveableStateProvider(places.size.toString() + place) {
                    when (place) {
                        Place.Home -> HomeScreen(state, actions, ::open, rememberReminderSwitch(onPhoneChanged))
                        Place.Settings -> SettingsScreen(state, actions, ::back, ::open, rememberReminderSwitch(onPhoneChanged))
                        Place.Credits -> CreditsScreen(state.catalog, ::back, ::open)
                        Place.Licenses -> LicensesScreen(::back)
                        is Place.OneThing -> {
                            val thing = state.records.things.firstOrNull { it.id == place.thingId }
                            val template = thing?.let { state.catalog[it.templateId] }
                            if (thing == null || template == null) LaunchedEffect(place) { back() }
                            else ThingScreen(state, thing, template, place.partId, actions, ::back)
                        }
                    }
                }
            }
            SnackbarHost(snackbar, Modifier.align(Alignment.BottomCenter).navigationBarsPadding())
        }
    }
}

/** Asks for permission to notify, or opens the phone's settings if Android won't ask again. */
@Composable
private fun rememberReminderSwitch(onChanged: () -> Unit): () -> Unit {
    val activity: Activity? = LocalActivity.current
    val ask = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (!granted && activity?.shouldShowRequestPermissionRationale(Manifest.permission.POST_NOTIFICATIONS) == false) {
            openNotificationSettings(activity)
        }
        onChanged()
    }
    return {
        val granted = activity?.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == android.content.pm.PackageManager.PERMISSION_GRANTED
        if (granted) openNotificationSettings(activity) else ask.launch(Manifest.permission.POST_NOTIFICATIONS)
    }
}

private fun openNotificationSettings(activity: Activity) = activity.startActivity(
    Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, activity.packageName),
)
