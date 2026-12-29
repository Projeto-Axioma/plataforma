from fastapi import APIRouter

from app.api.v1 import (
    academic,
    activities,
    admin,
    analytics,
    api_keys,
    auth,
    blog,
    checkin,
    editions,
    enrollment_drive,
    enrollments,
    exams,
    forum,
    health,
    mcp_read,
    notices,
    operations,
    password_resets,
    selection,
    selection_sheets,
    sheets,
    student_activities,
    student_origins,
    team,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(admin.router)
api_router.include_router(password_resets.router)
api_router.include_router(editions.router)
api_router.include_router(selection.router)
api_router.include_router(selection_sheets.router)
api_router.include_router(exams.router)
api_router.include_router(enrollments.router)
api_router.include_router(enrollment_drive.router)
api_router.include_router(student_origins.router)
api_router.include_router(academic.router)
api_router.include_router(checkin.router)
api_router.include_router(activities.router)
api_router.include_router(student_activities.router)
api_router.include_router(forum.router)
api_router.include_router(notices.router)
api_router.include_router(blog.router)
api_router.include_router(sheets.router)
api_router.include_router(team.public_router)
api_router.include_router(team.admin_router)
api_router.include_router(operations.tasks_router)
api_router.include_router(operations.hours_router)
api_router.include_router(analytics.analytics_router)
api_router.include_router(analytics.audit_router)
api_router.include_router(api_keys.router)
api_router.include_router(mcp_read.router)
