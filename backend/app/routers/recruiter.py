"""Recruiter Perspective Simulator router."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import orchestrator
from app.database import get_db
from app.models import HiringDecisionReport, ResumePerspectiveAudit, User
from app.schemas import HiringSimulateRequest, RecruiterSimulateRequest
from app.security import get_current_user

router = APIRouter(prefix="/api/recruiter", tags=["Recruiter Perspective Simulator"])


@router.post("/simulate")
async def simulate_recruiter_perspectives(
    payload: RecruiterSimulateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await orchestrator.recruiter_eval_agent.evaluate_perspectives(
            user_id=current_user.id,
            resume_id=payload.resume_id,
            job_id=payload.job_id,
            target_role=payload.target_role,
            db=db,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/history")
async def list_recruiter_audits(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(ResumePerspectiveAudit)
            .where(ResumePerspectiveAudit.user_id == current_user.id)
            .order_by(ResumePerspectiveAudit.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    return {
        "audits": [
            {
                "id": a.id,
                "resume_id": a.resume_id,
                "target_role": a.target_role,
                "overall_clarity": a.overall_clarity,
                "perspectives": a.perspectives,
                "missing_evidence": a.missing_evidence,
                "bullet_rewrites": a.bullet_rewrites,
                "integrity_notice": a.integrity_notice,
                "created_at": a.created_at.isoformat(),
            }
            for a in rows
        ]
    }


@router.post("/hiring-decision")
async def simulate_hiring_decision(
    payload: HiringSimulateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.recruiter_eval_agent.simulate_hiring_decision(
        user_id=current_user.id,
        job_id=payload.job_id,
        resume_id=payload.resume_id,
        target_role=payload.target_role,
        db=db,
    )


@router.get("/hiring-history")
async def list_hiring_decision_reports(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(HiringDecisionReport)
            .where(HiringDecisionReport.user_id == current_user.id)
            .order_by(HiringDecisionReport.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    return {
        "reports": [
            {
                "id": r.id,
                "target_role": r.target_role,
                "overall_alignment": r.overall_alignment,
                "satisfied_requirements": r.satisfied_requirements,
                "partially_satisfied": r.partially_satisfied,
                "missing_requirements": r.missing_requirements,
                "unverified_claims": r.unverified_claims,
                "evidence_quality": r.evidence_quality,
                "preparation_recommendations": r.preparation_recommendations,
                "resume_improvements": r.resume_improvements,
                "disclaimer": r.disclaimer,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }
