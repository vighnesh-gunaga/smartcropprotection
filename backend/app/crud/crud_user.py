from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User
from app.schemas.user import UserRegister
from app.core.security import hash_password


def get_user_by_email(db: Session, email: str) -> Optional[User]:
    """Retrieve a user using a normalized email address."""
    normalized_email = email.strip().lower()

    stmt = select(User).where(User.email == normalized_email)
    return db.scalars(stmt).first()


def create_user(db: Session, user_in: UserRegister) -> User:
    """Create a new user with a securely hashed password."""
    normalized_email = str(user_in.email).strip().lower()

    db_user = User(
        full_name=user_in.full_name.strip(),
        email=normalized_email,
        hashed_password=hash_password(user_in.password),
        is_active=True,
    )

    try:
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        return db_user
    except Exception:
        db.rollback()
        raise
