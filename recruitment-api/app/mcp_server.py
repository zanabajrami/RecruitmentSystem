from mcp.server.mcpserver import MCPServer

from app.database.session import SessionLocal
from app.repositories.application import ApplicationRepository
from app.repositories.job_repository import JobRepository

mcp = MCPServer("Recruitment API MCP")


@mcp.tool()
def search_jobs(
    keyword: str | None = None,
    location: str | None = None,
    is_remote: bool | None = None,
) -> str:
    """Search active job postings from MySQL."""
    with SessionLocal() as db:
        repo = JobRepository(db)
        jobs = repo.get_filtered(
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


@mcp.tool()
def get_job_applications(job_id: int) -> str:
    """Read applications for a specific job ID from MySQL."""
    with SessionLocal() as db:
        repo = ApplicationRepository(db)
        if not hasattr(repo, "get_by_job"):
            return f"Application lookup is not available for Job ID {job_id}."
        apps = repo.get_by_job(job_id)
        if not apps:
            return f"No applications found for Job ID {job_id}."
        return "\n".join(
            f"- App ID {a.id} | User ID {a.user_id} | Status: {a.status}"
            for a in apps
        )


if __name__ == "__main__":
    mcp.run(transport="stdio")