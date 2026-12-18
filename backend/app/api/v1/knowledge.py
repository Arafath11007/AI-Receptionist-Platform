from datetime import datetime, timezone as dt_timezone
import io
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, get_tenant_id
from app.core.errors import AppError
from app.db.session import get_db
from app.models.audit import AuditEvent
from app.models.knowledge import KnowledgeChunk, KnowledgeItem
from app.models.tenancy import User
from app.services.ai.booking_tools import (
    check_availability_tool,
    create_booking_tool,
    extract_booking_params,
    is_availability_intent,
    is_confirm_booking_intent,
    parse_target_date,
)
from app.services.ai.embeddings import embed_text
from app.services.ai.orchestrator import AIOrchestrator, AIResponse, chunk_text

router = APIRouter(tags=["knowledge"])


class KnowledgeItemCreateRequest(BaseModel):
    """Payload for creating a tenant knowledge item."""

    title: str = Field(min_length=1, max_length=255)
    source_type: Literal["faq", "document", "url"] = "faq"
    content: str = Field(min_length=1)
    status: Literal["draft", "active", "archived"] = "active"


class KnowledgeItemUpdateRequest(BaseModel):
    """Payload for updating a tenant knowledge item."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    source_type: Literal["faq", "document", "url"] | None = None
    content: str | None = Field(default=None, min_length=1)
    status: Literal["draft", "active", "archived"] | None = None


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


def _record_audit_event(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    actor_user_id: UUID,
    action: str,
    resource_id: str,
    metadata_json: dict[str, Any] | None = None,
) -> None:
    """Stage an immutable audit event for a knowledge base mutation."""
    db.add(
        AuditEvent(
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action=action,
            resource_type="knowledge_item",
            resource_id=resource_id,
            metadata_json=metadata_json or {},
        )
    )


def _create_item_chunks(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    item: KnowledgeItem,
) -> int:
    """Split item content into embedded chunks and stage them in the session."""
    chunks = chunk_text(item.content)
    for idx, chunk_content in enumerate(chunks):
        embedding = embed_text(chunk_content)
        db.add(
            KnowledgeChunk(
                tenant_id=tenant_id,
                knowledge_item_id=item.id,
                chunk_index=idx,
                content=chunk_content,
                metadata_json={
                    "title": item.title,
                    "source_type": item.source_type,
                    "embedding": embedding,
                },
            )
        )
    return len(chunks)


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
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> KnowledgeItemResponse:
    """Create a knowledge item and split its content into searchable chunks."""
    item = KnowledgeItem(
        tenant_id=current_user.tenant_id,
        title=payload.title,
        source_type=payload.source_type,
        content=payload.content,
        status=payload.status,
    )
    db.add(item)
    await db.flush()

    chunk_count = _create_item_chunks(db, tenant_id=current_user.tenant_id, item=item)
    _record_audit_event(
        db,
        tenant_id=current_user.tenant_id,
        actor_user_id=current_user.id,
        action="knowledge_item.created",
        resource_id=str(item.id),
        metadata_json={
            "title": item.title,
            "source_type": item.source_type,
            "status": item.status,
            "chunk_count": chunk_count,
        },
    )

    await db.commit()
    await db.refresh(item)
    return KnowledgeItemResponse.model_validate(item)


@router.patch("/knowledge/{item_id}", response_model=KnowledgeItemResponse)
async def update_knowledge_item(
    item_id: UUID,
    payload: KnowledgeItemUpdateRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> KnowledgeItemResponse:
    """Update a tenant-scoped knowledge item and re-index chunks if needed."""
    result = await db.execute(
        select(KnowledgeItem).where(
            KnowledgeItem.id == item_id,
            KnowledgeItem.tenant_id == current_user.tenant_id,
        )
    )
    item = result.scalar_one_or_none()
    if item is None:
        raise AppError(
            status_code=404,
            code="knowledge_item_not_found",
            message="Knowledge item not found",
        )

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(item, field, value)

    if any(field in updates for field in ("content", "title", "source_type")):
        await db.execute(
            delete(KnowledgeChunk).where(
                KnowledgeChunk.knowledge_item_id == item.id,
                KnowledgeChunk.tenant_id == current_user.tenant_id,
            )
        )
        _create_item_chunks(db, tenant_id=current_user.tenant_id, item=item)

    _record_audit_event(
        db,
        tenant_id=current_user.tenant_id,
        actor_user_id=current_user.id,
        action="knowledge_item.updated",
        resource_id=str(item.id),
        metadata_json={"updated_fields": sorted(updates.keys())},
    )

    await db.commit()
    await db.refresh(item)
    return KnowledgeItemResponse.model_validate(item)


@router.delete("/knowledge/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_knowledge_item(
    item_id: UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    """Delete a tenant-scoped knowledge item and its chunks."""
    result = await db.execute(
        select(KnowledgeItem).where(
            KnowledgeItem.id == item_id,
            KnowledgeItem.tenant_id == current_user.tenant_id,
        )
    )
    item = result.scalar_one_or_none()
    if item is None:
        raise AppError(
            status_code=404,
            code="knowledge_item_not_found",
            message="Knowledge item not found",
        )

    _record_audit_event(
        db,
        tenant_id=current_user.tenant_id,
        actor_user_id=current_user.id,
        action="knowledge_item.deleted",
        resource_id=str(item.id),
        metadata_json={"title": item.title, "source_type": item.source_type},
    )
    await db.delete(item)
    await db.commit()


async def _run_knowledge_query(
    payload: AISimulateRequest,
    tenant_id: UUID,
    db: AsyncSession,
) -> AIResponse:
    """Execute RAG retrieval + guardrails against active tenant knowledge."""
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
    extra_tool_calls: list[dict[str, Any]] = []

    if is_confirm_booking_intent(payload.message):
        params = extract_booking_params(payload.message)
        if params is not None:
            booking_result = await create_booking_tool(
                db=db,
                tenant_id=tenant_id,
                service_id=params["service_id"],
                resource_id=params["resource_id"],
                start_at=params["start_at"],
            )
            extra_tool_calls.append({"tool": "create_booking", **booking_result})
            if "booking_id" in booking_result:
                snippets.append(
                    f"Booking confirmed: ID {booking_result['booking_id']} at {booking_result['start_at']}."
                )
            else:
                snippets.append(f"Booking could not be completed: {booking_result.get('error', 'unknown_error')}.")
    elif is_availability_intent(payload.message):
        target_date = parse_target_date(payload.message) or datetime.now(dt_timezone.utc).date()
        slots = await check_availability_tool(db=db, tenant_id=tenant_id, target_date=target_date)
        extra_tool_calls.append(
            {
                "tool": "check_availability",
                "date": target_date.isoformat(),
                "slots": slots,
            }
        )
        if slots:
            slot_summary = ", ".join(
                f"{s['service_name']} with {s['resource_name']} at {s['start_at']}"
                for s in slots[:5]
            )
            snippets.append(f"Available slots on {target_date.isoformat()}: {slot_summary}.")
        else:
            snippets.append(f"No available slots found on {target_date.isoformat()}.")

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
        extra_tool_calls=extra_tool_calls,
    )


@router.post("/knowledge/query", response_model=AIResponse)
async def query_knowledge_base(
    payload: AISimulateRequest,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AIResponse:
    """Preview/test endpoint exercising RAG retrieval and AI guardrails."""
    return await _run_knowledge_query(payload, tenant_id, db)


@router.post("/ai/simulate", response_model=AIResponse)
async def simulate_ai_response(
    payload: AISimulateRequest,
    tenant_id: Annotated[UUID, Depends(get_tenant_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AIResponse:
    """Sandbox endpoint to test AI response and guardrails against tenant knowledge."""
    return await _run_knowledge_query(payload, tenant_id, db)


def _extract_document_text(filename: str, raw_bytes: bytes) -> str:
    """Extract plain text from .pdf, .docx, or UTF-8 text files."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw_bytes))
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif lower.endswith(".docx"):
        from docx import Document

        doc = Document(io.BytesIO(raw_bytes))
        text = "\n".join(p.text for p in doc.paragraphs if p.text)
    else:
        text = raw_bytes.decode("utf-8", errors="replace")

    return text.replace("\x00", "").strip()


