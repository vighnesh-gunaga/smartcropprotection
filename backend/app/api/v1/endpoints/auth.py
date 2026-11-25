from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.core.config import settings
from app.core.security import verify_password, create_access_token
from app.schemas.user import UserRegister, UserLogin, UserResponse
from app.crud.crud_user import get_user_by_email, create_user


router = APIRouter()


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(
    user_in: UserRegister,
    db: Session = Depends(get_db),
):
    # Check whether the email is already registered.
    existing_user = get_user_by_email(db, str(user_in.email))

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    # Create the account with a securely hashed password.
    try:
        new_user = create_user(db, user_in)
        return new_user

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )


@router.post(
    "/login",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
)
def login_user(
    user_in: UserLogin,
    response: Response,
    db: Session = Depends(get_db),
):
    # Find the user by normalized email.
    user = get_user_by_email(db, str(user_in.email))

    # Use the same error for an unknown email or incorrect password.
    if user is None or not verify_password(
        user_in.password,
        user.hashed_password,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
        )

    # Prevent inactive accounts from logging in.
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive.",
        )

    # Generate a JWT using the user's database ID.
    access_token = create_access_token(subject=str(user.id))

    # Store the token in a secure HttpOnly cookie.
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=settings.ENVIRONMENT == "production",
        samesite="lax",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )

    return user

