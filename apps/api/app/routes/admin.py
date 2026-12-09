from fastapi import APIRouter, HTTPException, status

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.get("/overview")
def admin_placeholder() -> None:
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="not implemented")
