import asyncio
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from pydantic_ai.exceptions import ModelUnavailableError

from app.core.dependencies import (
    get_agent_repository,
    get_application_repository,
    get_current_user,
    get_job_repository,
)
from app.models.user import User
from app.repositories.agent_repository import AgentRepository
from app.repositories.application import ApplicationRepository
from app.repositories.job_repository import JobRepository
from app.services.recruiter_agent import AgentDeps, AgentResponseSchema, recruiter_agent

router = APIRouter(tags=["AI Agent"])


class AgentChatRequest(BaseModel):
    """Request payload for conversing with the AI recruiter agent."""

    session_id: str = Field(default="default-session", description="Conversation session identifier")
    message: str = Field(..., min_length=1, description="Prompt or instruction for the AI agent")


class ConfirmActionRequest(BaseModel):
    """Request payload for confirming a human-in-the-loop critical action."""

    action: str = Field(..., description="Confirmed action string, e.g. 'DELETE_JOB:4'")


async def _run_agent_with_retry(prompt: str, deps: AgentDeps, max_retries: int = 3):
    """Retry transient 503 model unavailability errors before failing the request."""
    for attempt in range(1, max_retries + 1):
        try:
            return await recruiter_agent.run(prompt, deps=deps)
        except ModelUnavailableError:
            if attempt == max_retries:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="AI model is temporarily experiencing high demand. Please try again in a moment.",
                )
            await asyncio.sleep(1.5 * attempt)


@router.post("/chat", response_model=AgentResponseSchema)
async def chat_with_agent(
    payload: AgentChatRequest,
    job_repo: JobRepository = Depends(get_job_repository),
    app_repo: ApplicationRepository = Depends(get_application_repository),
    agent_repo: AgentRepository = Depends(get_agent_repository),
    current_user: User = Depends(get_current_user),
):
    """Send a message to the AI recruiter agent with persistent session memory and tools."""
    history_records = agent_repo.get_session_history(
        user_id=current_user.id,
        session_id=payload.session_id,
        limit=8,
    )
    history_text = "\n".join(f"{msg.role.upper()}: {msg.content}" for msg in history_records)

    prompt = (
        f"Conversation history:\n{history_text}\n\nCurrent user message: {payload.message}"
        if history_text
        else payload.message
    )

    deps = AgentDeps(
        job_repo=job_repo,
        app_repo=app_repo,
        current_user_id=current_user.id,
        user_role=current_user.role,
    )
    result = await _run_agent_with_retry(prompt, deps=deps)
    output: AgentResponseSchema = result.output

    agent_repo.save_message(current_user.id, payload.session_id, "user", payload.message)
    agent_repo.save_message(current_user.id, payload.session_id, "assistant", output.reply)

    return output


@router.post("/confirm-action")
def confirm_agent_action(
    payload: ConfirmActionRequest,
    job_repo: JobRepository = Depends(get_job_repository),
    current_user: User = Depends(get_current_user),
):
    """Execute a critical action only after explicit human confirmation."""
    if current_user.role not in ["admin", "recruiter"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to execute this action.",
        )

    if payload.action.startswith("DELETE_JOB:"):
        try:
            job_id = int(payload.action.split(":", maxsplit=1)[1])
        except (IndexError, ValueError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid job deletion action format.",
            )

        deleted = job_repo.delete(job_id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Job listing with ID {job_id} not found.",
            )
        return {
            "status": "success",
            "message": f"Job listing with ID {job_id} has been deleted after confirmation.",
        }

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Unsupported action.",
    )