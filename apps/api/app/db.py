from collections.abc import AsyncIterator

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from app.config import get_settings
from app.rls import SETTING

engine = create_async_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


@event.listens_for(Session, "after_begin")
def _apply_current_org(session: Session, transaction, connection) -> None:
    """Re-apply the current org at the start of every transaction.

    set_config(..., true) only lasts until the transaction ends. Without this,
    anything after a commit would run with no org set and see nothing.
    """
    org_id = session.info.get("org_id")
    if org_id is not None:
        connection.execute(
            text(f"SELECT set_config('{SETTING}', :org_id, true)"), {"org_id": str(org_id)}
        )


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session


async def check_database() -> bool:
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
