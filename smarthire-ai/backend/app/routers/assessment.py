"""Adaptive Skill Verification Lab router."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import orchestrator
from app.database import get_db
from app.models import SkillAssessmentAttempt, SkillAssessmentSession, User
from app.schemas import ArenaStartRequest, ArenaSubmitRequest, AssessmentStartRequest, AssessmentSubmitRequest
from app.security import get_current_user

router = APIRouter(prefix="/api/assessment", tags=["Adaptive Skill Lab"])


@router.post("/start")
async def start_assessment(
    payload: AssessmentStartRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.adaptive_assessment_agent.start_session(
        user_id=current_user.id,
        skill_name=payload.skill_name,
        domain=payload.domain,
        initial_difficulty=payload.initial_difficulty,
        db=db,
    )


@router.post("/submit")
async def submit_assessment_answer(
    payload: AssessmentSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await orchestrator.adaptive_assessment_agent.submit_and_adapt(
            user_id=current_user.id,
            session_id=payload.session_id,
            question_index=payload.question_index,
            submission_text=payload.submission_text,
            db=db,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/arena/start")
async def start_competency_arena(
    payload: ArenaStartRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.adaptive_assessment_agent.start_arena_session(
        user_id=current_user.id,
        skill_name=payload.skill_name,
        track_type=payload.track_type,
        initial_difficulty=payload.initial_difficulty,
        db=db,
    )


@router.post("/arena/submit")
async def submit_competency_arena(
    payload: ArenaSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await orchestrator.adaptive_assessment_agent.submit_and_adapt(
            user_id=current_user.id,
            session_id=payload.session_id,
            question_index=payload.question_index,
            submission_text=payload.submission_text,
            db=db,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/history")
async def get_assessment_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    sessions = (
        await db.execute(
            select(SkillAssessmentSession)
            .where(SkillAssessmentSession.user_id == current_user.id)
            .order_by(SkillAssessmentSession.created_at.desc())
            .limit(20)
        )
    ).scalars().all()

    out = []
    for s in sessions:
        attempts = (
            await db.execute(
                select(SkillAssessmentAttempt)
                .where(SkillAssessmentAttempt.session_id == s.id)
                .order_by(SkillAssessmentAttempt.question_index.asc())
            )
        ).scalars().all()
        out.append(orchestrator.adaptive_assessment_agent._serialize_session(s, attempts))

    return {"sessions": out}
