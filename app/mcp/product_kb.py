"""
Product Knowledge Base MCP Server

Provides tools for searching product documentation and retrieving FAQs.
This MCP server uses vector search for semantic product documentation queries.
"""
from typing import List, Dict, Any, Optional
from supabase import Client
from app.utils.embeddings import get_embedding_service
import logging

logger = logging.getLogger(__name__)


class ProductKnowledgeBaseMCP:
    """MCP server for product knowledge base operations."""

    def __init__(self):
        """Initialize the Product KB MCP server."""
        self.embedding_service = get_embedding_service()
        self.tool_descriptions = {
            "search_product_docs": {
                "name": "search_product_docs",
                "description": "Search product documentation using semantic search. Returns relevant documentation chunks based on the query. ALWAYS use this tool for product questions before saying you don't have information.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "The search query. Be specific and use keywords from the user's question. Examples: 'ABBA Support Portal introduction', 'How do I create a new conversation?', 'chat features', 'issue tracking guide'"
                        },
                        "match_threshold": {
                            "type": "number",
                            "description": "Minimum similarity score (0-1). Use 0.3 for broad/exploratory questions, 0.5 for specific how-to questions. Default: 0.5",
                            "default": 0.5
                        },
                        "match_count": {
                            "type": "integer",
                            "description": "Maximum number of results to return (default 5)",
                            "default": 5
                        }
                    },
                    "required": ["query"]
                }
            },
            "get_faqs": {
                "name": "get_faqs",
                "description": "Retrieve FAQs (Frequently Asked Questions) for a specific category or all FAQs. Returns general FAQs available to all users.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "category": {
                            "type": "string",
                            "description": "Filter FAQs by category (optional)"
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Maximum number of FAQs to return (default 10)",
                            "default": 10
                        }
                    }
                }
            }
        }

    def get_tools(self) -> List[Dict[str, Any]]:
        """
        Get the list of available tools for this MCP server.

        Returns:
            List of tool descriptions compatible with Anthropic tool use format
        """
        return list(self.tool_descriptions.values())

    async def search_product_docs(
        self,
        supabase: Client,
        query: str,
        match_threshold: float = 0.5,
        match_count: int = 5,
        user_role: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Search product documentation AND global conversation summaries using vector similarity search.

        This method searches both:
        1. Product documentation (product_docs_embeddings table)
        2. Global conversation summaries (embeddings table with scope='global')

        Args:
            supabase: Supabase client
            query: Search query text
            match_threshold: Minimum similarity score (0-1)
            match_count: Maximum number of results
            user_role: User role (for access control, not used here - all users can access)

        Returns:
            Dict with search results and metadata
        """
        try:
            logger.info(f"Searching product docs + global summaries: '{query}' (threshold={match_threshold}, count={match_count})")

            # 1. Search product documentation
            product_results = await self.embedding_service.search_product_docs(
                supabase=supabase,
                query=query,
                match_threshold=match_threshold,
                match_count=match_count
            )

            # 2. Search global conversation summaries
            # Generate query embedding
            query_embedding = self.embedding_service.generate_embedding(query)

            # Search embeddings table for global summaries
            global_results_response = supabase.rpc(
                'match_embeddings_by_scope',
                {
                    'query_embedding': query_embedding,
                    'match_threshold': match_threshold,
                    'match_count': match_count,
                    'scope_filter': 'global'
                }
            ).execute()

            global_results = global_results_response.data if global_results_response.data else []

            # 3. Combine and deduplicate results
            # Create a dict to track unique results by content hash
            combined_results = {}

            # Add product docs
            for result in product_results:
                content_key = result["content"][:100]  # Use first 100 chars as key
                if content_key not in combined_results or result["similarity"] > combined_results[content_key]["similarity"]:
                    combined_results[content_key] = {
                        "content": result["content"],
                        "similarity": result["similarity"],
                        "source": result["metadata"].get("source", "Unknown"),
                        "category": result["metadata"].get("category", "General"),
                        "type": "product_doc"
                    }

            # Add global summaries
            for result in global_results:
                content_key = result["content"][:100]
                if content_key not in combined_results or result["similarity"] > combined_results[content_key]["similarity"]:
                    combined_results[content_key] = {
                        "content": result["content"],
                        "similarity": result["similarity"],
                        "source": result.get("metadata", {}).get("conversation_id", "Conversation"),
                        "category": "Conversation Summary",
                        "type": "conversation_summary"
                    }

            # 4. Sort by similarity (highest first) and limit to match_count
            formatted_results = sorted(
                combined_results.values(),
                key=lambda x: x["similarity"],
                reverse=True
            )[:match_count]

            logger.info(f"Found {len(formatted_results)} results ({len(product_results)} product docs + {len(global_results)} global summaries)")

            return {
                "success": True,
                "query": query,
                "results_count": len(formatted_results),
                "results": formatted_results
            }

        except Exception as e:
            logger.error(f"Error searching product docs: {e}")
            import traceback
            traceback.print_exc()
            # Fallback: try to return just product docs if global search fails
            try:
                product_results = await self.embedding_service.search_product_docs(
                    supabase=supabase,
                    query=query,
                    match_threshold=match_threshold,
                    match_count=match_count
                )
                formatted_results = []
                for result in product_results:
                    formatted_results.append({
                        "content": result["content"],
                        "similarity": result["similarity"],
                        "source": result["metadata"].get("source", "Unknown"),
                        "category": result["metadata"].get("category", "General"),
                        "type": "product_doc"
                    })
                return {
                    "success": True,
                    "query": query,
                    "results_count": len(formatted_results),
                    "results": formatted_results,
                    "warning": "Global summaries search failed, returning only product docs"
                }
            except:
                return {
                    "success": False,
                    "error": str(e),
                    "query": query,
                    "results": []
                }

    async def get_faqs(
        self,
        supabase: Client,
        organization_id: str,
        category: Optional[str] = None,
        limit: int = 10,
        user_role: Optional[str] = None,
        client_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Retrieve FAQs from the database.

        Args:
            supabase: Supabase client
            organization_id: Organization ID for filtering
            category: Optional category filter
            limit: Maximum number of FAQs to return
            user_role: User role (agents see all, clients see general + their own)
            client_id: Client ID (for client-specific FAQs)

        Returns:
            Dict with FAQs and metadata
        """
        try:
            logger.info(f"Retrieving FAQs (category={category}, limit={limit}, role={user_role})")

            # Build query - start with organization filter
            query = supabase.table('faqs').select('*').eq('organization_id', organization_id)

            # Role-based filtering
            if user_role in ['agent', 'admin', 'partner']:
                # Agents/admins see all FAQs in organization
                pass
            else:
                # Clients see general FAQs + their own FAQs
                if client_id:
                    query = supabase.table('faqs').select('*')\
                        .eq('organization_id', organization_id)\
                        .or_(f'client_id.is.null,client_id.eq.{client_id}')
                else:
                    # Only general FAQs if no client_id provided
                    query = query.is_('client_id', 'null')

            # Category filter
            if category:
                query = query.eq('category', category)

            # Execute query
            response = query.order('order_index', desc=False).limit(limit).execute()

            # Format results
            faqs = []
            for faq in response.data:
                faqs.append({
                    "id": faq["id"],
                    "question": faq["question"],
                    "answer": faq["answer"],
                    "category": faq.get("category"),
                    "is_client_specific": faq.get("client_id") is not None
                })

            logger.info(f"Retrieved {len(faqs)} FAQs")

            return {
                "success": True,
                "faqs_count": len(faqs),
                "category": category,
                "faqs": faqs
            }

        except Exception as e:
            logger.error(f"Error retrieving FAQs: {e}")
            return {
                "success": False,
                "error": str(e),
                "faqs": []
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
            client_id: Client ID (optional)
            **kwargs: Tool-specific parameters

        Returns:
            Tool execution result
        """
        if tool_name == "search_product_docs":
            return await self.search_product_docs(
                supabase=supabase,
                query=kwargs.get("query", ""),
                match_threshold=kwargs.get("match_threshold", 0.5),
                match_count=kwargs.get("match_count", 5),
                user_role=user_role
            )
        elif tool_name == "get_faqs":
            return await self.get_faqs(
                supabase=supabase,
                organization_id=organization_id,
                category=kwargs.get("category"),
                limit=kwargs.get("limit", 10),
                user_role=user_role,
                client_id=client_id
            )
        else:
            return {
                "success": False,
                "error": f"Unknown tool: {tool_name}"
            }


# Global instance
_product_kb_mcp: Optional[ProductKnowledgeBaseMCP] = None


def get_product_kb_mcp() -> ProductKnowledgeBaseMCP:
    """Get or create the global Product KB MCP instance."""
    global _product_kb_mcp
    if _product_kb_mcp is None:
        _product_kb_mcp = ProductKnowledgeBaseMCP()
    return _product_kb_mcp
