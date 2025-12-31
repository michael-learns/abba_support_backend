"""
Query Preprocessor for Multilingual Support

Normalizes multilingual queries (Philippine languages) to English before:
- Response cache lookup (higher hit rate)
- Embedding generation (768-dim English model)
- Vector search (Product KB + Client KB)
- Intent classification

Supported languages:
- English (native)
- Tagalog/Filipino
- Cebuano/Bisaya
- Ilocano
- Hiligaynon/Ilonggo
- Bicolano
- Taglish (Tagalog + English code-switching)
- Bislish (Bisaya + English code-switching)

Cost: ~$0.10 per 1000 translations (Gemini Flash-Lite)
With caching: ~$0.03-0.05 per 1000 queries (60-70% cache hits)
"""
import hashlib
import json
import logging
from typing import Optional, Dict, Any

from app.config import settings

logger = logging.getLogger(__name__)


class QueryPreprocessor:
    """
    Normalize multilingual queries to English before embedding/search.

    Flow:
    1. Check translation cache (Redis)
    2. Quick heuristic check for pure English (skip AI)
    3. Use Gemini Flash-Lite for detection + translation
    4. Cache result for 24 hours
    5. Return normalized query with language metadata
    """

    TRANSLATION_CACHE_TTL = 86400  # 24 hours

    SYSTEM_PROMPT = """You are a language detection and translation service for a Philippine support portal.
Analyze the user's query and respond with JSON only:

{
  "detected_language": "tagalog|cebuano|ilocano|bicolano|hiligaynon|english|taglish|bislish",
  "is_english": true/false,
  "english_query": "the query translated to English",
  "response_language": "language to respond in (same as detected)",
  "technical_terms_preserved": ["list", "of", "technical", "terms"]
}

Rules:
1. If already English, return original as english_query
2. Preserve technical terms without translation: BIR, SSS, PhilHealth, Pag-IBIG, TIN, DTR, payroll, password, email, account, etc.
3. Handle code-switching (Taglish, Bislish) naturally - detect as taglish/bislish
4. Keep the intent and meaning exact - this is for support queries
5. Return ONLY valid JSON, no other text
6. If unsure of the language, default to "english" and return original query

Examples:
- "Paano ko i-reset ang password ko?" → {"detected_language": "tagalog", "is_english": false, "english_query": "How do I reset my password?", "response_language": "tagalog", "technical_terms_preserved": ["password", "reset"]}
- "Unsaon nako i-check ang akong balance?" → {"detected_language": "cebuano", "is_english": false, "english_query": "How do I check my balance?", "response_language": "cebuano", "technical_terms_preserved": ["balance", "check"]}
- "Hello, need help po" → {"detected_language": "taglish", "is_english": false, "english_query": "Hello, I need help", "response_language": "taglish", "technical_terms_preserved": []}
- "What is my account status?" → {"detected_language": "english", "is_english": true, "english_query": "What is my account status?", "response_language": "english", "technical_terms_preserved": ["account", "status"]}"""

    # Filipino/Cebuano/Ilocano markers for quick language detection
    FILIPINO_MARKERS = [
        # Pronouns and particles
        'ako', 'ko', 'nako', 'mo', 'niya', 'namin', 'natin', 'nila',
        'ang', 'ng', 'sa', 'mga', 'na', 'pa', 'ba', 'po', 'opo', 'naman',
        # Question words (Tagalog)
        'paano', 'saan', 'kailan', 'sino', 'ano', 'bakit', 'magkano',
        # Question words (Cebuano)
        'unsaon', 'asa', 'kanus-a', 'kinsa', 'unsa', 'ngano', 'pila',
        # Common words (Tagalog)
        'kumusta', 'salamat', 'paki', 'pakiusap', 'gusto', 'kailangan',
        'pwede', 'hindi', 'oo', 'wala', 'meron', 'yung', 'yun', 'dito', 'doon',
        # Common words (Cebuano)
        'kamusta', 'salamat', 'palihug', 'gusto', 'kinahanglan',
        'mahimo', 'dili', 'oo', 'wala', 'naa', 'kana', 'diri', 'didto',
        # Common words (Ilocano)
        'ania', 'adda', 'awan', 'saan', 'daytoy', 'daydiay',
        # Verbs markers
        'mag', 'nag', 'pag', 'um', 'in', 'ma', 'i', 'ipa', 'maka', 'naka'
    ]

    def __init__(self):
        """Initialize the query preprocessor."""
        self._llm_service = None
        self._redis = None

    @property
    def llm_service(self):
        """Lazy load LLM service to avoid circular imports."""
        if self._llm_service is None:
            from app.services.llm_service import get_llm_service
            self._llm_service = get_llm_service()
        return self._llm_service

    @property
    def redis(self):
        """Lazy load Redis client."""
        if self._redis is None:
            from app.utils.redis import get_redis
            self._redis = get_redis()
        return self._redis

    @property
    def cache_enabled(self) -> bool:
        """Check if translation cache is available."""
        return self.redis is not None

    def _get_cache_key(self, query: str) -> str:
        """Generate cache key for translation."""
        normalized = query.lower().strip()
        return f"translate:{hashlib.md5(normalized.encode()).hexdigest()[:16]}"

    def _is_likely_english(self, query: str) -> bool:
        """
        Quick heuristic check to skip AI call for obvious English queries.

        Returns True if query appears to be pure English.
        This saves ~70% of translation API calls.
        """
        query_lower = query.lower()
        words = query_lower.split()

        # If any Filipino/Cebuano marker found, not pure English
        for marker in self.FILIPINO_MARKERS:
            if marker in words:
                logger.debug(f"Filipino marker detected: '{marker}'")
                return False

        # Additional check: if query contains common Filipino sentence structures
        # "ko", "mo", "niya" at end of phrases
        if query_lower.endswith(' ko') or query_lower.endswith(' mo'):
            return False

        return True

    def _extract_json(self, response: str) -> str:
        """
        Extract JSON from LLM response, handling markdown code blocks.

        LLMs often wrap JSON in ```json ... ``` blocks.
        """
        response = response.strip()

        # Try to extract from markdown code block
        if response.startswith('```'):
            # Find the end of the first line (```json or ```)
            first_newline = response.find('\n')
            if first_newline != -1:
                # Find the closing ```
                end_block = response.rfind('```')
                if end_block > first_newline:
                    response = response[first_newline + 1:end_block].strip()

        return response

    async def normalize_query(self, query: str) -> Dict[str, Any]:
        """
        Detect language and translate to English if needed.

        Args:
            query: User's original query in any supported language

        Returns:
            Dict with:
            - detected_language: The detected language
            - is_english: Whether the query is in English
            - english_query: The English translation (or original if English)
            - response_language: Language to use in response
            - technical_terms_preserved: List of technical terms kept as-is
            - cached: Whether result came from cache
        """
        # Check translation cache first
        if self.cache_enabled:
            cache_key = self._get_cache_key(query)
            try:
                cached = self.redis.get(cache_key)
                if cached:
                    result = json.loads(cached)
                    result['cached'] = True
                    logger.info(f"Translation cache hit for query")
                    return result
            except Exception as e:
                logger.warning(f"Translation cache read error: {e}")

        # Quick check: if query looks English, skip AI call
        if self._is_likely_english(query):
            result = {
                "detected_language": "english",
                "is_english": True,
                "english_query": query,
                "response_language": "english",
                "technical_terms_preserved": [],
                "cached": False
            }
            await self._cache_result(query, result)
            logger.info("Query detected as English (heuristic)")
            return result

        # Use Gemini Flash-Lite for detection + translation (cheapest tier)
        try:
            response = await self.llm_service.simple_response(
                message=query,
                system_prompt=self.SYSTEM_PROMPT,
                max_tokens=500,
                temperature=0.1  # Low temperature for consistent translations
            )

            # Extract JSON from response (handles markdown code blocks)
            json_str = self._extract_json(response)

            # Parse JSON response
            result = json.loads(json_str)
            result['cached'] = False

            logger.info(
                f"Query translated: {result.get('detected_language')} -> english"
            )

        except json.JSONDecodeError as e:
            logger.warning(f"Translation JSON parse error: {e}")
            # Fallback: treat as English if parsing fails
            result = {
                "detected_language": "unknown",
                "is_english": True,
                "english_query": query,
                "response_language": "english",
                "technical_terms_preserved": [],
                "cached": False,
                "parse_error": True
            }
        except Exception as e:
            logger.error(f"Translation error: {e}")
            # Fallback: treat as English on any error
            result = {
                "detected_language": "unknown",
                "is_english": True,
                "english_query": query,
                "response_language": "english",
                "technical_terms_preserved": [],
                "cached": False,
                "error": str(e)
            }

        # Cache result
        await self._cache_result(query, result)

        return result

    async def _cache_result(self, query: str, result: Dict[str, Any]) -> None:
        """Cache translation result in Redis."""
        if not self.cache_enabled:
            return

        try:
            cache_key = self._get_cache_key(query)
            # Remove 'cached' flag before storing
            cache_data = {k: v for k, v in result.items() if k != 'cached'}
            self.redis.setex(
                cache_key,
                self.TRANSLATION_CACHE_TTL,
                json.dumps(cache_data)
            )
            logger.debug(f"Translation cached: {cache_key}")
        except Exception as e:
            logger.warning(f"Translation cache write error: {e}")

    def get_response_instruction(self, normalized: Dict[str, Any]) -> str:
        """
        Generate system prompt instruction for response language.

        Args:
            normalized: Result from normalize_query()

        Returns:
            String to append to system prompt
        """
        lang = normalized.get('response_language', 'english')
        detected = normalized.get('detected_language', 'english')

        if lang == 'english':
            return ""

        # Map language codes to natural names
        lang_names = {
            'tagalog': 'Tagalog (Filipino)',
            'cebuano': 'Cebuano (Bisaya)',
            'ilocano': 'Ilocano',
            'hiligaynon': 'Hiligaynon (Ilonggo)',
            'bicolano': 'Bicolano',
            'taglish': 'Taglish (mixed Tagalog and English)',
            'bislish': 'Bislish (mixed Bisaya and English)'
        }

        lang_name = lang_names.get(lang, lang.title())

        return f"""
IMPORTANT LANGUAGE INSTRUCTION:
The user's query was in {lang_name}.
You MUST respond in {lang_name}.
Use natural, conversational {lang_name}.
Technical terms (BIR, SSS, PhilHealth, Pag-IBIG, password, email, account, etc.) can remain in English.
Do NOT respond in English unless the user wrote in English."""


# Singleton instance
_query_preprocessor: Optional[QueryPreprocessor] = None


def get_query_preprocessor() -> QueryPreprocessor:
    """Get the query preprocessor singleton."""
    global _query_preprocessor
    if _query_preprocessor is None:
        _query_preprocessor = QueryPreprocessor()
    return _query_preprocessor
