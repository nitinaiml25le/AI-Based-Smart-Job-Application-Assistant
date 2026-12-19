from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Application, Notification, User
from app.schemas import ApplicationCreate, ApplicationStatusUpdate
from app.security import get_current_user

router = APIRouter(prefix="/api/applications", tags=["Application Tracker"])


@router.get("")
async def list_applications(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    apps = (
        await db.execute(
            select(Application).where(Application.user_id == current_user.id).order_by(Application.updated_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": a.id,
            "job_id": a.job_id,
            "company_name": a.company_name,
            "job_title": a.job_title,
            "apply_url": a.apply_url,
            "status": a.status,
            "applied_date": a.applied_date.isoformat() if a.applied_date else None,
            "deadline": a.deadline.isoformat() if a.deadline else None,
            "notes": a.notes,
        }
        for a in apps
    ]


@router.post("")
async def create_application(
    payload: ApplicationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    app_obj = Application(
        user_id=current_user.id,
        job_id=payload.job_id,
        company_name=payload.company_name,
        job_title=payload.job_title,
        apply_url=payload.apply_url,
        status=payload.status,
        applied_date=datetime.now(timezone.utc) if payload.status == "Applied" else None,
        deadline=payload.deadline,
        notes=payload.notes,
    )
    db.add(app_obj)
    db.add(
        Notification(
            user_id=current_user.id,
            title=f"Application Tracked: {payload.company_name}",
            message=f"{payload.job_title} added under '{payload.status}'.",
            category="DEADLINE",
        )
    )
    await db.commit()
    return {"id": app_obj.id, "status": app_obj.status}


@router.patch("/{app_id}")
async def update_application_status(
    app_id: int,
    payload: ApplicationStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    app_obj = (
        await db.execute(select(Application).where(Application.id == app_id, Application.user_id == current_user.id))
    ).scalar_one_or_none()
    if not app_obj:
        raise HTTPException(status_code=404, detail="Application not found.")

    app_obj.status = payload.status
    if payload.status == "Applied" and not app_obj.applied_date:
        app_obj.applied_date = datetime.now(timezone.utc)
    if payload.notes is not None:
        app_obj.notes = payload.notes

    await db.commit()
    return {"id": app_obj.id, "status": app_obj.status}


@router.get("/notifications")
async def get_notifications(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    notes = (
        await db.execute(
            select(Notification).where(Notification.user_id == current_user.id).order_by(Notification.created_at.desc()).limit(20)
        )
    ).scalars().all()
    return [
        {
            "id": n.id,
            "title": n.title,
            "message": n.message,
            "category": n.category,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in notes
    ]
