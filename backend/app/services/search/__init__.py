"""
Indian Kanoon Search & Retrieval Service package.
"""

from app.services.search.exceptions import (
    KanoonAPIError,
    KanoonException,
    KanoonNotFoundError,
    KanoonRateLimitError,
    KanoonTimeoutError,
)
from app.services.search.kanoon_service import (
    IndianKanoonService,
    KanoonDocument,
    KanoonParagraph,
    KanoonSearchResult,
)


def get_kanoon_service() -> IndianKanoonService:
    """FastAPI dependency yielding IndianKanoonService instance."""
    return IndianKanoonService()


__all__ = [
    "IndianKanoonService",
    "KanoonAPIError",
    "KanoonDocument",
    "KanoonException",
    "KanoonNotFoundError",
    "KanoonParagraph",
    "KanoonRateLimitError",
    "KanoonSearchResult",
    "KanoonTimeoutError",
    "get_kanoon_service",
]