@router.post("/knowledge/upload", response_model=KnowledgeItemResponse, status_code=status.HTTP_201_CREATED)
async def upload_knowledge_document(
    file: Annotated[UploadFile, File()],
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    title: Annotated[str | None, Form()] = None,
    item_status: Annotated[Literal["draft", "active", "archived"], Form(alias="status")] = "active",
) -> KnowledgeItemResponse:
    """Upload a .pdf, .docx, .txt, .md, .csv, or .json document and index it."""
    raw_bytes = await file.read()
    filename = file.filename or "document"
    try:
        extracted_text = _extract_document_text(filename, raw_bytes)
    except Exception as exc:
        raise AppError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="DOCUMENT_PARSE_ERROR",
            message=f"Could not extract text from {filename}: {exc}",
        ) from exc

    if not extracted_text:
        raise AppError(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="EMPTY_DOCUMENT",
            message="No readable text could be extracted from the uploaded file.",
        )

    item_title = (title or "").strip() or filename.rsplit(".", 1)[0][:255]
    item = KnowledgeItem(
        tenant_id=current_user.tenant_id,
        title=item_title,
        source_type="document",
        content=extracted_text,
        status=item_status,
    )
    db.add(item)
    await db.flush()

    for idx, chunk in enumerate(chunk_text(extracted_text)):
        embedding = await embed_text(chunk)
        db.add(
            KnowledgeChunk(
                tenant_id=current_user.tenant_id,
                knowledge_item_id=item.id,
                chunk_index=idx,
                content=chunk,
                embedding=embedding,
            )
        )

    db.add(
        AuditEvent(
            tenant_id=current_user.tenant_id,
            actor_user_id=current_user.id,
            action="knowledge_item.created",
            resource_type="knowledge_item",
            resource_id=str(item.id),
            metadata_json={"title": item.title, "source_type": "document", "filename": filename},
        )
    )
    await db.commit()
    await db.refresh(item)
    return KnowledgeItemResponse.model_validate(item)
