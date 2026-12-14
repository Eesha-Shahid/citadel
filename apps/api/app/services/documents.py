from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import OrgContext
from app.models import Document


async def create_document(session: AsyncSession, ctx: OrgContext, title: str) -> Document:
    document = Document(org_id=ctx.org.id, created_by=ctx.user.id, title=title.strip())
    session.add(document)
    await session.commit()
    await session.refresh(document)
    return document


async def list_documents(session: AsyncSession, ctx: OrgContext) -> list[Document]:
    # The WHERE is still here on purpose. RLS is the safety net, not an excuse to skip it.
    result = await session.scalars(
        select(Document).where(Document.org_id == ctx.org.id).order_by(Document.created_at)
    )
    return list(result)
