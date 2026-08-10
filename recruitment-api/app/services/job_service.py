from typing import List, Optional
from app.schemas.job import JobCreate, JobUpdate
from app.repositories.job_repository import JobRepository
from app.services.currency import CurrencyService
from app.models.job import Job


class JobService:
    def __init__(self, job_repo: JobRepository):
        """
        Initialize JobService with dependency injection of the repository.
        """
        self.job_repo = job_repo

    async def _attach_converted_salaries(self, jobs: List[Job]) -> List[Job]:
        rates = await CurrencyService.get_exchange_rates()
        for job in jobs:
            job.converted_salaries = CurrencyService.clean_and_convert_salary(job.salary, rates)
        return jobs

    async def create_new_job(self, job_in: JobCreate) -> Job:
        db_job = self.job_repo.create(job_in)
        rates = await CurrencyService.get_exchange_rates()
        db_job.converted_salaries = CurrencyService.clean_and_convert_salary(db_job.salary, rates)
        return db_job

    async def get_filtered_jobs(
        self,
        search: Optional[str] = None,
        location: Optional[str] = None,
        is_remote: Optional[bool] = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[Job]:
        jobs = self.job_repo.get_filtered(
            search=search,
            location=location,
            is_remote=is_remote,
            skip=skip,
            limit=limit
        )
        return await self._attach_converted_salaries(jobs)

    async def get_job_by_id(self, job_id: int) -> Optional[Job]:
        job = self.job_repo.get_by_id(job_id)
        if job:
            rates = await CurrencyService.get_exchange_rates()
            job.converted_salaries = CurrencyService.clean_and_convert_salary(job.salary, rates)
        return job

    async def update_job(self, job_id: int, job_in: JobUpdate) -> Optional[Job]:
        updated_job = self.job_repo.update(job_id, job_in)
        if updated_job:
            rates = await CurrencyService.get_exchange_rates()
            updated_job.converted_salaries = CurrencyService.clean_and_convert_salary(updated_job.salary, rates)
        return updated_job

    def delete_job(self, job_id: int) -> bool:
        return self.job_repo.delete(job_id)