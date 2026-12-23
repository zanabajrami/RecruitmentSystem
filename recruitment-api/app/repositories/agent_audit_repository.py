from typing import List, Optional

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

    def list_logs(
        self,
        *,
        actor_user_id: Optional[int] = None,
        status: Optional[str] = None,
        session_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[AgentAuditLog]:
        query = self.db.query(AgentAuditLog)

        if actor_user_id is not None:
            query = query.filter(AgentAuditLog.actor_user_id == actor_user_id)
        if status:
            query = query.filter(AgentAuditLog.status == status)
        if session_id:
            query = query.filter(AgentAuditLog.session_id == session_id)

        bounded_limit = min(max(limit, 1), 200)
        return query.order_by(AgentAuditLog.id.desc()).limit(bounded_limit).all()

    def list_by_user(self, actor_user_id: int, limit: int = 50) -> List[AgentAuditLog]:
        return self.list_logs(actor_user_id=actor_user_id, limit=limit)