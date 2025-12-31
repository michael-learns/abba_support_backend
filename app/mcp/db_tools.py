"""
Database Tools MCP Server

Provides read-only tools for querying client information and issues from the database.
These tools allow AI to access structured data about clients and their issues.
"""
from typing import List, Dict, Any, Optional
from supabase import Client
import logging

logger = logging.getLogger(__name__)


class DatabaseToolsMCP:
    """MCP server for database query operations."""

    def __init__(self):
        """Initialize the Database Tools MCP server."""
        self.tool_descriptions = {
            "get_client_info": {
                "name": "get_client_info",
                "description": "Get detailed information about a specific client including name, email, company, status, and metadata.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "client_id": {
                            "type": "string",
                            "description": "UUID of the client"
                        }
                    },
                    "required": ["client_id"]
                }
            },
            "get_client_issues": {
                "name": "get_client_issues",
                "description": "Retrieve all issues for a specific client, including status, priority, title, and description. Read-only.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "client_id": {
                            "type": "string",
                            "description": "UUID of the client"
                        },
                        "status": {
                            "type": "string",
                            "description": "Filter by issue status (open, in_progress, resolved, closed)",
                            "enum": ["open", "in_progress", "resolved", "closed"]
                        },
                        "priority": {
                            "type": "string",
                            "description": "Filter by priority (low, medium, high, urgent)",
                            "enum": ["low", "medium", "high", "urgent"]
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Maximum number of issues to return (default 10)",
                            "default": 10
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
        # All users can access database tools (client_id is auto-injected for scoping)
        return list(self.tool_descriptions.values())

    async def get_client_info(
        self,
        supabase: Client,
        organization_id: str,
        client_id: str,
        user_role: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get detailed information about a client.

        Args:
            supabase: Supabase client
            organization_id: Organization ID for access control
            client_id: Client UUID
            user_role: User role (client, agent, admin)

        Returns:
            Dict with client information
        """
        # Access control: Clients can view their own data, agents/admins can view any client
        # (client_id is auto-injected for clients, so they can only see their own data)

        try:
            logger.info(f"Retrieving client info: {client_id}")

            # Get client information
            response = supabase.table('clients')\
                .select('*')\
                .eq('id', client_id)\
                .eq('organization_id', organization_id)\
                .single()\
                .execute()

            if not response.data:
                return {
                    "success": False,
                    "error": "Client not found or access denied.",
                    "client_id": client_id
                }

            client = response.data

            # Get user information if linked
            user_info = None
            if client.get('user_id'):
                user_response = supabase.table('users')\
                    .select('full_name, email, avatar_url')\
                    .eq('auth_user_id', client['user_id'])\
                    .single()\
                    .execute()

                if user_response.data:
                    user_info = user_response.data

            # Format client info
            client_info = {
                "id": client["id"],
                "name": client["name"],
                "email": client.get("email"),
                "phone": client.get("phone"),
                "company": client.get("company"),
                "status": client["status"],
                "created_at": client["created_at"],
                "metadata": client.get("metadata", {}),
                "user_info": user_info
            }

            # Get conversation count
            conv_response = supabase.table('conversations')\
                .select('id', count='exact')\
                .eq('client_id', client_id)\
                .execute()

            client_info["total_conversations"] = conv_response.count if conv_response.count is not None else 0

            # Get issue count by status
            issue_response = supabase.table('issues')\
                .select('status')\
                .eq('client_id', client_id)\
                .execute()

            issue_counts = {
                "open": 0,
                "in_progress": 0,
                "resolved": 0,
                "closed": 0
            }

            if issue_response.data:
                for issue in issue_response.data:
                    status = issue.get('status', 'open')
                    issue_counts[status] = issue_counts.get(status, 0) + 1

            client_info["issue_counts"] = issue_counts
            client_info["total_issues"] = sum(issue_counts.values())

            logger.info(f"Retrieved client info for {client_id}")

            return {
                "success": True,
                "client": client_info
            }

        except Exception as e:
            logger.error(f"Error retrieving client info: {e}")
            return {
                "success": False,
                "error": str(e),
                "client_id": client_id
            }

    async def get_client_issues(
        self,
        supabase: Client,
        organization_id: str,
        client_id: str,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        limit: int = 10,
        user_role: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Retrieve issues for a specific client.

        Args:
            supabase: Supabase client
            organization_id: Organization ID for access control
            client_id: Client UUID
            status: Filter by issue status (optional)
            priority: Filter by priority (optional)
            limit: Maximum number of issues to return
            user_role: User role (client, agent, admin)

        Returns:
            Dict with issues list
        """
        # Access control: Clients can view their own issues, agents/admins can view any client's issues
        # (client_id is auto-injected for clients, so they can only see their own data)

        try:
            logger.info(f"Retrieving issues for client {client_id} (status={status}, priority={priority})")

            # Verify client belongs to organization
            client_response = supabase.table('clients')\
                .select('id')\
                .eq('id', client_id)\
                .eq('organization_id', organization_id)\
                .single()\
                .execute()

            if not client_response.data:
                return {
                    "success": False,
                    "error": "Client not found or access denied.",
                    "client_id": client_id
                }

            # Build query
            query = supabase.table('issues')\
                .select('*')\
                .eq('client_id', client_id)\
                .eq('organization_id', organization_id)

            # Apply filters
            if status:
                query = query.eq('status', status)
            if priority:
                query = query.eq('priority', priority)

            # Execute query
            response = query.order('created_at', desc=True).limit(limit).execute()

            # Format issues
            issues = []
            for issue in response.data if response.data else []:
                issues.append({
                    "id": issue["id"],
                    "title": issue["title"],
                    "description": issue.get("description"),
                    "status": issue["status"],
                    "priority": issue["priority"],
                    "created_at": issue["created_at"],
                    "resolved_at": issue.get("resolved_at"),
                    "assigned_agent_id": issue.get("assigned_agent_id"),
                    "conversation_id": issue.get("conversation_id")
                })

            logger.info(f"Retrieved {len(issues)} issues for client {client_id}")

            return {
                "success": True,
                "client_id": client_id,
                "issues_count": len(issues),
                "filters": {
                    "status": status,
                    "priority": priority
                },
                "issues": issues
            }

        except Exception as e:
            logger.error(f"Error retrieving client issues: {e}")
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
            client_id: Client ID (optional)
            **kwargs: Tool-specific parameters

        Returns:
            Tool execution result
        """
        if tool_name == "get_client_info":
            return await self.get_client_info(
                supabase=supabase,
                organization_id=organization_id,
                client_id=client_id,  # Use the parameter directly
                user_role=user_role
            )
        elif tool_name == "get_client_issues":
            return await self.get_client_issues(
                supabase=supabase,
                organization_id=organization_id,
                client_id=client_id,  # Use the parameter directly
                status=kwargs.get("status"),
                priority=kwargs.get("priority"),
                limit=kwargs.get("limit", 10),
                user_role=user_role
            )
        else:
            return {
                "success": False,
                "error": f"Unknown tool: {tool_name}"
            }


# Global instance
_db_tools_mcp: Optional[DatabaseToolsMCP] = None


def get_db_tools_mcp() -> DatabaseToolsMCP:
    """Get or create the global Database Tools MCP instance."""
    global _db_tools_mcp
    if _db_tools_mcp is None:
        _db_tools_mcp = DatabaseToolsMCP()
    return _db_tools_mcp
