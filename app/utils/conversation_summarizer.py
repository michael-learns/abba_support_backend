"""
Conversation Summarization Service

Generates structured summaries of support conversations for embedding in vector database.
Only includes messages from the current "session" (since last opened until resolved).
"""
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
from supabase import Client
from anthropic import Anthropic
from app.config import settings

logger = logging.getLogger(__name__)


class ConversationSummarizer:
    """Service for generating conversation summaries."""

    def __init__(self):
        """Initialize the summarizer with Anthropic client."""
        try:
            api_key = settings.ANTHROPIC_API_KEY
            if not api_key:
                logger.warning("ANTHROPIC_API_KEY not configured. Summaries will use fallback template.")
                self.anthropic = None
            else:
                logger.info(f"Anthropic API key loaded: {api_key[:20]}...")
                self.anthropic = Anthropic(api_key=api_key)
        except Exception as e:
            logger.warning(f"Failed to load ANTHROPIC_API_KEY from settings: {e}. Summaries will use fallback template.")
            self.anthropic = None

    async def get_session_messages(
        self,
        supabase: Client,
        conversation_id: str,
        end_time: Optional[datetime] = None
    ) -> List[Dict[str, Any]]:
        """
        Get messages for the current conversation session.

        Uses the get_session_messages database function to retrieve only
        messages since the conversation was last opened (or created).

        Args:
            supabase: Supabase client
            conversation_id: Conversation UUID
            end_time: End timestamp (defaults to now)

        Returns:
            List of message dictionaries
        """
        try:
            # Use the database function to get session-scoped messages
            response = supabase.rpc(
                'get_session_messages',
                {
                    'p_conversation_id': conversation_id,
                    'p_end_time': end_time.isoformat() if end_time else None
                }
            ).execute()

            messages = response.data if response.data else []
            logger.info(f"Retrieved {len(messages)} messages for conversation session {conversation_id}")

            return messages

        except Exception as e:
            logger.error(f"Error getting session messages: {e}")
            raise

    async def get_conversation_context(
        self,
        supabase: Client,
        conversation_id: str
    ) -> Dict[str, Any]:
        """
        Get conversation metadata and context.

        Args:
            supabase: Supabase client
            conversation_id: Conversation UUID

        Returns:
            Conversation context dictionary
        """
        try:
            # Get conversation details (simplified - no joins to avoid FK issues)
            conv_response = supabase.table('conversations')\
                .select('*')\
                .eq('id', conversation_id)\
                .single()\
                .execute()

            if not conv_response.data:
                raise ValueError(f"Conversation {conversation_id} not found")

            conversation = conv_response.data

            # Get client details separately
            if conversation.get('client_id'):
                try:
                    client_response = supabase.table('clients')\
                        .select('name, email')\
                        .eq('id', conversation['client_id'])\
                        .single()\
                        .execute()

                    if client_response.data:
                        conversation['clients'] = client_response.data
                except Exception as e:
                    logger.warning(f"Could not fetch client details: {e}")
                    conversation['clients'] = {'name': 'Unknown Client', 'email': None}

            return conversation

        except Exception as e:
            logger.error(f"Error getting conversation context: {e}")
            raise

    def build_conversation_transcript(self, messages: List[Dict[str, Any]]) -> str:
        """
        Build a formatted transcript from messages.

        Args:
            messages: List of message dictionaries

        Returns:
            Formatted transcript string
        """
        transcript = []

        for msg in messages:
            sender_type = msg.get('sender_type', 'unknown').upper()
            content = msg.get('content', '').strip()
            timestamp = msg.get('created_at', '')

            # Skip empty messages
            if not content:
                continue

            # Format: [TIMESTAMP] SENDER: content
            # Keep it simple for Claude to read
            transcript.append(f"{sender_type}: {content}")

        return "\n".join(transcript)

    async def generate_summary(
        self,
        supabase: Client,
        conversation_id: str,
        end_time: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Generate a structured summary of a conversation session.

        Args:
            supabase: Supabase client
            conversation_id: Conversation UUID
            end_time: End timestamp (defaults to now)

        Returns:
            Summary dictionary with content and metadata
        """
        try:
            logger.info(f"Generating summary for conversation {conversation_id}")

            # Get session messages
            messages = await self.get_session_messages(supabase, conversation_id, end_time)

            if not messages:
                logger.warning(f"No messages found for conversation {conversation_id}")
                return {
                    "success": False,
                    "error": "No messages to summarize"
                }

            # Get conversation context
            context = await self.get_conversation_context(supabase, conversation_id)

            # Build transcript
            transcript = self.build_conversation_transcript(messages)

            # Generate summary using Claude
            summary_text = await self._generate_with_claude(
                transcript=transcript,
                context=context,
                message_count=len(messages)
            )

            # Prepare metadata
            metadata = {
                "type": "conversation_summary",
                "conversation_id": conversation_id,
                "client_id": context.get('client_id'),
                "status": context.get('status'),
                "message_count": len(messages),
                "session_start": messages[0]['created_at'] if messages else None,
                "session_end": messages[-1]['created_at'] if messages else None,
                "subject": context.get('subject'),
                "assigned_agent_id": context.get('assigned_agent_id'),
                "summarized_at": datetime.utcnow().isoformat()
            }

            logger.info(f"Successfully generated summary for conversation {conversation_id}")

            return {
                "success": True,
                "content": summary_text,
                "metadata": metadata
            }

        except Exception as e:
            logger.error(f"Error generating summary: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    async def _generate_with_claude(
        self,
        transcript: str,
        context: Dict[str, Any],
        message_count: int
    ) -> str:
        """
        Use Claude to generate a structured summary.

        Args:
            transcript: Formatted conversation transcript
            context: Conversation context
            message_count: Number of messages

        Returns:
            Summary text
        """
        client_name = context.get('clients', {}).get('name', 'Unknown Client')
        subject = context.get('subject', 'No subject')

        prompt = f"""You are a support conversation summarizer. Generate a concise, structured summary of this support conversation.

**Context:**
- Client: {client_name}
- Subject: {subject}
- Messages: {message_count}

**Conversation Transcript:**
{transcript}

**Instructions:**
Generate a summary with these sections:

**Problem**: What issue or question did the client have? (1-2 sentences)
**Solution**: How was it resolved or what steps were taken? (2-3 sentences)
**Key Details**: Important technical details, settings, or context (bullet points)
**Outcome**: Final result - was it resolved? Any follow-up needed?

Be concise but include enough detail that an agent reading this in the future can understand:
1. What the client's issue was
2. How it was solved
3. Any important context or technical details

Do not include greetings, pleasantries, or timestamps. Focus on the technical content and resolution."""

        # Check if API client is available
        if not self.anthropic:
            logger.warning("Anthropic client not initialized - using fallback summary")
            return f"""**Problem**: {subject}
**Solution**: Conversation resolved with {message_count} messages.
**Key Details**: Summary generation failed - API key not configured.
**Outcome**: Status: {context.get('status')}"""

        try:
            logger.info(f"Calling Claude API to generate summary (model: claude-3-haiku-20240307)")
            response = self.anthropic.messages.create(
                model="claude-3-haiku-20240307",  # Using Haiku - fast and cost-effective for summarization
                max_tokens=1000,
                messages=[{
                    "role": "user",
                    "content": prompt
                }]
            )

            summary = response.content[0].text
            logger.info(f"✅ Successfully generated summary with Claude API ({len(summary)} chars)")
            return summary

        except Exception as e:
            logger.error(f"❌ Error calling Claude API: {type(e).__name__}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            # Fallback: Return a simple summary if API fails
            return f"""**Problem**: {subject}
**Solution**: Conversation resolved with {message_count} messages.
**Key Details**: Summary generation failed - {type(e).__name__}: {str(e)[:100]}
**Outcome**: Status: {context.get('status')}"""


# Global instance
_summarizer: Optional[ConversationSummarizer] = None


def get_summarizer() -> ConversationSummarizer:
    """Get or create the global summarizer instance."""
    global _summarizer
    if _summarizer is None:
        _summarizer = ConversationSummarizer()
    return _summarizer
