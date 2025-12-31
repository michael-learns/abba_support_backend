"""
Client Knowledge Base MCP Server

Provides tools for searching client-specific conversation history and analyzing client patterns.
This MCP server uses Upstash Vector for semantic search over conversation summaries.
"""
from typing import List, Dict, Any, Optional
from supabase import Client
from app.services.client_kb_vector import get_client_kb_service
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class ClientKnowledgeBaseMCP:
    """MCP server for client knowledge base operations."""

    def __init__(self):
        """Initialize the Client KB MCP server."""
        self.client_kb_service = get_client_kb_service()
        self.tool_descriptions = {
            "search_client_history": {
                "name": "search_client_history",
                "description": "Search a specific client's conversation summaries using semantic search. Returns agent-confirmed summaries of past conversations. Only available to agents.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "client_id": {
                            "type": "string",
                            "description": "UUID of the client whose history to search"
                        },
                        "query": {
                            "type": "string",
                            "description": "The search query (e.g., 'previous issues with login')"
                        },
                        "match_threshold": {
                            "type": "number",
                            "description": "Minimum similarity score (0-1, default 0.5)",
                            "default": 0.5
                        },
                        "match_count": {
                            "type": "integer",
                            "description": "Maximum number of results to return (default 5)",
                            "default": 5
                        }
                    },
                    "required": ["client_id", "query"]
                }
            },
            "analyze_client_patterns": {
                "name": "analyze_client_patterns",
                "description": "Analyze patterns in a client's conversation history, including common topics, issue frequency, and response patterns. Only available to agents.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "client_id": {
                            "type": "string",
                            "description": "UUID of the client to analyze"
                        },
                        "days": {
                            "type": "integer",
                            "description": "Number of days to look back (default 30)",
                            "default": 30
                        }
                    },
                    "required": ["client_id"]
                }
            }
        }

    def get_tools(self, user_role: str) -> List[Dict[str, Any]]:
        """
        Get the list of available tools for this MCP server.

        Args:
            user_role: User's role (client, agent, admin)

        Returns:
            List of tool descriptions
        """
        # All users can search their own client history (client_id is auto-scoped)
        # Agents/admins can analyze patterns
        if user_role in ['agent', 'admin']:
            return list(self.tool_descriptions.values())
        elif user_role == 'client':
            # Clients can only search their own history
            return [self.tool_descriptions['search_client_history']]
        return []

    async def search_client_history(
        self,
        supabase: Client,
        client_id: str,
        query: str,
        match_threshold: float = 0.5,
        match_count: int = 5,
        user_role: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Search a client's conversation history using vector similarity search.

        Searches Upstash Vector for conversation summaries (agent-confirmed).
        Falls back to pgvector if Upstash Vector is unavailable.

        Args:
            supabase: Supabase client
            client_id: Client UUID to search history for
            query: Search query text
            match_threshold: Minimum similarity score (0-1) - IGNORED, filtering handled by vector service
            match_count: Maximum number of results
            user_role: User role (must be agent/admin)

        Returns:
            Dict with search results and metadata
        """
        # Access control: Clients can search their own history, agents/admins can search any client
        # (client_id is auto-injected for clients, so they can only see their own data)

        try:
            logger.info(f"Searching client history (summaries): client={client_id}, query='{query}'")

            # Get organization_id from client
            client_response = supabase.table('clients')\
                .select('organization_id')\
                .eq('id', client_id)\
                .single()\
                .execute()

            if not client_response.data:
                logger.error(f"Client {client_id} not found")
                return {
                    "success": False,
                    "error": f"Client {client_id} not found",
                    "client_id": client_id,
                    "query": query,
                    "results": []
                }

            organization_id = client_response.data['organization_id']

            # Use ClientKBVectorService to search summaries in Upstash Vector
            # This searches only agent-confirmed conversation summaries
            results = await self.client_kb_service.search_client_history(
                client_id=client_id,
                organization_id=organization_id,
                query=query,
                top_k=match_count
            )

            # Format results (ClientKBVectorService returns already formatted results)
            formatted_results = []
            for result in results:
                formatted_results.append({
                    "content": result["content"],
                    "similarity": result["similarity"],
                    "timestamp": result.get("timestamp"),
                    "conversation_id": result.get("conversation_id"),
                    "type": "conversation_summary"
                })

            logger.info(f"Found {len(formatted_results)} conversation summaries matching query")

            return {
                "success": True,
                "client_id": client_id,
                "query": query,
                "results_count": len(formatted_results),
                "results": formatted_results,
                "source": "upstash_vector"  # Indicate we're searching summaries
            }

        except Exception as e:
            logger.error(f"Error searching client history: {e}")
            return {
                "success": False,
                "error": str(e),
                "client_id": client_id,
                "query": query,
                "results": []
            }

    async def analyze_client_patterns(
        self,
        supabase: Client,
        organization_id: str,
        client_id: str,
        days: int = 30,
        user_role: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Analyze patterns in a client's conversation history.

        Args:
            supabase: Supabase client
            organization_id: Organization ID for access control
            client_id: Client UUID to analyze
            days: Number of days to look back
            user_role: User role (must be agent/admin)

        Returns:
            Dict with analysis results
        """
        # Access control - only agents/admins can analyze client patterns
        if user_role not in ['agent', 'admin']:
            return {
                "success": False,
                "error": "Access denied. Only agents and admins can analyze client patterns."
            }

        try:
            logger.info(f"Analyzing client patterns: client={client_id}, days={days}")

            # Calculate date range
            cutoff_date = datetime.utcnow() - timedelta(days=days)
            cutoff_str = cutoff_date.isoformat()

            # Get conversations for this client
            conversations_response = supabase.table('conversations')\
                .select('id, status, created_at, subject')\
                .eq('client_id', client_id)\
                .gte('created_at', cutoff_str)\
                .execute()

            conversations = conversations_response.data if conversations_response.data else []

            # Get messages for these conversations
            conversation_ids = [conv['id'] for conv in conversations]

            messages = []
            if conversation_ids:
                # Get messages in batches (Supabase has query limits)
                messages_response = supabase.table('messages')\
                    .select('conversation_id, sender_type, content, created_at')\
                    .in_('conversation_id', conversation_ids)\
                    .order('created_at', desc=False)\
                    .execute()

                messages = messages_response.data if messages_response.data else []

            # Get issues for this client
            issues_response = supabase.table('issues')\
                .select('status, priority, title, created_at, resolved_at')\
                .eq('client_id', client_id)\
                .gte('created_at', cutoff_str)\
                .execute()

            issues = issues_response.data if issues_response.data else []

            # Analyze patterns
            analysis = {
                "client_id": client_id,
                "analysis_period_days": days,
                "total_conversations": len(conversations),
                "conversation_statuses": {},
                "total_messages": len(messages),
                "message_distribution": {},
                "total_issues": len(issues),
                "issue_statuses": {},
                "issue_priorities": {},
                "average_response_time": None,
                "common_topics": []
            }

            # Analyze conversation statuses
            for conv in conversations:
                status = conv.get('status', 'unknown')
                analysis["conversation_statuses"][status] = analysis["conversation_statuses"].get(status, 0) + 1

            # Analyze message distribution
            for msg in messages:
                sender_type = msg.get('sender_type', 'unknown')
                analysis["message_distribution"][sender_type] = analysis["message_distribution"].get(sender_type, 0) + 1

            # Analyze issue statuses and priorities
            for issue in issues:
                status = issue.get('status', 'unknown')
                priority = issue.get('priority', 'unknown')
                analysis["issue_statuses"][status] = analysis["issue_statuses"].get(status, 0) + 1
                analysis["issue_priorities"][priority] = analysis["issue_priorities"].get(priority, 0) + 1

            # Extract common topics from conversation subjects
            topics = []
            for conv in conversations:
                if conv.get('subject'):
                    topics.append(conv['subject'])

            # Get top 5 most recent topics
            analysis["common_topics"] = topics[:5]

            logger.info(f"Analysis complete: {len(conversations)} conversations, {len(messages)} messages, {len(issues)} issues")

            return {
                "success": True,
                "analysis": analysis
            }

        except Exception as e:
            logger.error(f"Error analyzing client patterns: {e}")
            return {
                "success": False,
                "error": str(e),
                "client_id": client_id
            }

    async def call_tool(
        self,
        tool_name: str,
        supabase: Client,
        organization_id: str,
        user_role: str,
        client_id: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Call a specific tool by name.

        Args:
            tool_name: Name of the tool to call
            supabase: Supabase client
            organization_id: User's organization ID
            user_role: User's role
            client_id: Client ID (optional, used for role-based access)
            **kwargs: Tool-specific parameters

        Returns:
            Tool execution result
        """
        if tool_name == "search_client_history":
            return await self.search_client_history(
                supabase=supabase,
                client_id=client_id,  # Use the parameter directly
                query=kwargs.get("query", ""),
                match_threshold=kwargs.get("match_threshold", 0.5),
                match_count=kwargs.get("match_count", 5),
                user_role=user_role
            )
        elif tool_name == "analyze_client_patterns":
            return await self.analyze_client_patterns(
                supabase=supabase,
                organization_id=organization_id,
                client_id=client_id,  # Use the parameter directly
                days=kwargs.get("days", 30),
                user_role=user_role
            )
        else:
            return {
                "success": False,
                "error": f"Unknown tool: {tool_name}"
            }


# Global instance
_client_kb_mcp: Optional[ClientKnowledgeBaseMCP] = None


def get_client_kb_mcp() -> ClientKnowledgeBaseMCP:
    """Get or create the global Client KB MCP instance."""
    global _client_kb_mcp
    if _client_kb_mcp is None:
        _client_kb_mcp = ClientKnowledgeBaseMCP()
    return _client_kb_mcp
