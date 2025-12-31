"""
Multi-Agent System for ABBA Support Portal

Orchestrator routes user queries to specialized agents:
- Orchestrator: Claude Haiku (intent classification)
- Product Agent: Claude Sonnet 4.5 (product documentation)
- Data Agent: Claude Sonnet 4.5 with LangGraph (client data queries)
- Analysis Agent: Claude Sonnet 4.5 (pattern analysis)
"""

from .orchestrator import classify_intent, IntentType
from .product_agent import ProductAgent
from .data_agent_langgraph import get_data_agent_langgraph
from .analysis_agent import AnalysisAgent

__all__ = [
    "classify_intent",
    "IntentType",
    "ProductAgent",
    "get_data_agent_langgraph",
    "AnalysisAgent",
]
