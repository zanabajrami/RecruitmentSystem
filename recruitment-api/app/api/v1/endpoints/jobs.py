from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status, HTTPException
from app.schemas.job import JobCreate, JobResponse, JobUpdate
from app.services.job_service import JobService
from app.core.dependencies import get_job_service, require_roles
from app.models.user import User

router = APIRouter(tags=["Jobs"])


@router.post("/", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def create_job(
    job_in: JobCreate,
    job_service: JobService = Depends(get_job_service),
    current_user: User = Depends(require_roles(["admin", "recruiter"]))
):
    """
    Create a new job posting.
    Restricted to Admin and Recruiter roles.
    """
    return await job_service.create_new_job(job_in)


@router.get("/", response_model=List[JobResponse])
async def read_jobs(
    search: Optional[str] = Query(None, description="Filter jobs by title or description keyword"),
    location: Optional[str] = Query(None, description="Filter jobs by city or country"),
    is_remote: Optional[bool] = Query(None, description="Filter jobs by remote work status"),
    skip: int = Query(0, ge=0, description="Number of records to skip for pagination"),
    limit: int = Query(100, ge=1, le=100, description="Maximum number of records to return"),
    job_service: JobService = Depends(get_job_service)
):
    """
    Retrieve a paginated and optionally filtered list of active job listings.
    Public endpoint available to all users.
    """
    search_clean = search.strip() if search and search.strip() else None
    location_clean = location.strip() if location and location.strip() else None

    return await job_service.get_filtered_jobs(
        search=search_clean,
        location=location_clean,
        is_remote=is_remote,
        skip=skip,
        limit=limit
    )


@router.get("/{job_id}", response_model=JobResponse)
async def read_job(
    job_id: int,
    job_service: JobService = Depends(get_job_service)
):
    """
    Retrieve details of a single job listing by its ID.
    """
    job = await job_service.get_job_by_id(job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job listing with ID {job_id} not found."
        )
    return job


@router.patch("/{job_id}", response_model=JobResponse)
async def update_job(
    job_id: int,
    job_in: JobUpdate,
    job_service: JobService = Depends(get_job_service),
    current_user: User = Depends(require_roles(["admin", "recruiter"]))
):
    """
    Update details, requirements, or salary for an existing job listing.
    Restricted to Admin and Recruiter roles.
    """
    updated_job = await job_service.update_job(job_id, job_in)
    if not updated_job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job listing with ID {job_id} not found."
        )
    return updated_job


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(
    job_id: int,
    job_service: JobService = Depends(get_job_service),
    current_user: User = Depends(require_roles(["admin", "recruiter"]))
):
    """
    Permanently remove a job listing from the system.
    Restricted to Admin and Recruiter roles.
    """
    success = job_service.delete_job(job_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job listing with ID {job_id} not found or cannot be deleted."
        )
    return None