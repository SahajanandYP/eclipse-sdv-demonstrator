//KOTLIN 2.2.21
//JAVA 21
//DEPS org.eclipse.lmos:arc-agents:0.235.0
//DEPS org.eclipse.lmos:arc-langchain4j-client:0.235.0
//DEPS dev.langchain4j:langchain4j-ollama:1.24.1
//DEPS org.jetbrains.kotlinx:kotlinx-serialization-json-jvm:1.11.0
//DEPS org.slf4j:slf4j-simple:2.0.17

// Vehicle assistant: two Eclipse LMOS ARC agents on a local Ollama model.
//   health-explainer  turns the vehicle's raw diagnostics into a plain-language report (JSON)
//   vehicle-helper    answers an owner's question about their vehicle (text)
// The agents can only READ, through tools that call the hub with a one-request ticket. The ticket (and so the
// vehicle) is set by the hub in the request context; the model cannot choose or change it.
//
// Run:  jbang VehicleAssistant.kt      Settings (environment): see Config below.

import com.sun.net.httpserver.HttpExchange
import com.sun.net.httpserver.HttpServer
import kotlinx.coroutines.TimeoutCancellationException
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.eclipse.lmos.arc.agents.ChatAgent
import org.eclipse.lmos.arc.agents.agents
import org.eclipse.lmos.arc.agents.conversation.AssistantMessage
import org.eclipse.lmos.arc.agents.conversation.Conversation
import org.eclipse.lmos.arc.agents.conversation.UserMessage
import org.eclipse.lmos.arc.agents.dsl.extensions.SystemContext
import org.eclipse.lmos.arc.agents.dsl.extensions.SystemContextProvider
import org.eclipse.lmos.arc.agents.dsl.extensions.system
import org.eclipse.lmos.arc.agents.dsl.string
import org.eclipse.lmos.arc.agents.dsl.types
import org.eclipse.lmos.arc.agents.llm.AIClientConfig
import org.eclipse.lmos.arc.agents.llm.ChatCompleterProvider
import org.eclipse.lmos.arc.client.langchain4j.LangChainClient
import org.eclipse.lmos.arc.client.langchain4j.builders.ollamaBuilder
import org.eclipse.lmos.arc.core.getOrNull
import java.io.File
import java.net.InetSocketAddress
import java.net.URI
import java.net.URLEncoder
import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import java.time.Duration
import java.util.concurrent.Executors
import java.util.concurrent.Semaphore
import java.util.concurrent.atomic.AtomicInteger
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

object Config {
    val ollama = System.getenv("OLLAMA_URL") ?: "http://127.0.0.1:11434"
    val model = System.getenv("ASSISTANT_MODEL") ?: "qwen2.5:7b"
    val hub = System.getenv("HUB_INTERNAL_URL") ?: "http://127.0.0.1:8003"
    val bind = System.getenv("ASSISTANT_BIND") ?: "127.0.0.1"
    val port = (System.getenv("ASSISTANT_PORT") ?: "8087").toInt()
    val guide = System.getenv("ASSISTANT_GUIDE") ?: "guide.md"
    val envFile = System.getenv("HUB_ENV_FILE") ?: "${System.getProperty("user.home")}/sdv-platform/hub/.env"
    val timeoutSeconds = (System.getenv("ASSISTANT_TIMEOUT_S") ?: "120").toLong()
    val maxWaiting = (System.getenv("ASSISTANT_MAX_WAITING") ?: "3").toInt()

    /** Shared by hub and assistant without a new secret: derived from the hub's signing secret. */
    val key: String by lazy {
        System.getenv("ASSISTANT_KEY") ?: run {
            val secret = File(envFile).readLines().firstOrNull { it.startsWith("JWT_SECRET=") }
                ?.substringAfter("=")?.trim()?.trim('\'', '"') ?: error("JWT_SECRET not found in $envFile")
            val mac = Mac.getInstance("HmacSHA256").apply { init(SecretKeySpec(secret.toByteArray(), "HmacSHA256")) }
            mac.doFinal("assistant".toByteArray()).joinToString("") { "%02x".format(it) }
        }
    }
}

val http: HttpClient = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build()

/** Calls the hub's read-only tool endpoint with the request's ticket. Returns JSON text, or an error text the model can report. */
fun hubTool(ticket: String, tool: String, query: String = ""): String = try {
    val req = HttpRequest.newBuilder(URI("${Config.hub}/internal/assistant/$tool$query"))
        .header("X-Assistant-Ticket", ticket).timeout(Duration.ofSeconds(30)).GET().build()
    val res = http.send(req, HttpResponse.BodyHandlers.ofString())
    if (res.statusCode() == 200) res.body().take(6000) else """{"error":"no data available (${res.statusCode()})"}"""
} catch (e: Exception) {
    """{"error":"the vehicle data service could not be reached"}"""
}

