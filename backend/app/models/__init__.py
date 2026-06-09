"""
Database models package

Exports all models for easy import:
- User: User authentication and profile
- Document: Document processing tracking
"""

from .user import User, UserRole
from .document import Document, DocumentStatus

__all__ = [
    'User',
    'UserRole',
    'Document',
    'DocumentStatus',
]

