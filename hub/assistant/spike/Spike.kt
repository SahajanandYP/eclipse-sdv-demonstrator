//KOTLIN 2.2.21
//JAVA 21
//DEPS org.eclipse.lmos:arc-agents:0.235.0
//DEPS org.eclipse.lmos:arc-langchain4j-client:0.235.0
//DEPS dev.langchain4j:langchain4j-ollama:1.24.1
//DEPS org.slf4j:slf4j-simple:2.0.17

import kotlinx.coroutines.runBlocking
import org.eclipse.lmos.arc.agents.agents
import org.eclipse.lmos.arc.agents.ChatAgent
import org.eclipse.lmos.arc.agents.conversation.Conversation
import org.eclipse.lmos.arc.agents.conversation.UserMessage
import org.eclipse.lmos.arc.agents.conversation.AssistantMessage
import org.eclipse.lmos.arc.agents.dsl.extensions.SystemContext
import org.eclipse.lmos.arc.agents.dsl.extensions.SystemContextProvider
import org.eclipse.lmos.arc.agents.dsl.extensions.system
import org.eclipse.lmos.arc.agents.llm.AIClientConfig
import org.eclipse.lmos.arc.agents.llm.ChatCompleterProvider
import org.eclipse.lmos.arc.client.langchain4j.LangChainClient
import org.eclipse.lmos.arc.client.langchain4j.builders.ollamaBuilder
import org.eclipse.lmos.arc.core.getOrNull

fun main() = runBlocking {
    val client = LangChainClient(
        AIClientConfig(client = "ollama", modelName = "qwen2.5:7b", endpoint = "http://127.0.0.1:11434"),
        ollamaBuilder(),
    )
    val dsl = agents(chatCompleterProvider = ChatCompleterProvider { client }, functions = {
        function(name = "get_vehicle_status", description = "Reads the current status of the owner's vehicle.") { _ ->
            val vid = system("vehicle")   // comes from the request context, not from the model
            """{"vehicle":"$vid","presence":"online","can_source":"pcan","gear":0,"speed_kmh":0,"battery_percent":86,"faults":[],"update":{"state":"waiting_conditions","blocked_reason":"Shift to Neutral"}}"""
        }
    }) {
        agent {
            name = "helper"
            model { "qwen2.5:7b" }
            prompt { "You help the owner of one vehicle. Use the tools to look up facts. Answer in short plain sentences. Never guess." }
            tools { +"get_vehicle_status" }
        }
    }
    val agent = dsl.getAgents().first() as ChatAgent
    val ctx = object : SystemContextProvider { override fun provideSystem() = SystemContext(mapOf("vehicle" to "DEMO-1")) }
    val t = System.currentTimeMillis()
    val result = agent.execute(Conversation(transcript = listOf(UserMessage("Why has my update not installed yet?"))), setOf(ctx))
    val conv = result.getOrNull()
    println("ANSWER: " + conv?.transcript?.filterIsInstance<AssistantMessage>()?.lastOrNull()?.content)
    println("failure: " + (if (conv == null) result.toString() else "none") + " | ${System.currentTimeMillis() - t} ms")
}
