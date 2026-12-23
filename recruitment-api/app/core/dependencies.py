from typing import Generator, List, Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import verify_token
from app.database.session import SessionLocal
from app.models.user import User
from app.repositories.agent_repository import AgentRepository
from app.repositories.application import ApplicationRepository
from app.repositories.job_repository import JobRepository
from app.repositories.user import UserRepository
from app.services.ai_service import AIService
from app.services.job_service import JobService
from app.services.user_service import UserService
from app.repositories.agent_audit_repository import AgentAuditRepository

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    payload = verify_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token i pavlefshëm ose i skaduar.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    sub = payload.get("sub")
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token i pavlefshëm.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_repo = UserRepository(db)
    user: Optional[User] = None

    if isinstance(sub, str) and "@" in sub:
        user = user_repo.get_by_email(email=sub)
    else:
        try:
            user = user_repo.get_by_id(user_id=int(sub))
        except (TypeError, ValueError):
            user = user_repo.get_by_email(email=str(sub))

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Përdoruesi nuk u gjet ose token-i është i pavlefshëm.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


class RoleChecker:
    def __init__(self, allowed_roles: List[str]):
        self.allowed_roles = allowed_roles

    def __call__(self, current_user: User = Depends(get_current_user)):
        if current_user.role not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Nuk keni leje për të kryer këtë veprim.",
            )
        return current_user


def require_roles(allowed_roles: List[str]):
    """Helper dependency function for role-based authorization."""
    return RoleChecker(allowed_roles)


def get_job_repository(db: Session = Depends(get_db)) -> JobRepository:
    return JobRepository(db)


def get_job_service(repo: JobRepository = Depends(get_job_repository)) -> JobService:
    return JobService(repo)


def get_user_repository(db: Session = Depends(get_db)) -> UserRepository:
    return UserRepository(db)


def get_user_service(repo: UserRepository = Depends(get_user_repository)) -> UserService:
    return UserService(repo)


def get_application_repository(db: Session = Depends(get_db)) -> ApplicationRepository:
    """Provide an ApplicationRepository instance bound to the current DB session."""
    return ApplicationRepository(db)


def get_agent_repository(db: Session = Depends(get_db)) -> AgentRepository:
    """Provide an AgentRepository instance bound to the current DB session."""
    return AgentRepository(db)


def get_ai_service(db: Session = Depends(get_db)) -> AIService:
    return AIService(db)

def get_agent_audit_repository(db: Session = Depends(get_db)) -> AgentAuditRepository:
    """Provide an AgentAuditRepository instance bound to the current DB session."""
    return AgentAuditRepository(db)