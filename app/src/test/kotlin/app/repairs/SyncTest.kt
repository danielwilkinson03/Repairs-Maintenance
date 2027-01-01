package app.repairs

import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import app.repairs.core.Action
import app.repairs.core.Appointment
import app.repairs.core.Records
import app.repairs.core.RecordsJson
import app.repairs.data.AppDatabase
import app.repairs.data.RecordsRepository
import app.repairs.sync.OnlineCopy
import app.repairs.sync.SyncProblem
import java.net.HttpURLConnection
import java.net.ServerSocket
import java.net.URL
import java.net.URLDecoder
import java.time.Instant
import java.time.LocalDate
import java.util.concurrent.CopyOnWriteArrayList
import kotlin.concurrent.thread
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/** A phone with its own records. */
private class Phone(val address: String, name: String = "a") {
    val context: Context = ApplicationProvider.getApplicationContext()
    val db = Room.databaseBuilder(context, AppDatabase::class.java, "$name.db").allowMainThreadQueries().build()
    val repo = RecordsRepository(db)
    val catalog = App.loadCatalog(context.assets)
    var now: Instant = Instant.now()
    fun copy() = OnlineCopy(context, { catalog }, { repo }, now = { now })
    var online = copy()
    suspend fun begin(toErase: Boolean = false): Uri {
        var page: Uri? = null
        assertNull(online.beginSignIn(address, toErase) { page = it })
        return page!!
    }
    fun forgetSignIn() { context.getSharedPreferences("sync", 0).edit().clear().commit() }
}

/** Against a stand-in server that can be made to misbehave. */
@RunWith(RobolectricTestRunner::class)
@Config(application = android.app.Application::class)
class SyncTest {
    private class Request(val line: String, val pass: String?, val body: String) {
        val form get() = body.split('&').associate { it.substringBefore('=') to URLDecoder.decode(it.substringAfter('='), "UTF-8") }
    }

    private val requests = CopyOnWriteArrayList<Request>()
    @Volatile private var passes = 0
    @Volatile private var goodPass = ""
    @Volatile private var tokenCode = 200
    @Volatile private var phoneCode = 200
    private val replies = ArrayDeque<Records>()

    private val server = ServerSocket(0).also { socket ->
        thread(isDaemon = true) {
            while (!socket.isClosed) try {
                socket.accept().use { s ->
                    val input = s.getInputStream()
                    fun line() = buildString { while (true) { val c = input.read(); if (c < 0 || c == '\n'.code) break; if (c != '\r'.code) append(c.toChar()) } }
                    val first = line()
                    val headers = generateSequence { line().takeIf { it.isNotEmpty() } }.associate { it.substringBefore(':').lowercase() to it.substringAfter(':').trim() }
                    val body = String(input.readNBytes(headers["content-length"]?.toInt() ?: 0))
                    val request = Request(first.substringBeforeLast(' '), headers["authorization"], body)
                    requests += request
                    val (code, text) = answer(request)
                    val bytes = text.toByteArray()
                    s.getOutputStream().write("HTTP/1.1 $code X\r\nContent-Length: ${bytes.size}\r\nConnection: close\r\n\r\n".toByteArray() + bytes)
                }
            } catch (e: java.io.IOException) { /* closed */ }
        }
    }
    private val address = "http://localhost:${server.localPort}"
    private val phone = Phone(address)

    private fun answer(r: Request): Pair<Int, String> = when (r.line) {
        "POST /register" -> 201 to """{"client_id":"me"}"""
        "POST /token" -> if (tokenCode != 200) tokenCode to """{"error":"invalid_grant"}""" else {
            goodPass = "pass${++passes}"
            200 to """{"access_token":"$goodPass","refresh_token":"refresh$passes","expires_in":3600}"""
        }
        else -> when {
            r.pass != "Bearer $goodPass" -> 401 to ""
            phoneCode != 200 -> phoneCode to "<html>"
            r.line.startsWith("DELETE") -> 200 to "{}"
            else -> 200 to RecordsJson.write(replies.removeFirstOrNull() ?: Records(), "x")
        }
    }

    @After fun close() { server.close(); phone.db.close() }

    private suspend fun signIn(state: String? = null, code: String = "&code=c"): Boolean? {
        val page = phone.begin()
        return phone.online.finishSignIn(Uri.parse("app.repairs://signin?state=${state ?: page.getQueryParameter("state")}$code"))
    }

    @Test fun `nothing is sent before signing in`() = runBlocking {
        phone.repo.addThing("sample_bicycle", "Bike")
        assertNull(phone.online.sync())
        assertFalse(phone.online.state.value.on)
        assertTrue(requests.isEmpty())
    }

    @Test fun `an answer that wasn't asked for, or a refusal, leaves syncing off`() = runBlocking {
        assertNull(phone.online.finishSignIn(Uri.parse("app.repairs://signin?state=x&code=c")))
        assertNull(signIn(state = "someone-elses"))
        assertEquals(false, signIn(code = "&error=access_denied"))
        tokenCode = 400
        assertEquals(false, signIn())
        assertFalse(phone.online.state.value.on)
        assertFalse(phone.online.isReturn(Uri.parse("https://evil.example/signin?code=c")))
        assertTrue(phone.online.isReturn(Uri.parse("app.repairs://signin?code=c")))
    }

