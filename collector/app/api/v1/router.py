from fastapi import APIRouter

from app.api.v1.endpoints import cost, notes, schedules, search, tasks

router = APIRouter(prefix="/v1")

router.include_router(tasks.router)
router.include_router(notes.router)
router.include_router(search.router)
router.include_router(schedules.router)
router.include_router(cost.router)
