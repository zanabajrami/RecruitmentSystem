from typing import List
from sqlalchemy.orm import Session
from app.models.agent_message import AgentMessage


class AgentRepository:
    """Repository responsible for persisting and retrieving AI agent chat history."""

    def __init__(self, db: Session):
        self.db = db

    def save_message(self, user_id: int, session_id: str, role: str, content: str) -> AgentMessage:
        """Persist a single message for a user and session."""
        message = AgentMessage(
            user_id=user_id,
            session_id=session_id,
            role=role,
            content=content,
        )
        self.db.add(message)
        self.db.commit()
        self.db.refresh(message)
        return message

    def get_session_history(self, user_id: int, session_id: str, limit: int = 10) -> List[AgentMessage]:
        """Retrieve the most recent messages in chronological order for a given session."""
        messages = (
            self.db.query(AgentMessage)
            .filter(AgentMessage.user_id == user_id, AgentMessage.session_id == session_id)
            .order_by(AgentMessage.created_at.desc())
            .limit(limit)
            .all()
        )
        return list(reversed(messages))