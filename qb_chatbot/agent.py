from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder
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

        # The prompt remains the same as it's well-structured
        prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a helpful QuickBooks assistant."),
            MessagesPlaceholder(variable_name="chat_history"),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ])
        
        # Updated to use the modern tool-calling agent constructor
        agent = create_tool_calling_agent(self.llm, self.tools, prompt)
        
        memory = ConversationBufferWindowMemory(
            memory_key="chat_history",
            return_messages=True,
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
            return response.get("output", "I'm sorry, I couldn't find an answer.")
        except Exception as e:
            logger.error(f"LangChain Agent Execution Error for session {self.session_id}: {e}", exc_info=True)
            return "A critical error occurred while processing your request. This has been logged."
