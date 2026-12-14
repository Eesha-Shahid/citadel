from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_session
from app.models import User
from app.security import decode_access_token

SessionDep = Annotated[AsyncSession, Depends(get_session)]

NOT_AUTHENTICATED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated."
)


async def get_current_user(
    session: SessionDep,
    token: Annotated[str | None, Cookie(alias=get_settings().session_cookie_name)] = None,
) -> User:
    if token is None:
        raise NOT_AUTHENTICATED
    user_id = decode_access_token(token)
    if user_id is None:
        raise NOT_AUTHENTICATED
    user = await session.get(User, user_id)
    if user is None:
        raise NOT_AUTHENTICATED
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]
