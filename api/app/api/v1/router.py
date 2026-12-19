from fastapi import APIRouter

from app.api.v1 import (
    academic,
    admin,
    analytics,
    auth,
    editions,
    enrollments,
    exams,
    health,
    operations,
    selection,
    sheets,
    team,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(admin.router)
api_router.include_router(editions.router)
api_router.include_router(selection.router)
api_router.include_router(exams.router)
api_router.include_router(enrollments.router)
api_router.include_router(academic.router)
api_router.include_router(sheets.router)
api_router.include_router(team.public_router)
api_router.include_router(team.admin_router)
api_router.include_router(operations.tasks_router)
api_router.include_router(operations.hours_router)
api_router.include_router(analytics.analytics_router)
api_router.include_router(analytics.audit_router)