    @Test fun `Claude's change is taken in, then the new due dates go back up`() = runBlocking {
        val bike = phone.repo.addThing("sample_bicycle", "Bike")
        assertEquals(true, signIn())
        replies += Records(appointments = listOf(Appointment("visit", bike.id, "replace_grips", LocalDate.now().plusDays(3), updatedAt = 5)))
        assertNull(phone.online.sync())
        assertEquals("visit", phone.repo.everything().appointments.single().id)
        val uploads = requests.filter { it.line == "POST /mcp/phone" }
        assertEquals(2, uploads.size)
        assertTrue("visit" in uploads[1].body)
        assertTrue(phone.online.state.value.lastSynced != null)
        // The sign-in survives closing the app.
        phone.online = phone.copy()
        assertTrue(phone.online.state.value.on)
    }

    @Test fun `an old pass is swapped once, and each new sign-in is kept`() = runBlocking {
        signIn()
        phone.now = phone.now.plusSeconds(3600)
        assertNull(phone.online.sync())
        goodPass = "revoked early"
        assertNull(phone.online.sync())
        assertEquals(listOf("refresh1", "refresh2"), requests.filter { it.line == "POST /token" }.mapNotNull { it.form["refresh_token"] })
    }

    @Test fun `no internet, a broken server and a lost sign-in are told apart, and records stay`() = runBlocking {
        phone.repo.addThing("sample_bicycle", "Bike")
        signIn()
        phoneCode = 500
        assertEquals(SyncProblem.TROUBLE, phone.online.sync())
        phoneCode = 200
        assertNull(phone.online.sync())
        assertNull(phone.online.state.value.problem)
        tokenCode = 503
        goodPass = "gone"
        assertEquals("a passing fault must not sign the phone out", SyncProblem.TROUBLE, phone.online.sync())
        tokenCode = 400
        assertEquals(SyncProblem.SIGNED_OUT, phone.online.sync())
        server.close()
        phone.now = phone.now.minusSeconds(1)
        assertEquals(SyncProblem.OFFLINE, phone.online.sync())
        assertEquals(1, phone.repo.everything().things.size)
        assertTrue(phone.online.state.value.on)
    }

    private fun count(line: String) = requests.count { it.line == line }

    @Test fun `an erase waits for Claude's latest changes, and once started nothing is uploaded again`() = runBlocking {
        signIn()
        phoneCode = 500
        assertEquals(SyncProblem.TROUBLE, phone.online.erase())
        assertTrue(phone.online.state.value.eraseHeld)
        assertEquals(0, count("DELETE /mcp/phone"))
        assertEquals(SyncProblem.TROUBLE, phone.online.erase(anyway = true))
        assertTrue(phone.online.state.value.erasing)
        // Closed and opened again, as after a lost answer. The hourly sync must finish the erase.
        phone.online = phone.copy()
        phoneCode = 200
        val uploads = count("POST /mcp/phone")
        assertNull(phone.online.sync())
        assertEquals(uploads, count("POST /mcp/phone"))
        assertFalse(phone.online.state.value.on)
        assertEquals("DELETE /mcp/phone", requests[requests.size - 2].line)
        assertEquals("refresh1", requests.last().form["token"])
    }

    @Test fun `turning off works without internet`() = runBlocking {
        signIn()
        server.close()
        phone.online.turnOff()
        assertFalse(phone.online.state.value.on)
        assertTrue(phone.online.state.value.copyLeft)
    }

    @Test fun `a copy left behind can be erased later without uploading`() = runBlocking {
        signIn()
        phone.online.turnOff()
        val page = phone.begin(toErase = true)
        assertEquals(true, phone.online.finishSignIn(Uri.parse("app.repairs://signin?state=${page.getQueryParameter("state")}&code=c")))
        assertNull(phone.online.sync())
        assertEquals(0, count("POST /mcp/phone"))
        assertEquals(1, count("DELETE /mcp/phone"))
        assertEquals(false, phone.online.state.value.run { on || copyLeft || erasing })
    }

    @Test fun `an address with no connector is refused, and the last good one is remembered`() = runBlocking {
        val none = ServerSocket(0).run { close(); "http://localhost:$localPort" }
        assertEquals(SyncProblem.OFFLINE, phone.online.beginSignIn(none) { error("must not open") })
        assertEquals(SyncProblem.TROUBLE, phone.online.beginSignIn("$address/elsewhere") { error("must not open") })
        assertNull(phone.online.state.value.address)
        signIn()
        phone.online.turnOff()
        assertEquals(address, phone.online.state.value.address)
        // A copy is still there, so nothing may be erased or uploaded elsewhere until it is let go.
        val asked = requests.size
        for (erase in listOf(true, false)) assertEquals(SyncProblem.TROUBLE, phone.online.beginSignIn("$address/other", erase) { error("must not open") })
        assertEquals(asked, requests.size)
        phone.online.forgetCopy()
        assertNull(phone.online.state.value.copyAt)
        assertNull(phone.online.state.value.address)
    }

