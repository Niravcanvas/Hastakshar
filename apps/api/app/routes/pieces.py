from fastapi import APIRouter, HTTPException, status

router = APIRouter(prefix="/api/v1/pieces", tags=["pieces"])


@router.get("")
def list_pieces_placeholder() -> None:
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="not implemented")
