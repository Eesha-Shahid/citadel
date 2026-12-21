from typing import Annotated

from fastapi import APIRouter, Depends

from app.deps import OrgContext, SessionDep, require_role
from app.ingestion.embedding import Embedder, get_embedder
from app.models import Role
from app.retrieval.headlines import headlines
from app.retrieval.hybrid import hybrid_search
from app.retrieval.search import Filters
from app.schemas.search import HeadlinePart, SearchRequest, SearchResponse, SearchResult

router = APIRouter(prefix="/orgs/{org_id}/search", tags=["search"])

CanRead = Annotated[OrgContext, Depends(require_role(Role.VIEWER))]
EmbedderDep = Annotated[Embedder, Depends(get_embedder)]


# POST, not GET: the question can be long and may contain private details, and
# GET would put it in the URL, where it ends up in browser history and server logs.
@router.post("", response_model=SearchResponse)
async def search(
    body: SearchRequest, ctx: CanRead, session: SessionDep, embedder: EmbedderDep
) -> SearchResponse:
    filters = Filters(
        document_ids=body.document_ids,
        content_types=body.content_types,
        added_after=body.added_after,
    )
    outcome = await hybrid_search(session, ctx.org.id, body.query, embedder, body.limit, filters)
    snippets = await headlines(session, body.query, outcome.hits)
    return SearchResponse(
        query=body.query,
        degraded=outcome.degraded,
        results=[
            SearchResult(
                chunk_id=hit.chunk_id,
                document_id=hit.document_id,
                document_title=hit.document_title,
                page=hit.page,
                text=hit.text,
                score=hit.score,
                matched_by=list(hit.via),
                headline=[
                    HeadlinePart(text=part.text, match=part.match)
                    for part in snippets[hit.chunk_id]
                ],
            )
            for hit in outcome.hits
        ],
    )