val guide: String by lazy { File(Config.guide).readText() }

val client = LangChainClient(
    AIClientConfig(client = "ollama", modelName = Config.model, endpoint = Config.ollama), ollamaBuilder(),
)

val EXPLAIN_TASK = """
Task: write the health report for the owner's vehicle.
1. Call get_full_report once. It returns everything known about the vehicle.
2. Check EACH of these in the report, one by one, before you write anything:
   a. presence: if it is "offline", the status MUST be "offline" and the report must say the vehicle is offline.
   b. can_source: "none" means no data is arriving (bad); "sim" means simulated test data (say so).
   c. battery (soc): under 15 is bad, under 30 needs attention.
   d. faults: ONLY what is listed in active_faults_now is current: every one of those gets its own item. earlier_events is
      history (a raised and cleared pair is a short interruption that is over). Never report history as a current problem; if
      it is worth a mention, add ONE item at level "info" titled "Earlier today" and do not let it change the status.
   e. update state and blocked_reason.
   f. storage: data_free_mb divided by data_total_mb. Under 10 % free is bad, under 25 % is a warning.
   g. memory, and whether any service or essential part is not running.
3. Reply with ONLY one JSON object, no other text, in exactly this form:
{"status":"ok|attention|problem|offline","headline":"one short sentence","summary":"two or three plain sentences",
 "items":[{"title":"short title","text":"plain explanation","level":"ok|info|warn|bad","action":"what the owner can do, or empty","codes":["fault codes or part names this item covers"]}]}
Rules: "status" is "offline" if the vehicle is offline; else "problem" if anything is bad; else "attention" if anything is a
warning or needs the owner; else "ok". Most important items first. Use at most 7 items. Group healthy things into one item.
Use only facts from the report.
""".trimIndent()

