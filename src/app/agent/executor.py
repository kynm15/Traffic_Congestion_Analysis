import asyncio
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver  
from langchain.agents import create_agent
from src.app.agent.prompt import SYSTEM_PROMPT
from src.app.agent.tools import get_congestion_heat_maps
from src.config.settings import settings
from src.utils.logger import logger

_agent_executor_instance = None

def get_agent_executor():
    """Lazy-load the agent executor to prevent Lambda Init timeouts."""
    global _agent_executor_instance
    if _agent_executor_instance is None:
        logger.info("Initializing Google Gemini LLM and Agent Executor...")
        
        llm = ChatGoogleGenerativeAI(
            model="gemini-2.5-flash", 
            api_key=settings.GOOGLE_API_KEY
        )

        # Note: using langgraph's create_react_agent or similar is preferred 
        # in newer versions, but staying consistent with your imports:
        _agent_executor_instance = create_agent(
            llm, 
            tools=[get_congestion_heat_maps],
            system_prompt=SYSTEM_PROMPT,
            checkpointer=InMemorySaver()
        ) 
    return _agent_executor_instance
