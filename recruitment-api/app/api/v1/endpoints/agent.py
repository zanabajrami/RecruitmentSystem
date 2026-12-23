from datetime import datetime
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from pydantic_ai.exceptions import ModelUnavailableError

from app.core.dependencies import (
    get_agent_audit_repository,
    get_agent_repository,
    get_application_repository,
    get_current_user,
    get_job_repository,
)
from app.models.user import User
from app.repositories.agent_audit_repository import AgentAuditRepository
from app.repositories.agent_repository import AgentRepository
from app.repositories.application import ApplicationRepository
from app.repositories.job_repository import JobRepository
from app.services.recruiter_agent import AgentDeps, AgentResponseSchema
from app.services.recruiter_graph import run_recruiter_graph

router = APIRouter(tags=["AI Agent"])


class AgentChatRequest(BaseModel):
    """Request payload for conversing with the AI recruiter agent."""

    session_id: str = Field(default="default-session", description="Conversation session identifier")
    message: str = Field(..., min_length=1, description="Prompt or instruction for the AI agent")


class ConfirmActionRequest(BaseModel):
    """Request payload for confirming or rejecting a human-in-the-loop critical action."""

    action: str = Field(..., description="Action string, e.g. 'DELETE_JOB:4'")
    session_id: Optional[str] = Field(default=None, description="Optional session identifier for audit trail")
    decision: Literal["confirm", "reject"] = Field(
        default="confirm",
        description="Whether to execute ('confirm') or cancel ('reject') the pending action",
    )


class AuditLogResponse(BaseModel):
    """Serialized audit log entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_user_id: int
    actor_role: str
    session_id: Optional[str] = None
    thread_id: Optional[str] = None
    action: str
    status: str
    details: Optional[str] = None
    created_at: datetime


@router.post("/chat", response_model=AgentResponseSchema)
async def chat_with_agent(
    payload: AgentChatRequest,
    job_repo: JobRepository = Depends(get_job_repository),
    app_repo: ApplicationRepository = Depends(get_application_repository),
    agent_repo: AgentRepository = Depends(get_agent_repository),
    current_user: User = Depends(get_current_user),
):
    """Send a message to the AI recruiter agent backed by LangGraph + Supabase memory."""
    deps = AgentDeps(
        job_repo=job_repo,
        app_repo=app_repo,
        current_user_id=current_user.id,
        user_role=current_user.role,
    )

    try:
        output = await run_recruiter_graph(
            user_id=current_user.id,
            session_id=payload.session_id,
            message=payload.message,
            deps=deps,
        )
    except ModelUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI model is temporarily experiencing high demand. Please try again in a moment.",
        )

    # Keep MySQL audit/history log in sync
    agent_repo.save_message(current_user.id, payload.session_id, "user", payload.message)
    agent_repo.save_message(current_user.id, payload.session_id, "assistant", output.reply)

    return output


@router.post("/confirm-action")
def confirm_agent_action(
    payload: ConfirmActionRequest,
    job_repo: JobRepository = Depends(get_job_repository),
    audit_repo: AgentAuditRepository = Depends(get_agent_audit_repository),
    current_user: User = Depends(get_current_user),
):
    """Execute or reject a critical action after explicit human confirmation."""
    role_value = getattr(current_user.role, "value", current_user.role)
    thread_id = (
        f"user:{current_user.id}:session:{payload.session_id}"
        if payload.session_id
        else None
    )

    if role_value not in ["admin", "recruiter"]:
        audit_repo.create_log(
            actor_user_id=current_user.id,
            actor_role=str(role_value),
            action=payload.action,
            status="rejected",
            session_id=payload.session_id,
            thread_id=thread_id,
            details="Insufficient permissions to execute this action.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to execute this action.",
        )

    if payload.decision == "reject":
        audit_repo.create_log(
            actor_user_id=current_user.id,
            actor_role=str(role_value),
            action=payload.action,
            status="rejected",
            session_id=payload.session_id,
            thread_id=thread_id,
            details="Cancelled by user after HITL confirmation prompt.",
        )
        return {
            "status": "rejected",
            "message": f"Action '{payload.action}' was cancelled without changes.",
        }

    if not payload.action.startswith("DELETE_JOB:"):
        audit_repo.create_log(
            actor_user_id=current_user.id,
            actor_role=str(role_value),
            action=payload.action,
            status="failed",
            session_id=payload.session_id,
            thread_id=thread_id,
            details="Unsupported action.",
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported action.",
        )

    raw_id = payload.action.split(":", maxsplit=1)[1].strip()
    if not raw_id.isdigit() or int(raw_id) <= 0:
        audit_repo.create_log(
            actor_user_id=current_user.id,
            actor_role=str(role_value),
            action=payload.action,
            status="failed",
            session_id=payload.session_id,
            thread_id=thread_id,
            details="Invalid job deletion action format.",
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid job deletion action format.",
        )

    job_id = int(raw_id)
    job = job_repo.get_by_id(job_id)
    if not job:
        audit_repo.create_log(
            actor_user_id=current_user.id,
            actor_role=str(role_value),
            action=payload.action,
            status="failed",
            session_id=payload.session_id,
            thread_id=thread_id,
            details=f"Job listing with ID {job_id} not found.",
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job listing with ID {job_id} not found.",
        )

    deleted = job_repo.delete(job_id)
    if not deleted:
        audit_repo.create_log(
            actor_user_id=current_user.id,
            actor_role=str(role_value),
            action=payload.action,
            status="failed",
            session_id=payload.session_id,
            thread_id=thread_id,
            details=f"Failed to delete job listing with ID {job_id}.",
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job listing with ID {job_id} not found.",
        )

    audit_repo.create_log(
        actor_user_id=current_user.id,
        actor_role=str(role_value),
        action=payload.action,
        status="executed",
        session_id=payload.session_id,
        thread_id=thread_id,
        details=f"Deleted job listing with ID {job_id}.",
    )
    return {
        "status": "success",
        "message": f"Job listing with ID {job_id} has been deleted after confirmation.",
    }


@router.get("/audit-logs", response_model=List[AuditLogResponse])
def get_audit_logs(
    actor_user_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    session_id: Optional[str] = None,
    limit: int = 50,
    audit_repo: AgentAuditRepository = Depends(get_agent_audit_repository),
    current_user: User = Depends(get_current_user),
):
    """List agent audit logs (admin only)."""
    role_value = getattr(current_user.role, "value", current_user.role)
    if role_value != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin can view all agent audit logs.",
        )

    return audit_repo.list_logs(
        actor_user_id=actor_user_id,
        status=status_filter,
        session_id=session_id,
        limit=limit,
    )


@router.get("/audit-logs/me", response_model=List[AuditLogResponse])
def get_my_audit_logs(
    limit: int = 50,
    audit_repo: AgentAuditRepository = Depends(get_agent_audit_repository),
    current_user: User = Depends(get_current_user),
):
    """List agent audit logs for the authenticated user."""
    return audit_repo.list_by_user(actor_user_id=current_user.id, limit=limit)