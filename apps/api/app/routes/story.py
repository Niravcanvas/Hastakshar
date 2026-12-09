from fastapi import APIRouter, HTTPException, status

router = APIRouter(prefix="/api/v1/story", tags=["story"])


@router.get("/{piece_id}")
def story_placeholder(piece_id: str) -> None:
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="not implemented")
