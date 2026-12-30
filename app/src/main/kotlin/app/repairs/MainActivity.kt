package app.repairs

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import app.repairs.ui.AppRoot
import app.repairs.ui.AppViewModel
import app.repairs.ui.Place
import app.repairs.ui.RepairsTheme

class MainActivity : ComponentActivity() {
    private val model: AppViewModel by viewModels {
        viewModelFactory { initializer { AppViewModel(App.of(this@MainActivity)) } }
    }

    /** Where a tapped notification wants to go. */
    private var goTo by mutableStateOf<Place.OneThing?>(null)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        if (savedInstanceState == null) arrive(intent)
        setContent {
            val state by model.state.collectAsStateWithLifecycle()
            RepairsTheme { AppRoot(state, model, model.messages, goTo, { goTo = null }, model::refresh) }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        arrive(intent)
    }

    /** Goes where a tapped notification points, or finishes a sign-in the browser came back from. */
    private fun arrive(intent: Intent) {
        place(intent)?.let { goTo = it }
        intent.data?.let(model::returnFromSignIn)
    }

    override fun onResume() {
        super.onResume()
        model.refresh()
    }

    companion object {
        private const val SCHEME = "repairs"

        fun open(context: Context, thingId: String, partId: String): Intent =
            Intent(context, MainActivity::class.java)
                .setData(Uri.fromParts(SCHEME, "$thingId/$partId", null))
                .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP)

        private fun place(intent: Intent): Place.OneThing? {
            val (thing, part) = intent.data?.takeIf { it.scheme == SCHEME }?.schemeSpecificPart?.split('/', limit = 2)
                ?.takeIf { it.size == 2 } ?: return null
            return Place.OneThing(thing, part)
        }
    }
}
