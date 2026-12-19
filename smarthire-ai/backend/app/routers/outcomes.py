"""Personal Career Outcome Learning Loop router."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import orchestrator
from app.database import get_db
from app.models import User
from app.schemas import OutcomeEventCreate
from app.security import get_current_user

router = APIRouter(prefix="/api/outcomes", tags=["Career Outcome Learning Loop"])


@router.get("/insights")
async def get_outcome_insights(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.outcome_learning_agent.analyze_outcomes(
        user_id=current_user.id,
        db=db,
    )


@router.post("/events")
async def record_outcome_event(
    payload: OutcomeEventCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await orchestrator.outcome_learning_agent.record_event(
            user_id=current_user.id,
            application_id=payload.application_id,
            event_type=payload.event_type,
            resume_id=payload.resume_id,
            notes=payload.notes,
            db=db,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