    @Test fun `after updating from 0_4 nothing is sent until the address is entered, and records stay`() = runBlocking {
        phone.repo.addThing("sample_bicycle", "Bike")
        signIn()
        // What 0.4 left behind: a sign-in, but no address.
        phone.context.getSharedPreferences("sync", 0).edit().remove("address").commit()
        phone.online = phone.copy()
        val before = requests.size
        assertNull(phone.online.sync())
        assertEquals(before, requests.size)
        assertEquals(false to true, phone.online.state.value.run { on to interrupted })
        // An erase left unfinished by 0.4 must not turn this sign-in into an erase.
        phone.context.getSharedPreferences("sync", 0).edit().putBoolean("erasing", true).commit()
        phone.online = phone.copy()
        assertEquals(true, signIn())
        assertNull(phone.online.sync())
        assertTrue("Bike" in requests.last().body)
        assertEquals(1, phone.repo.everything().things.size)
    }

    @Test fun `too many records has its own words`() = runBlocking {
        signIn()
        phoneCode = 413
        assertEquals(SyncProblem.TOO_BIG, phone.online.sync())
    }
}

/** Against the real Worker running on this computer. Started by connector/test/with-phone-app.mjs, and skipped otherwise. */
@RunWith(RobolectricTestRunner::class)
@Config(application = android.app.Application::class)
class SyncWithWorkerTest {
    private val address = System.getenv("SYNC_TEST_ADDRESS").orEmpty()

    private fun request(url: String, cookies: MutableMap<String, String>, form: String? = null): Pair<String?, String> {
        val link = URL(url).openConnection() as HttpURLConnection
        link.instanceFollowRedirects = false
        link.readTimeout = 20_000
        link.setRequestProperty("Cookie", cookies.entries.joinToString("; ") { "${it.key}=${it.value}" })
        if (form != null) { link.doOutput = true; link.outputStream.use { it.write(form.toByteArray()) } }
        val text = (if (link.responseCode < 400) link.inputStream else link.errorStream).use { String(it.readBytes()) }
        link.headerFields.filterKeys { it.equals("Set-Cookie", true) }.values.flatten().forEach {
            cookies[it.substringBefore('=')] = it.substringAfter('=').substringBefore(';')
        }
        check(link.responseCode < 400) { "${link.responseCode} $text" }
        return link.getHeaderField("Location") to text
    }

    /** What the browser does: Allow, then GitHub, then back. */
    private suspend fun Phone.signIn() {
        val cookies = mutableMapOf<String, String>()
        val page = begin().toString()
        val handle = Regex("name=\"handle\" value=\"([^\"]+)\"").find(request(page, cookies).second)!!.groupValues[1]
        val github = request("$address/authorize", cookies, "handle=${Uri.encode(handle)}&decision=approve").first!!
        val callback = request(github, mutableMapOf()).first!!
        val last = request(request(callback, cookies).first!!, cookies).second
        // The page's link, opened as Android would.
        val link = Regex("href=\"(intent:[^\"]+)\"").find(last)!!.groupValues[1].replace("&#38;", "&")
        val opened = Intent.parseUri(link, Intent.URI_INTENT_SCHEME)
        assertEquals("app.repairs", opened.`package`)
        val back = opened.data!!
        check(online.isReturn(back))
        assertEquals(true, online.finishSignIn(back))
    }

    @Test fun `a real sign-in, two phones, and erasing`() = runBlocking {
        assumeTrue(address.isNotEmpty())
        val one = Phone(address, "one")
        val bike = one.repo.addThing("sample_bicycle", "Bike \"é\" 🚲")
        one.repo.log(bike.id, listOf("replace_grips"), Action.REPLACE, LocalDate.now().minusDays(9), 120, "note")
        one.repo.book(bike.id, "replace_grips", LocalDate.now().plusDays(9), java.time.LocalTime.of(9, 30))
        for (t in one.catalog.templates) one.repo.addThing(t.id, "One of each: ${t.model.name}")
        one.signIn()
        assertNull(one.online.sync())
        // with-phone-app.mjs had Claude build a model before either phone signed in.
        val built = one.repo.live.first()
        val made = built.things.single { it.templateId == built.models.single().id }
        assertEquals("fuel_tank", one.catalog.with(built)[made.templateId]!!.model.parts.first().id)
        one.now = one.now.plusSeconds(4000)
        assertNull("a swapped pass works", one.online.sync())

        val expected = one.repo.everything()
        one.forgetSignIn()
        val two = Phone(address, "two")
        two.signIn()
        assertNull(two.online.sync())
        assertEquals(expected.all().toSet(), two.repo.everything().all().toSet())
        two.repo.deleteThing(bike.id)
        assertNull(two.online.sync())
        assertNull(two.online.erase())

        two.signIn()
        two.db.clearAllTables()
        assertNull(two.online.sync())
        assertEquals("nothing was left online", Records(), two.repo.everything())
    }
}
