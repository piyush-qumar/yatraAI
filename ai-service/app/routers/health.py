from fastapi import APIRouter
from datetime import datetime, timezone

router = APIRouter()

@router.get("/health", tags=["Health"])
def health_check():
    """
    Health check endpoint to verify that the service is running.
    """
    return {"status": "healthy", "timestamp": datetime.now(timezone.utc), "service": "AI Service"}