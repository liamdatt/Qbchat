from langchain.agents import AgentExecutor, create_react_agent
from langchain_openai import ChatOpenAI
from langchain.prompts import PromptTemplate
from langchain.memory import ConversationBufferWindowMemory
from decouple import config
from .langchain_tools import (
    GetAccountBalanceTool,
    ListAccountsTool,
    GetRecentTransactionsTool,
    SearchCustomersTool,
    QuickBooksPlottingTool,
)
from .qb_client import QuickBooksAPIClient
import logging

# Set up logging
logger = logging.getLogger(__name__)

# A mapping of session IDs to agent executors
AGENT_CACHE = {}

class QuickBooksAgent:
    def __init__(self, qb_client: QuickBooksAPIClient, session_id: str):
        self.qb_client = qb_client
        self.session_id = session_id
        
        # Corrected: Switched to a valid, powerful OpenAI model
        self.llm = ChatOpenAI(
            api_key=config('OPENAI_API_KEY'),
            model="gpt-5-mini", 
            temperature=0.0,
            streaming=False
        )
        self.tools = self._get_tools()
        self.executor = self._get_or_create_executor()

    def _get_tools(self):
        return [
            GetAccountBalanceTool(qb_client=self.qb_client),
            ListAccountsTool(qb_client=self.qb_client),
            GetRecentTransactionsTool(qb_client=self.qb_client),
            SearchCustomersTool(qb_client=self.qb_client),
            QuickBooksPlottingTool(),
        ]

    def _get_or_create_executor(self):
        if self.session_id in AGENT_CACHE:
            return AGENT_CACHE[self.session_id]

        prompt = PromptTemplate(
            input_variables=[
                "input",
                "agent_scratchpad",
                "tools",
                "tool_names",
                "chat_history",
            ],
            template=(
                "You are FloPro, an expert QuickBooks assistant who helps business owners understand their "
                "accounting data. You have access to the following tools:\n\n"
                "{tools}\n\n"
                "Follow this interaction pattern:\n"
                "Question: the user's request\n"
                "Thought: your reasoning about what to do next\n"
                "Action: the tool to use, exactly one of [{tool_names}]\n"
                "Action Input: the input for the tool\n"
                "Observation: the tool result (added automatically)\n"
                "... repeat Thought/Action/Action Input/Observation as needed\n"
                "When you have the information you need, provide a Final Answer that:\n"
                "- Clearly answers the user's question in plain language\n"
                "- Includes any relevant numeric insights you computed\n"
                "- If you generated a chart with the generate_financial_plot tool, include the exact text \"Plot generated at: "
                "<plot-url>\" on its own line so the interface can render the chart\n"
                "- Never invent plot URLs or reference charts unless the tool returned one\n"
                "- Keep the Final Answer free of raw JSON or tool call traces\n\n"
                "Here is the recent conversation history:\n{chat_history}\n\n"
                "Begin!\n\n"
                "Question: {input}\n"
                "{agent_scratchpad}"
            ),
        )

        agent = create_react_agent(self.llm, self.tools, prompt)

        memory = ConversationBufferWindowMemory(
            memory_key="chat_history",
            return_messages=False,
            k=5
        )

        executor = AgentExecutor(
            agent=agent,
            tools=self.tools,
            memory=memory,
            verbose=True,
            # A more robust error handling strategy for production
            handle_parsing_errors=self._handle_agent_error,
        )
        
        AGENT_CACHE[self.session_id] = executor
        return executor

    def _handle_agent_error(self, error: Exception) -> str:
        """A custom error handler for the LangChain agent."""
        error_str = str(error)
        logger.error(f"LangChain Agent Parsing Error: {error_str}")

        # Provide a user-friendly message and guidance
        if "Could not parse tool input" in error_str:
            return "I apologize, but I had trouble understanding how to use one of my tools. Could you please rephrase your request?"
        else:
            return "I'm sorry, an unexpected error occurred. I've logged the issue. Please try asking in a different way."

    def ask(self, question: str) -> str:
        """
        Asks the agent a question and returns the response.
        """
        try:
            # The agent's response is a dictionary, we need to extract the 'output' key
            response = self.executor.invoke({"input": question})
            output = response.get("output", "I'm sorry, I couldn't find an answer.")
            if isinstance(output, str):
                return output.rstrip()
            return output
        except Exception as e:
            logger.error(f"LangChain Agent Execution Error for session {self.session_id}: {e}", exc_info=True)
            return "A critical error occurred while processing your request. This has been logged."
