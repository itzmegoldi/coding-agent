from fastapi import APIRouter

from src.api.v1.process import router as process_router
from src.api.v1.process_input import router as process_input_router

router = APIRouter(prefix="/api/v1")

router.include_router(process_router)
router.include_router(process_input_router)
