"""
AI services package — OpenAI-compatible LLM providers with tool calling and failover.
"""

from app.services.ai.base import (
    AIProvider,
    AIRequest,
    AIResponse,
    ChatMessage,
    TokenUsage,
    ToolCall,
    ToolSpec,
)
from app.services.ai.chained_provider import ChainedAIProvider
from app.services.ai.exceptions import (
    AIAuthenticationError,
    AIException,
    AIProviderError,
    AIRateLimitError,
    AISchemaParseError,
    AITimeoutError,
    AIUnavailableError,
)
from app.services.ai.factory import create_ai_provider, get_ai_provider, reset_ai_provider_cache
from app.services.ai.openai_compatible import OpenAICompatibleProvider

__all__ = [
    "AIAuthenticationError",
    "AIException",
    "AIProvider",
    "AIProviderError",
    "AIRateLimitError",
    "AIRequest",
    "AIResponse",
    "AISchemaParseError",
    "AITimeoutError",
    "AIUnavailableError",
    "ChainedAIProvider",
    "ChatMessage",
    "OpenAICompatibleProvider",
    "TokenUsage",
    "ToolCall",
    "ToolSpec",
    "create_ai_provider",
    "get_ai_provider",
    "reset_ai_provider_cache",
]
