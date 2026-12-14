from fastapi import APIRouter, HTTPException, Response, status

from app.config import get_settings
from app.deps import CurrentUserDep, SessionDep
from app.schemas.auth import LoginRequest, SignupRequest, UserOut
from app.security import create_access_token
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def set_session_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.access_token_minutes * 60,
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
    set_session_cookie(response, create_access_token(user.id))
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
    set_session_cookie(response, create_access_token(user.id))
    return UserOut.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> None:
    response.delete_cookie(get_settings().session_cookie_name, path="/")


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUserDep) -> UserOut:
    return UserOut.model_validate(user)
