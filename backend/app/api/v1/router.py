from fastapi import APIRouter

from app.api.v1.endpoints import (
    ai,
    auth,
    collections,
    crochet,
    health,
    home,
    journal,
    ledger,
    preferences,
    recipes,
    sync,
    todos,
    users,
    water,
    xhs,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(home.router)
api_router.include_router(water.router)
api_router.include_router(todos.router)
api_router.include_router(collections.router)
api_router.include_router(crochet.router)
api_router.include_router(journal.router)
api_router.include_router(ledger.router)
api_router.include_router(preferences.router)
api_router.include_router(sync.router)
api_router.include_router(recipes.router)
api_router.include_router(xhs.router)
api_router.include_router(ai.router)
