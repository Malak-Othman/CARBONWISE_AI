import hmac
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.api.deps import ACCESS_COOKIE_NAME, get_current_user
from backend.app.core.security import create_access_token, hash_password, verify_password
from backend.app.db.session import get_session
from backend.app.models.user import User
from backend.app.schemas.auth import (
    AuthResponse,
    CsrfResponse,
    LoginRequest,
    RegisterRequest,
    UserRead,
)

router = APIRouter(tags=["authentication"])
CSRF_COOKIE_NAME = "carbonwise_csrf"
CSRF_HEADER_NAME = "X-CSRF-Token"


def issue_csrf_token(response: Response, request: Request) -> str:
    token = secrets.token_urlsafe(32)
    settings = request.app.state.settings
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.access_token_minutes * 60,
        path="/",
    )
    return token


def require_csrf(request: Request) -> None:
    origin = request.headers.get("origin")
    if (
        origin is not None
        and origin.rstrip("/") not in request.app.state.settings.cors_origins
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Request origin is not allowed.",
        )

    cookie_token = request.cookies.get(CSRF_COOKIE_NAME)
    header_token = request.headers.get(CSRF_HEADER_NAME)
    if (
        not cookie_token
        or not header_token
        or not hmac.compare_digest(cookie_token, header_token)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A valid CSRF token is required.",
        )


@router.get("/csrf", response_model=CsrfResponse)
def get_csrf_token(response: Response, request: Request) -> CsrfResponse:
    return CsrfResponse(csrf_token=issue_csrf_token(response, request))


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def register(
    payload: RegisterRequest,
    session: Session = Depends(get_session),
) -> User:
    user = User(email=str(payload.email), password_hash=hash_password(payload.password))
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from None
    session.refresh(user)
    return user


@router.post(
    "/login",
    response_model=AuthResponse,
    dependencies=[Depends(require_csrf)],
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: Session = Depends(get_session),
) -> AuthResponse:
    user = session.scalar(select(User).where(User.email == str(payload.email)))
    valid_password = verify_password(
        payload.password,
        user.password_hash if user is not None else None,
    )
    if not valid_password or user is None or user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email or password is incorrect.",
        )

    token = create_access_token(str(user.id), request.app.state.settings)
    max_age = request.app.state.settings.access_token_minutes * 60
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=request.app.state.settings.cookie_secure,
        samesite="lax",
        max_age=max_age,
        path="/",
    )
    return AuthResponse(
        user=UserRead.model_validate(user),
        csrf_token=issue_csrf_token(response, request),
    )


@router.get("/me", response_model=UserRead)
def get_me(user: User = Depends(get_current_user)) -> User:
    return user


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
)
def logout(response: Response) -> Response:
    response.delete_cookie(ACCESS_COOKIE_NAME, path="/", samesite="lax")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/", samesite="lax")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
