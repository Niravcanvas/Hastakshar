from fastapi import APIRouter, HTTPException, status

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/whatsapp")
def webhook_placeholder() -> None:
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="not implemented")
