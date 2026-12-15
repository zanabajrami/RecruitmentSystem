from dataclasses import dataclass
from typing import List, Optional
from pydantic import BaseModel, Field
from pydantic_ai import Agent, RunContext
from pydantic_ai.models.google import GoogleModel
from pydantic_ai.providers.google import GoogleProvider

from app.core.config import settings
from app.repositories.application import ApplicationRepository
from app.repositories.job_repository import JobRepository


@dataclass
class AgentDeps:
    """Dependencies injected into agent tool executions per request."""

    job_repo: JobRepository
    app_repo: ApplicationRepository
    current_user_id: int
    user_role: str


class AgentResponseSchema(BaseModel):
    """Structured output schema returned by the recruiter AI agent."""

    reply: str = Field(description="Clear and professional response for the recruiter")
    referenced_ids: List[int] = Field(
        default_factory=list,
        description="IDs of jobs or applications referenced during tool calls",
    )
    requires_confirmation: bool = Field(
        default=False,
        description="True when a critical action requires human confirmation before execution",
    )
    pending_action: Optional[str] = Field(
        default=None,
        description="Action identifier awaiting confirmation, e.g. 'DELETE_JOB:4'",
    )


def _build_gemini_model() -> GoogleModel:
    """Initialize the Google Gemini model using configuration from settings."""
    provider = GoogleProvider(api_key=settings.GEMINI_API_KEY)
    return GoogleModel(settings.GEMINI_MODEL, provider=provider)


recruiter_agent = Agent(
    model=_build_gemini_model(),
    deps_type=AgentDeps,
    output_type=AgentResponseSchema,
    system_prompt=(
        "You are a Senior Technical Recruiter Assistant for the Recruitment API system. "
        "Always use your available tools to query real data from the database before answering. "
        "Never fabricate jobs, candidates, or application statuses. "
        "SAFETY GUARDRAIL: If the user asks to delete a job posting, never delete it directly. "
        "Instead, call 'prepare_job_deletion', set 'requires_confirmation=True', "
        "and ask the user for explicit confirmation."
    ),
)


@recruiter_agent.tool
def search_jobs_tool(
    ctx: RunContext[AgentDeps],
    keyword: Optional[str] = None,
    location: Optional[str] = None,
    is_remote: Optional[bool] = None,
) -> str:
    """Search active job postings by keyword, location, or remote work status."""
    jobs = ctx.deps.job_repo.get_filtered(
        search=keyword,
        location=location,
        is_remote=is_remote,
        limit=10,
    )
    if not jobs:
        return "No matching job postings found."

    return "\n".join(
        f"- Job ID {job.id}: {job.title} | Location: {job.location} | Salary: {job.salary}"
        for job in jobs
    )


@recruiter_agent.tool
def get_job_applications_tool(ctx: RunContext[AgentDeps], job_id: int) -> str:
    """Retrieve applications associated with a specific job ID."""
    if not hasattr(ctx.deps.app_repo, "get_by_job"):
        return f"Application lookup method is not available for Job ID {job_id}."

    applications = ctx.deps.app_repo.get_by_job(job_id)
    if not applications:
        return f"No applications found for Job ID {job_id}."

    rows = []
    for application in applications:
        score_info = (
            f" | AI Match Score: {application.ai_match_score}"
            if application.ai_match_score
            else ""
        )
        exp_info = (
            f" | Experience: {application.experience_years} yrs"
            if application.experience_years is not None
            else ""
        )
        rows.append(
            f"- Application ID {application.id} | User ID: {application.user_id} | "
            f"Status: {application.status}{score_info}{exp_info}"
        )

    return "\n".join(rows)


@recruiter_agent.tool
def prepare_job_deletion(ctx: RunContext[AgentDeps], job_id: int) -> str:
    """Validate permissions and prepare a human-in-the-loop confirmation prompt for job deletion."""
    if ctx.deps.user_role not in ["admin", "recruiter"]:
        return "PERMISSION DENIED: User does not have 'admin' or 'recruiter' role."

    job = ctx.deps.job_repo.get_by_id(job_id)
    if not job:
        return f"Job posting with ID {job_id} was not found."

    return (
        f"Job '{job.title}' (ID: {job.id}, Location: {job.location}) is ready for deletion. "
        f"Request explicit confirmation from the user for action DELETE_JOB:{job.id}."
    )