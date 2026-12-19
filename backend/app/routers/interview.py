import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import orchestrator
from app.database import get_db
from app.models import Interview, InterviewQuestion, InterviewResponse, User
from app.schemas import InterviewAnswerSubmit, InterviewFollowUpRequest, InterviewGenerateRequest
from app.security import get_current_user

router = APIRouter(prefix="/api/interview", tags=["AI Interview Prep"])


@router.post("/generate")
async def generate_interview(
    payload: InterviewGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.execute_autonomous_workflow(
        workflow_type="interview_prep_pipeline",
        user_id=current_user.id,
        db=db,
        params={"job_id": payload.job_id, "query": payload.role_title},
    )


@router.post("/evaluate")
async def evaluate_answer(
    payload: InterviewAnswerSubmit,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    q = (await db.execute(select(InterviewQuestion).where(InterviewQuestion.id == payload.question_id))).scalar_one_or_none()
    if not q:
        raise HTTPException(status_code=404, detail="Interview question not found.")

    interview = (
        await db.execute(select(Interview).where(Interview.id == q.interview_id, Interview.user_id == current_user.id))
    ).scalar_one_or_none()
    if not interview:
        raise HTTPException(status_code=403, detail="Not authorized for this interview session.")

    return await orchestrator.interview_agent.evaluate_answer(
        user_id=current_user.id,
        question=q,
        user_answer=payload.user_answer,
        workflow_id=f"eval-{uuid.uuid4().hex[:8]}",
        db=db,
        speech_metrics=payload.speech_metrics,
    )


@router.post("/follow-up")
async def generate_follow_up_question(
    payload: InterviewFollowUpRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    q = (await db.execute(select(InterviewQuestion).where(InterviewQuestion.id == payload.question_id))).scalar_one_or_none()
    if not q:
        raise HTTPException(status_code=404, detail="Interview question not found.")

    interview = (
        await db.execute(select(Interview).where(Interview.id == q.interview_id, Interview.user_id == current_user.id))
    ).scalar_one_or_none()
    if not interview:
        raise HTTPException(status_code=403, detail="Not authorized for this interview session.")

    return await orchestrator.interview_agent.generate_follow_up(
        user_id=current_user.id,
        parent_question=q,
        previous_answer=payload.previous_answer,
        db=db,
    )


@router.get("/history")
async def get_interview_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    responses = (
        await db.execute(
            select(InterviewResponse, InterviewQuestion)
            .join(InterviewQuestion, InterviewResponse.question_id == InterviewQuestion.id)
            .where(InterviewResponse.user_id == current_user.id)
            .order_by(InterviewResponse.created_at.asc())
            .limit(30)
        )
    ).all()

    history = [
        {
            "id": r.id,
            "question_id": q.id,
            "question_type": q.question_type,
            "difficulty": r.difficulty_at_attempt or q.difficulty or "Medium",
            "score": r.score,
            "technical_accuracy": (getattr(r, "speech_metrics", {}) or {}).get("technical_accuracy", r.score),
            "communication_score": r.communication_score or r.score,
            "relevance_score": r.relevance_score or r.score,
            "weak_areas": r.weak_areas or [],
            "improved_example": getattr(r, "improved_example", "") or "",
            "speech_metrics": getattr(r, "speech_metrics", {}) or {},
            "created_at": r.created_at.isoformat(),
        }
        for r, q in responses
    ]
    avg_score = round(sum(h["score"] for h in history) / len(history), 1) if history else 0.0
    avg_comm = round(sum(h["communication_score"] for h in history) / len(history), 1) if history else 0.0
    weak_pool = list(dict.fromkeys([w for h in history for w in h["weak_areas"]]))[:5]

    return {
        "history": history,
        "summary": {
            "total_responses": len(history),
            "average_score": avg_score,
            "average_communication": avg_comm,
            "recurring_weak_areas": weak_pool,
        },
    }
