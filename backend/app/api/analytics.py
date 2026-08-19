from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models import Conversation, Customer, Message
from app.models.constants import SENDER_AGENT, SENDER_CUSTOMER
from app.schemas.schemas import CountsOut

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/counts", response_model=CountsOut)
def get_counts(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    def cnt(model):
        return db.execute(select(func.count()).select_from(model)).scalar()

    return CountsOut(
        conversations=cnt(Conversation),
        messages=cnt(Message),
        customers=cnt(Customer),
        customer_messages=db.execute(
            select(func.count()).select_from(Message).where(Message.sender_type == SENDER_CUSTOMER)
        ).scalar(),
        agent_messages=db.execute(
            select(func.count()).select_from(Message).where(Message.sender_type == SENDER_AGENT)
        ).scalar(),
    )


@router.get("/conversation-status")
def conversation_status_counts(db: Session = Depends(get_db), _user=Depends(get_current_user)):
    rows = db.execute(
        select(Conversation.conversion_status, func.count())
        .group_by(Conversation.conversion_status)
    ).all()
    return {k: v for k, v in rows}