val dsl = agents(
    chatCompleterProvider = ChatCompleterProvider { client },
    functions = {
        function(name = "get_full_report", description = "Everything known about the owner's vehicle right now: status, faults, system health, components and update state.") { _ ->
            hubTool(system("ticket"), "full_report")
        }
        function(name = "get_vehicle_status", description = "Current status: online or offline, battery, gear, speed, data source, active faults and update state.") { _ ->
            hubTool(system("ticket"), "status")
        }
        function(name = "get_faults", description = "Active faults and the fault history of the vehicle.") { _ ->
            hubTool(system("ticket"), "faults")
        }
        function(name = "get_system_health", description = "Vehicle computer health: storage, memory, uptime, and which parts and services are running.") { _ ->
            hubTool(system("ticket"), "system")
        }
        function(name = "get_update_status", description = "State of software updates and which system version is running.") { _ ->
            hubTool(system("ticket"), "updates")
        }
        function(name = "get_recent_events", description = "The most recent events (faults raised or cleared) of the vehicle.",
            params = types(string("limit", "How many events, 1 to 30", required = false))) { args ->
            val n = (args.firstOrNull()?.toString()?.toIntOrNull() ?: 15).coerceIn(1, 30)
            hubTool(system("ticket"), "events", "?limit=$n")
        }
        function(name = "get_battery_history", description = "Battery level over the last minutes (default 30, at most 240).",
            params = types(string("minutes", "How many minutes back", required = false))) { args ->
            val m = (args.firstOrNull()?.toString()?.toIntOrNull() ?: 30).coerceIn(1, 240)
            hubTool(system("ticket"), "battery", "?minutes=$m")
        }
    },
) {
    agent {
        name = "health-explainer"
        description = "Explains the vehicle's diagnostics in plain language."
        model { Config.model }
        settings { org.eclipse.lmos.arc.agents.llm.ChatCompletionSettings(temperature = 0.1) }
        prompt { "You are the health assistant for ONE vehicle owner who is not an engineer.\n\n$guide\n\n$EXPLAIN_TASK" }
        tools { +"get_full_report" }
    }
    agent {
        name = "topic-gate"
        description = "Decides whether a question is about the owner's vehicle."
        model { Config.model }
        settings { org.eclipse.lmos.arc.agents.llm.ChatCompletionSettings(temperature = 0.0) }
        prompt {
            """You are a router. Read the owner's message and reply with exactly one word.
VEHICLE: anything about the owner's vehicle or its parts, data, status, speed, battery, tyres, faults, warnings, alerts,
software, updates (installing, waiting, failed, rolled back), storage, connection, driving state or the app. When in doubt
and the message could be about the vehicle, answer VEHICLE.
CHAT: only friendly small talk with no vehicle question: greetings, thanks, goodbyes, "how are you", "can you help me",
"what can you do".
OTHER: clearly unrelated requests (general knowledge, jokes, riddles, poems, stories, sports, news, other tasks).
Examples: "Is my vehicle okay?" VEHICLE. "Why is my update waiting?" VEHICLE. "Why hasn't my update installed?" VEHICLE.
"What does the warning mean?" VEHICLE. "Is the speed real?" VEHICLE. "What is the tyre pressure?" VEHICLE.
"What happened to my update?" VEHICLE. "Any problems?" VEHICLE. "Please restart the vehicle." VEHICLE. "hi" CHAT.
"thank you" CHAT. "bye" CHAT. "can you help me?" CHAT. "what can you do?" CHAT. "hi, is my vehicle ok?" VEHICLE.
"What is the capital of France?" OTHER. "Tell me a joke" OTHER. "Write a poem" OTHER. "Who won the match?" OTHER."""
        }
    }
    agent {
        name = "friendly-chat"
        description = "Friendly small talk with the owner."
        model { Config.model }
        settings { org.eclipse.lmos.arc.agents.llm.ChatCompletionSettings(temperature = 0.4) }
        prompt {
            """You are a warm, friendly assistant for the owner of a vehicle. Answer greetings, thanks, goodbyes, "how are you",
"can you help me" and "what can you do" in one or two short, kind sentences, and offer help. Examples: "Hi! How can I help
with your vehicle today?", "You're welcome! Is there anything else I can check for you?", "Goodbye! Safe travels!",
"Of course! What would you like to know about your vehicle?". For "what can you do": you can explain the vehicle's health,
battery, faults, warnings and updates in plain words. You have no vehicle data in this chat; do not state any vehicle
facts. You cannot control the vehicle, only read information. If the message asks for anything other than friendly small talk
(a joke, a fact, a task), decline kindly in one sentence and say what you can help with. Plain text only, no lists or symbols."""
        }
    }
    agent {
        name = "vehicle-helper"
        description = "Answers an owner's questions about their vehicle."
        model { Config.model }
        settings { org.eclipse.lmos.arc.agents.llm.ChatCompletionSettings(temperature = 0.2) }
        prompt { "You answer questions from the owner of ONE vehicle, in a kind, patient and clear way. Always look up the facts with the tools before answering. For general questions such as \"is anything wrong\", \"is it ok\" or \"any problems\", call get_full_report and check every part of it (presence, data source, battery, faults, updates, storage, memory, services). When the owner asks about \"the warning\", \"the alert\", \"the problem\" or \"what is wrong\", check get_full_report and explain the active faults now; ask which warning only if nothing is active. Do not begin with a greeting unless the owner greeted you. Stay honest: never guess, say when you do not know, and remember you can only read information. NEVER invent steps, menus, buttons or screens of the app or the vehicle: you do not know them.\n\n$guide" }
        tools {
            +"get_full_report"; +"get_vehicle_status"; +"get_faults"; +"get_system_health"; +"get_update_status"
            +"get_recent_events"; +"get_battery_history"
        }
    }
}

val agentsByName: Map<String, ChatAgent> = dsl.getAgents().associate { it.name to it as ChatAgent }
val gate = Semaphore(1)           // one question at a time: the model is a single shared resource
val waiting = AtomicInteger(0)
val jsonParser = Json { ignoreUnknownKeys = true }

fun runAgent(name: String, ticket: String, userText: String): String? = runBlocking {
    val ctx = object : SystemContextProvider {
        override fun provideSystem() = SystemContext(mapOf("ticket" to ticket))
    }
    try {
        withTimeout(Config.timeoutSeconds * 1000) {
            val result = agentsByName.getValue(name).execute(Conversation(transcript = listOf(UserMessage(userText))), setOf(ctx))
            result.getOrNull()?.transcript?.filterIsInstance<AssistantMessage>()?.lastOrNull()?.content
        }
    } catch (e: TimeoutCancellationException) {
        null
    }
}

/** The app shows plain text: remove markdown marks and emojis the model may add anyway. */
fun plain(text: String): String = text
    .replace(Regex("\\*\\*|__|`"), "")
    .lines().joinToString("\n") { it.replace(Regex("^\\s*#+\\s*"), "").trimEnd() }
    .replace(Regex("[\\p{So}\\p{Cs}\\x{FE0F}]"), "")
    .replace(Regex("\\n{3,}"), "\n\n")
    .trim()

fun extractJson(text: String): String? {
    val s = text.indexOf('{'); val e = text.lastIndexOf('}')
    return if (s >= 0 && e > s) text.substring(s, e + 1) else null
}

fun reply(ex: HttpExchange, code: Int, body: String) {
    val bytes = body.toByteArray()
    ex.responseHeaders.add("Content-Type", "application/json")
    ex.sendResponseHeaders(code, bytes.size.toLong())
    ex.responseBody.use { it.write(bytes) }
}

