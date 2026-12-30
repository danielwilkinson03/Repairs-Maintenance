package app.repairs.sync

import android.content.Context
import android.net.Uri
import android.util.Base64
import app.repairs.core.Catalog
import app.repairs.core.RecordsJson
import app.repairs.core.StatusEngine
import app.repairs.core.SyncUpload
import app.repairs.data.RecordsRepository
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest
import java.security.SecureRandom
import java.time.Instant
import java.time.ZoneId
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

enum class SyncProblem { OFFLINE, SIGNED_OUT, TROUBLE }

data class SyncState(
    /** False in a build made without the online copy's address. */
    val available: Boolean = false,
    val on: Boolean = false,
    val lastSynced: Instant? = null,
    val problem: SyncProblem? = null,
)

/**
 * The private online copy that Claude reads (docs/CONNECTOR.md). The phone's own records stay in charge: this sends
 * them, and takes in what Claude added. Nothing is sent until Daniel turns it on and signs in.
 */
class OnlineCopy(
    context: Context,
    private val address: String,
    private val catalog: () -> Catalog,
    private val repository: () -> RecordsRepository,
    private val now: () -> Instant = Instant::now,
) {
    // Holds the sign-in, so it is left out of every backup and phone transfer (data_extraction_rules.xml).
    private val prefs = context.getSharedPreferences("sync", Context.MODE_PRIVATE)
    private val lock = Mutex()
    private val current = MutableStateFlow(read())
    val state: StateFlow<SyncState> = current.asStateFlow()

    private class Failed(val problem: SyncProblem) : Exception(problem.name)
    private class Answer(val code: Int, val text: String)

    /** Prepares a sign-in and returns the page to open in the browser, or null if it can't be reached. */
    suspend fun beginSignIn(): Uri? = lock.withLock {
        try {
            val redirect = "$address$RETURN_PATH"
            val about = buildJsonObject {
                put("client_name", JsonPrimitive("Repairs & Maintenance app"))
                put("redirect_uris", JsonArray(listOf(JsonPrimitive(redirect))))
                put("token_endpoint_auth_method", JsonPrimitive("none"))
                put("grant_types", JsonArray(listOf(JsonPrimitive("authorization_code"), JsonPrimitive("refresh_token"))))
                put("response_types", JsonArray(listOf(JsonPrimitive("code"))))
            }
            val answer = call("POST", "/register", about.toString(), "application/json")
            val client = field(answer.text, "client_id")?.takeIf { answer.code in 200..299 } ?: return null
            val verifier = random()
            val state = random()
            prefs.edit().putString(NEW_CLIENT, client).putString(VERIFIER, verifier).putString(STATE, state).commit()
            Uri.parse("$address/authorize").buildUpon()
                .appendQueryParameter("response_type", "code")
                .appendQueryParameter("client_id", client)
                .appendQueryParameter("redirect_uri", redirect)
                .appendQueryParameter("state", state)
                .appendQueryParameter("code_challenge", base64(MessageDigest.getInstance("SHA-256").digest(verifier.toByteArray())))
                .appendQueryParameter("code_challenge_method", "S256")
                .appendQueryParameter("resource", "$address/mcp")
                .build()
        } catch (e: IOException) {
            null
        }
    }

    fun isReturn(uri: Uri) = address.isNotEmpty() && uri.toString().substringBefore('?') == "$address$RETURN_PATH"

    /** Finishes the sign-in the browser came back from. Null if this isn't the answer to one started here. */
    suspend fun finishSignIn(back: Uri): Boolean? = lock.withLock {
        val expected = prefs.getString(STATE, null)
        val client = prefs.getString(NEW_CLIENT, null)
        val verifier = prefs.getString(VERIFIER, null)
        if (expected == null || client == null || verifier == null || back.getQueryParameter("state") != expected) return null
        prefs.edit().remove(STATE).remove(VERIFIER).remove(NEW_CLIENT).commit()
        val code = back.getQueryParameter("code") ?: return false
        try {
            withContext(NonCancellable) {
                keep(
                    client,
                    token("grant_type" to "authorization_code", "code" to code, "redirect_uri" to "$address$RETURN_PATH", "client_id" to client, "code_verifier" to verifier),
                )
            }
            true
        } catch (e: IOException) {
            false
        } catch (e: Failed) {
            false
        }
    }

    /** Sends this phone's records and takes in Claude's changes. Returns what went wrong, or null. */
    suspend fun sync(): SyncProblem? = lock.withLock { if (current.value.on) attempt(::exchange) else null }

    /** Stops syncing and gives up this phone's sign-in. The online copy stays as it was. */
    suspend fun turnOff() = lock.withLock { withContext(NonCancellable) { forget() } }

    /** Deletes the online copy and turns syncing off. Returns what went wrong, or null once it is gone. */
    suspend fun erase(): SyncProblem? = lock.withLock {
        // Keeps what Claude added since the last sync. If that fails the copy can still be erased.
        attempt(::exchange)
        val problem = attempt { check(signedIn("DELETE", null)) }
        if (problem == null) withContext(NonCancellable) { forget() }
        problem
    }

    private suspend fun exchange() {
        val repo = repository()
        // After taking in a change, the new due dates go back up, or Claude would keep calling them out of date.
        repeat(MAX_ROUNDS) {
            val records = repo.everything()
            val at = now()
            val zone = ZoneId.systemDefault()
            val body = withContext(Dispatchers.Default) {
                SyncUpload.write(records, StatusEngine.evaluateAll(catalog(), records, at.atZone(zone).toLocalDate()), at.toEpochMilli(), zone.id)
            }
            val answer = check(signedIn("POST", body))
            if (repo.merge(withContext(Dispatchers.Default) { RecordsJson.read(answer.text) }) == 0) return
        }
    }

    private suspend fun attempt(work: suspend () -> Unit): SyncProblem? {
        val problem = try {
            work()
            null
        } catch (e: Failed) {
            e.problem
        } catch (e: IOException) {
            SyncProblem.OFFLINE
        } catch (e: RecordsJson.UnreadableBackup) {
            SyncProblem.TROUBLE
        }
        val edit = prefs.edit().putString(PROBLEM, problem?.name)
        if (problem == null) edit.putLong(LAST, now().toEpochMilli())
        edit.apply()
        current.value = read()
        return problem
    }

    private fun check(answer: Answer): Answer =
        if (answer.code in 200..299) answer else throw Failed(if (answer.code == 401) SyncProblem.SIGNED_OUT else SyncProblem.TROUBLE)

    /** Uses the hour-long pass, and swaps it for a new one when it has run out. */
    private suspend fun signedIn(method: String, body: String?): Answer {
        val pass = prefs.getString(ACCESS, null)
        if (pass != null && now().toEpochMilli() < prefs.getLong(EXPIRES, 0)) {
            val answer = call(method, "/mcp/phone", body, "application/json", pass)
            if (answer.code != 401) return answer
        }
        // Must finish once started, because the answer holds the only copy of the next sign-in.
        withContext(NonCancellable) {
            val client = prefs.getString(CLIENT, null) ?: throw Failed(SyncProblem.SIGNED_OUT)
            val refresh = prefs.getString(REFRESH, null) ?: throw Failed(SyncProblem.SIGNED_OUT)
            keep(client, token("grant_type" to "refresh_token", "refresh_token" to refresh, "client_id" to client))
        }
        return call(method, "/mcp/phone", body, "application/json", prefs.getString(ACCESS, null))
    }

    private suspend fun token(vararg form: Pair<String, String>): String {
        val answer = call("POST", "/token", encode(*form), FORM)
        if (answer.code == 400 || answer.code == 401) throw Failed(SyncProblem.SIGNED_OUT)
        return check(answer).text
    }

    private fun keep(client: String, tokens: String) {
        val access = field(tokens, "access_token") ?: throw Failed(SyncProblem.TROUBLE)
        val refresh = field(tokens, "refresh_token") ?: throw Failed(SyncProblem.TROUBLE)
        val seconds = field(tokens, "expires_in")?.toLongOrNull() ?: 0
        prefs.edit().putString(CLIENT, client).putString(ACCESS, access).putString(REFRESH, refresh)
            .putLong(EXPIRES, now().plusSeconds(seconds - EARLY_SECONDS).toEpochMilli()).remove(PROBLEM).commit()
        current.value = read()
    }

    private suspend fun forget() {
        val client = prefs.getString(CLIENT, null)
        val refresh = prefs.getString(REFRESH, null)
        prefs.edit().clear().commit()
        current.value = read()
        if (client == null || refresh == null) return
        try {
            call("POST", "/token", encode("token" to refresh, "client_id" to client), FORM)
        } catch (e: IOException) {
            // This phone has already forgotten it, and unused it runs out by itself.
        }
    }

    private fun read() = SyncState(
        available = address.isNotEmpty(),
        on = address.isNotEmpty() && prefs.contains(REFRESH),
        lastSynced = prefs.getLong(LAST, 0).takeIf { it > 0 }?.let(Instant::ofEpochMilli),
        problem = prefs.getString(PROBLEM, null)?.let(SyncProblem::valueOf),
    )

    private suspend fun call(method: String, path: String, body: String?, type: String, pass: String? = null): Answer = withContext(Dispatchers.IO) {
        val link = URL(address + path).openConnection() as HttpURLConnection
        try {
            link.requestMethod = method
            link.connectTimeout = TIMEOUT_MS
            link.readTimeout = TIMEOUT_MS
            link.instanceFollowRedirects = false
            link.useCaches = false
            if (pass != null) link.setRequestProperty("Authorization", "Bearer $pass")
            if (body != null) {
                val bytes = body.toByteArray()
                link.doOutput = true
                link.setRequestProperty("Content-Type", type)
                link.setFixedLengthStreamingMode(bytes.size)
                link.outputStream.use { it.write(bytes) }
            }
            val code = link.responseCode
            val text = (if (code < 400) link.inputStream else link.errorStream)?.use { String(it.readNBytes(MAX_REPLY_BYTES)) }.orEmpty()
            Answer(code, text)
        } finally {
            link.disconnect()
        }
    }

    private companion object {
        const val RETURN_PATH = "/app/signin"
        const val FORM = "application/x-www-form-urlencoded"
        const val CLIENT = "client"
        const val REFRESH = "refresh"
        const val ACCESS = "access"
        const val EXPIRES = "expires"
        const val LAST = "last"
        const val PROBLEM = "problem"
        const val NEW_CLIENT = "new_client"
        const val VERIFIER = "verifier"
        const val STATE = "state"
        const val MAX_ROUNDS = 3
        const val EARLY_SECONDS = 60L
        const val TIMEOUT_MS = 20_000
        const val MAX_REPLY_BYTES = 10 * 1024 * 1024

        fun base64(bytes: ByteArray): String = Base64.encodeToString(bytes, Base64.URL_SAFE or Base64.NO_PADDING or Base64.NO_WRAP)
        fun random() = base64(ByteArray(32).also(SecureRandom()::nextBytes))
        fun encode(vararg form: Pair<String, String>) = form.joinToString("&") { (k, v) -> "$k=${Uri.encode(v)}" }

        fun field(json: String, name: String): String? = try {
            Json.parseToJsonElement(json).jsonObject[name]?.jsonPrimitive?.contentOrNull
        } catch (e: SerializationException) {
            null
        } catch (e: IllegalArgumentException) {
            null
        }
    }
}
