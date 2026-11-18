"""
Models package — import all models here so Alembic can discover them.
"""

from app.db.base import Base
from app.models.bookmark import Bookmark
from app.models.session import Judgment, ResearchSession, ResearchStatus, UploadedDocument
from app.models.statute import Act, Provision, SectionMapping
from app.models.user import PracticeArea, SubscriptionPlan, User

__all__ = [
    "Base",
    "User",
    "PracticeArea",
    "SubscriptionPlan",
    "ResearchSession",
    "ResearchStatus",
    "UploadedDocument",
    "Judgment",
    "Bookmark",
    "Act",
    "Provision",
    "SectionMapping",
]
