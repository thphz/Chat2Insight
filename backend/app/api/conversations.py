from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import Conversation, Customer, Message
from app.schemas.schemas import ConversationDetailOut, ConversationOut

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationOut])
def list_conversations(
    q: str | None = Query(None, description="Tìm theo tên khách"),
    status: str | None = Query(None),
    conversion_status: str | None = Query(None),
    customer_id: int | None = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    stmt = select(Conversation).options(
        selectinload(Conversation.customer),
        selectinload(Conversation.analysis),
    )
    if q:
        stmt = stmt.join(Conversation.customer).where(
            Customer.name.ilike(f"%{q}%")
        )
    if status:
        stmt = stmt.where(Conversation.status == status)
    if conversion_status:
        stmt = stmt.where(Conversation.conversion_status == conversion_status)
    if customer_id:
        stmt = stmt.where(Conversation.customer_id == customer_id)
    stmt = stmt.order_by(Conversation.started_at.desc()).limit(limit).offset(offset)
    conversations = db.execute(stmt).scalars().all()
    rows = []
    for conv in conversations:
        row = ConversationOut.model_validate(conv).model_dump()
        row["customer_name"] = conv.customer.name if conv.customer else None
        row["funnel_stage"] = conv.analysis.funnel_stage if conv.analysis else None
        row["objection"] = conv.analysis.objection if conv.analysis else None
        rows.append(ConversationOut(**row))
    return rows


@router.get("/count", response_model=int)
def count_conversations(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    return db.execute(select(func.count()).select_from(Conversation)).scalar()


@router.get("/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
):
    conv = db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .options(
            selectinload(Conversation.messages).selectinload(Message.analysis),
            selectinload(Conversation.customer),
            selectinload(Conversation.analysis),
        )
    ).scalar_one_or_none()
    if conv is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy hội thoại")
    conv.messages.sort(key=lambda m: m.timestamp)
    return conv