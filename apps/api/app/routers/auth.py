import uuid
from datetime import timedelta

from fastapi import APIRouter, HTTPException, Response, status

from app.config import get_settings
from app.deps import CurrentUserDep, SessionDep
from app.schemas.auth import LoginRequest, SignupRequest, UserOut
from app.security import create_access_token
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def sign_in(response: Response, user_id: uuid.UUID, *, remember: bool) -> None:
    """Puts a session cookie on the response.

    remember=True: the cookie and token last 30 days, even after the browser closes.
    remember=False: the cookie goes away when the browser closes.
    """
    settings = get_settings()
    if remember:
        lifetime = timedelta(days=settings.remember_me_days)
        token = create_access_token(user_id, expires_in=lifetime)
        max_age: int | None = int(lifetime.total_seconds())
    else:
        token = create_access_token(user_id)
        max_age = None  # no Max-Age means "only until the browser closes"
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=max_age,
        httponly=True,  # JavaScript can't read it, so XSS can't steal it
        secure=settings.cookie_secure,  # only sent over HTTPS in production
        samesite="lax",  # not sent on most cross-site requests
        path="/",
    )


@router.post("/signup", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def signup(data: SignupRequest, response: Response, session: SessionDep) -> UserOut:
    try:
        user = await auth_service.signup(session, data)
    except auth_service.EmailAlreadyRegisteredError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from None
    # The account exists now, so sign them in straight away.
    sign_in(response, user.id, remember=True)
    return UserOut.model_validate(user)


@router.post("/login", response_model=UserOut)
async def login(data: LoginRequest, response: Response, session: SessionDep) -> UserOut:
    user = await auth_service.authenticate(session, data.email, data.password)
    if user is None:
        # Same message for "no such email" and "wrong password",
        # so attackers can't use login to find out which emails have accounts.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password."
        )
    sign_in(response, user.id, remember=data.remember)
    return UserOut.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> None:
    response.delete_cookie(get_settings().session_cookie_name, path="/")


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUserDep) -> UserOut:
    return UserOut.model_validate(user)
