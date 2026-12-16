from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_tenant_id
from app.core.errors import AppError
from app.db.session import get_db
from app.models.knowledge import KnowledgeChunk, KnowledgeItem
from app.services.ai.embeddings import embed_text
from app.services.ai.orchestrator import AIOrchestrator, AIResponse, chunk_text

router = APIRouter(tags=["knowledge"])


class KnowledgeItemCreateRequest(BaseModel):
    """Payload for creating a tenant knowledge item."""

    title: str = Field(min_length=1, max_length=255)
    source_type: Literal["faq", "document", "url"] = "faq"
    content: str = Field(min_length=1)
    status: Literal["draft", "active", "archived"] = "active"


class KnowledgeItemResponse(BaseModel):
    """Knowledge item representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID
    title: str
    source_type: str
    content: str
    status: str
    created_at: datetime
    updated_at: datetime


class AISimulateRequest(BaseModel):
    """Payload for simulating an AI receptionist response."""

    message: str = Field(min_length=1)
    conversation_id: UUID | None = None


@router.get("/knowledge", response_model=list[KnowledgeItemResponse])
async def list_knowledge_items(
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[KnowledgeItemResponse]:
    """List all knowledge items belonging to the current tenant."""
    result = await db.execute(
        select(KnowledgeItem)
        .where(KnowledgeItem.tenant_id == tenant_id)
        .order_by(KnowledgeItem.created_at.desc())
    )
    items = result.scalars().all()
    return [KnowledgeItemResponse.model_validate(item) for item in items]


@router.post(
    "/knowledge",
    response_model=KnowledgeItemResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_knowledge_item(
    payload: KnowledgeItemCreateRequest,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> KnowledgeItemResponse:
    """Create a knowledge item and split its content into searchable chunks."""
    item = KnowledgeItem(
        tenant_id=tenant_id,
        title=payload.title,
        source_type=payload.source_type,
        content=payload.content,
        status=payload.status,
    )
    db.add(item)
    await db.flush()

    chunks = chunk_text(payload.content)
    for idx, chunk_content in enumerate(chunks):
        embedding = embed_text(chunk_content)
        db.add(
            KnowledgeChunk(
                tenant_id=tenant_id,
                knowledge_item_id=item.id,
                chunk_index=idx,
                content=chunk_content,
                metadata_json={
                    "title": payload.title,
                    "source_type": payload.source_type,
                    "embedding": embedding,
                },
            )
        )

    await db.commit()
    await db.refresh(item)
    return KnowledgeItemResponse.model_validate(item)


@router.delete("/knowledge/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_knowledge_item(
    item_id: UUID,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a tenant-scoped knowledge item and its chunks."""
    result = await db.execute(
        select(KnowledgeItem).where(
            KnowledgeItem.id == item_id,
            KnowledgeItem.tenant_id == tenant_id,
        )
    )
    item = result.scalar_one_or_none()
    if item is None:
        raise AppError(
            status_code=404,
            code="knowledge_item_not_found",
            message="Knowledge item not found",
        )

    await db.delete(item)
    await db.commit()


@router.post("/ai/simulate", response_model=AIResponse)
async def simulate_ai_response(
    payload: AISimulateRequest,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AIResponse:
    """Sandbox endpoint to test AI response and guardrails against tenant knowledge."""
    result = await db.execute(
        select(KnowledgeChunk.content, KnowledgeChunk.metadata_json)
        .join(KnowledgeItem, KnowledgeChunk.knowledge_item_id == KnowledgeItem.id)
        .where(
            KnowledgeChunk.tenant_id == tenant_id,
            KnowledgeItem.status == "active",
        )
        .order_by(KnowledgeChunk.created_at.desc())
    )
    rows = result.all()
    snippets = [row[0] for row in rows]
    query_embedding = embed_text(payload.message)
    raw_embeddings = [(row[1] or {}).get("embedding") for row in rows]
    chunk_embeddings = (
        raw_embeddings
        if raw_embeddings
        and all(
            isinstance(emb, list) and len(emb) == len(query_embedding)
            for emb in raw_embeddings
        )
        else None
    )
    orchestrator = AIOrchestrator()
    return orchestrator.process_message(
        tenant_id=tenant_id,
        conversation_id=payload.conversation_id,
        user_message=payload.message,
        knowledge_snippets=snippets,
        query_embedding=query_embedding,
        chunk_embeddings=chunk_embeddings,
    )
