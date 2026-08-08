from typing import List, Optional
from sqlalchemy.orm import Session
from app.models.job import Job
from app.schemas.job import JobCreate, JobUpdate


class JobRepository:
    def __init__(self, db: Session):
        """
        Initialize JobRepository with an active SQLAlchemy database session.
        This enables proper dependency injection throughout the service layer.
        """
        self.db = db

    def get_by_id(self, job_id: int) -> Optional[Job]:
        """
        Retrieve a single job posting by its primary key ID.
        """
        return self.db.query(Job).filter(Job.id == job_id).first()

    def get_filtered(
        self,
        search: Optional[str] = None,
        location: Optional[str] = None,
        is_remote: Optional[bool] = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[Job]:
        """
        Query database with optional search, location, and remote filters.
        """
        query = self.db.query(Job)

        if search:
            search_filter = f"%{search}%"
            query = query.filter(
                (Job.title.ilike(search_filter)) | (Job.description.ilike(search_filter))
            )

        if location:
            query = query.filter(Job.location.ilike(f"%{location}%"))

        if is_remote is not None:
            if is_remote:
                query = query.filter(Job.location.ilike("%remote%"))
            else:
                query = query.filter(~Job.location.ilike("%remote%"))

        return query.offset(skip).limit(limit).all()

    def create(self, job_in: JobCreate) -> Job:
        """
        Directly communicate with the database to insert and commit a new Job record.
        """
        db_job = Job(**job_in.model_dump())
        self.db.add(db_job)
        self.db.commit()
        self.db.refresh(db_job)
        return db_job

    def update(self, job_id: int, job_in: JobUpdate) -> Optional[Job]:
        """
        Update existing job details in the database.
        """
        db_job = self.get_by_id(job_id)
        if not db_job:
            return None

        update_data = job_in.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_job, key, value)

        self.db.commit()
        self.db.refresh(db_job)
        return db_job

    def delete(self, job_id: int) -> bool:
        """
        Delete a job listing by ID.
        """
        db_job = self.get_by_id(job_id)
        if not db_job:
            return False

        self.db.delete(db_job)
        self.db.commit()
        return True