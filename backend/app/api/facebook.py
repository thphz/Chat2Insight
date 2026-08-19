from fastapi import APIRouter, Depends

from app.core.security import get_current_user
from app.schemas.schemas import SyncOut
from app.tasks.sync_facebook import sync_facebook

router = APIRouter(prefix="/api/facebook", tags=["facebook"])


@router.post("/sync", response_model=SyncOut)
def trigger_sync(_user=Depends(get_current_user)):
    """Kick sync Facebook qua Celery (worker phải đang chạy)."""
    task = sync_facebook.delay()
    return SyncOut(status="queued", stats={"task_id": str(task.id)})