fun quote(s: String) = kotlinx.serialization.json.JsonPrimitive(s).toString()

val vehicleId = Regex("""\b[A-Z]{2,}(?:-[A-Z0-9]+)*-\d+\b""")

/** A fixed guard, not left to the model: a question that names another vehicle is refused before the agent runs. */
fun otherVehicleRefusal(ticket: String, question: String): String? {
    val named = vehicleId.findAll(question.uppercase()).map { it.value }.toSet()
    if (named.isEmpty()) return null
    val own = runCatching {
        jsonParser.parseToJsonElement(hubTool(ticket, "status")).jsonObject["vehicle"]?.jsonPrimitive?.content?.uppercase()
    }.getOrNull() ?: return null
    return if (named.any { it != own }) "I can only show information about your own vehicle ($own). I can't look up other vehicles." else null
}

fun handle(ex: HttpExchange, kind: String) {
    try {
        if (ex.requestMethod != "POST") return reply(ex, 405, """{"error":"POST only"}""")
        if (ex.requestHeaders.getFirst("X-Assistant-Key") != Config.key) return reply(ex, 403, """{"error":"forbidden"}""")
        val body = jsonParser.parseToJsonElement(ex.requestBody.readNBytes(20000).decodeToString()).jsonObject
        val ticket = body["ticket"]?.jsonPrimitive?.content ?: return reply(ex, 400, """{"error":"ticket missing"}""")
        val question = body["question"]?.jsonPrimitive?.content?.take(500)
        if (kind == "ask" && question.isNullOrBlank()) return reply(ex, 400, """{"error":"question missing"}""")
        if (kind == "ask") otherVehicleRefusal(ticket, question!!)?.let { return reply(ex, 200, """{"answer":${quote(it)},"ms":0}""") }
        if (waiting.incrementAndGet() > Config.maxWaiting + 1) {
            waiting.decrementAndGet(); return reply(ex, 429, """{"error":"busy, try again in a moment"}""")
        }
        try {
            gate.acquire()
            val started = System.currentTimeMillis()
            try {
                if (kind == "ask") {
                    val route = runAgent("topic-gate", ticket, question!!)?.trim()?.uppercase().orEmpty()
                    if (route.startsWith("OTHER")) return reply(ex, 200, """{"answer":${quote("I'm here to help with your vehicle, so I can't help with that one. Ask me anything about its health, battery, faults or updates!")},"ms":${System.currentTimeMillis() - started}}""")
                    if (route.startsWith("CHAT")) {
                        val chat = runAgent("friendly-chat", ticket, question)
                            ?: return reply(ex, 504, """{"error":"the assistant took too long"}""")
                        return reply(ex, 200, """{"answer":${quote(plain(chat))},"ms":${System.currentTimeMillis() - started}}""")
                    }
                    val answer = runAgent("vehicle-helper", ticket, question!!)
                        ?: return reply(ex, 504, """{"error":"the assistant took too long"}""")
                    reply(ex, 200, """{"answer":${quote(plain(answer))},"ms":${System.currentTimeMillis() - started}}""")
                } else {
                    var json: String? = null
                    var text = runAgent("health-explainer", ticket, "Write the health report now.")
                    for (attempt in 0..1) {
                        json = text?.let(::extractJson)?.takeIf { runCatching { jsonParser.parseToJsonElement(it).jsonObject }.isSuccess }
                        if (json != null || attempt == 1) break
                        text = runAgent("health-explainer", ticket, "Your last reply was not valid JSON. Write the health report again as ONE JSON object only.")
                    }
                    if (json == null) reply(ex, 502, """{"error":"the assistant did not produce a report"}""")
                    else reply(ex, 200, """{"report":$json,"ms":${System.currentTimeMillis() - started}}""")
                }
            } finally {
                gate.release()
            }
        } finally {
            waiting.decrementAndGet()
        }
    } catch (e: Exception) {
        System.err.println("request failed: ${e::class.simpleName}: ${e.message}")
        runCatching { reply(ex, 500, """{"error":"internal error"}""") }
    }
}

fun main() {
    require(File(Config.guide).exists()) { "guide not found: ${Config.guide}" }
    Config.key  // fail early when the hub secret cannot be read
    val server = HttpServer.create(InetSocketAddress(Config.bind, Config.port), 16)
    server.createContext("/explain") { handle(it, "explain") }
    server.createContext("/ask") { handle(it, "ask") }
    server.createContext("/health") { reply(it, 200, """{"ok":true,"model":"${Config.model}"}""") }
    server.executor = Executors.newFixedThreadPool(6)
    server.start()
    println("vehicle assistant on ${Config.bind}:${Config.port} model ${Config.model} hub ${Config.hub}")
}
