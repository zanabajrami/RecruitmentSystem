from sqlalchemy.orm import Session

from app.models.agent_audit_log import AgentAuditLog


class AgentAuditRepository:
    def __init__(self, db: Session):
        self.db = db

    def create_log(
        self,
        *,
        actor_user_id: int,
        actor_role: str,
        action: str,
        status: str,
        session_id: str | None = None,
        thread_id: str | None = None,
        details: str | None = None,
    ) -> AgentAuditLog:
        log = AgentAuditLog(
            actor_user_id=actor_user_id,
            actor_role=actor_role,
            session_id=session_id,
            thread_id=thread_id,
            action=action,
            status=status,
            details=details,
        )
        self.db.add(log)
        self.db.commit()
        self.db.refresh(log)
        return log