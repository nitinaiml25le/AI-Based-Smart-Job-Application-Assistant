"""Intelligent Job Trust and Risk Analyzer router."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import orchestrator
from app.database import get_db
from app.models import JobTrustReport, User
from app.schemas import JobTrustRequest
from app.security import get_current_user

router = APIRouter(prefix="/api/trust", tags=["Job Trust Analyzer"])


@router.post("/analyze")
async def analyze_job_trust(
    payload: JobTrustRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not payload.job_id and not (payload.description.strip() or payload.title.strip()):
        raise HTTPException(status_code=400, detail="Provide either a job_id or listing details to analyze.")
    return await orchestrator.job_trust_agent.analyze_listing(
        user_id=current_user.id,
        db=db,
        job_id=payload.job_id,
        title=payload.title,
        company=payload.company,
        location=payload.location,
        salary_range=payload.salary_range,
        apply_url=payload.apply_url,
        description=payload.description,
    )


@router.get("/reports")
async def list_trust_reports(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(JobTrustReport)
            .where(JobTrustReport.user_id == current_user.id)
            .order_by(JobTrustReport.created_at.desc())
            .limit(20)
        )
    ).scalars().all()
    return {
        "reports": [
            {
                "id": r.id,
                "job_id": r.job_id,
                "title": r.title,
                "company": r.company,
                "apply_url": r.apply_url,
                "trust_score": r.trust_score,
                "risk_level": r.risk_level,
                "confidence_level": r.confidence_level,
                "risk_indicators": r.risk_indicators,
                "evidence_used": r.evidence_used,
                "precautions": r.precautions,
                "disclaimer": r.disclaimer,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }
