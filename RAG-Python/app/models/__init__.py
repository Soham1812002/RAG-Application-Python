"""ORM models.

Importing this package registers every model on ``Base.metadata`` so Alembic
autogenerate and test schema creation can see the full schema.
"""

from app.models.chat import ChatMessage, ChatSession, MessageRole
from app.models.document import Document, DocumentChunk

__all__ = ["ChatMessage", "ChatSession", "Document", "DocumentChunk", "MessageRole"]
