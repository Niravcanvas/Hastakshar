from fastapi import APIRouter, HTTPException, status

router = APIRouter(prefix="/api/v1/orders", tags=["orders"])


@router.get("")
def orders_placeholder() -> None:
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="not implemented")
