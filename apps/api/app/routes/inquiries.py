from fastapi import APIRouter, HTTPException, status

router = APIRouter(prefix="/api/v1/inquiries", tags=["inquiries"])


@router.get("")
def inquiries_placeholder() -> None:
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="not implemented")
