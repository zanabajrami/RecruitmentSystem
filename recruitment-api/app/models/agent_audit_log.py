from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from app.database.base_model import Base

class AgentAuditLog(Base):
    __tablename__ = "agent_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    actor_role = Column(String(50), nullable=False)
    session_id = Column(String(100), nullable=True, index=True)
    thread_id = Column(String(200), nullable=True, index=True)
    action = Column(String(100), nullable=False, index=True)
    status = Column(String(30), nullable=False)  # requested | executed | rejected | failed
    details = Column(Text, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )