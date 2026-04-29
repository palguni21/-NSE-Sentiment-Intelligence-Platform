from fastapi import APIRouter
from app.config import settings

router = APIRouter()

@router.get("/health")
async def health_check():
    return {"status": "ok", "app": settings.APP_NAME}

@router.get("/metrics")
async def get_metrics():
    # Placeholder for actual Prometheus or custom metrics
    return {"requests_served": 100, "errors": 0}
