from typing import List, Optional
from sqlalchemy.orm import Session
from app.models.application import Application


class ApplicationRepository:
    """Repository for querying and managing job applications in the database."""

    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, application_id: int) -> Optional[Application]:
        return self.db.query(Application).filter(Application.id == application_id).first()

    def get_by_job(self, job_id: int, skip: int = 0, limit: int = 50) -> List[Application]:
        return (
            self.db.query(Application)
            .filter(Application.job_id == job_id)
            .offset(skip)
            .limit(limit)
            .all()
        )