from fastapi import APIRouter

from app.api.v1 import admin, auth, editions, enrollments, exams, health, selection

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(admin.router)
api_router.include_router(editions.router)
api_router.include_router(selection.router)
api_router.include_router(exams.router)
api_router.include_router(enrollments.router)
