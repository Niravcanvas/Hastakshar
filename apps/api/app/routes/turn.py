from fastapi import APIRouter, HTTPException, status

router = APIRouter(prefix="/api/v1/turn", tags=["turn"])


@router.post("")
def turn_placeholder() -> None:
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="not implemented")
