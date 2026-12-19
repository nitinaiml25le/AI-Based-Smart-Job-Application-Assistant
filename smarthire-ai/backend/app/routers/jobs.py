from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import orchestrator
from app.database import get_db
from app.models import Job, JobMatch, JobRequirement, SkillGapReport, User
from app.schemas import JobSearchQuery
from app.security import get_current_user

router = APIRouter(prefix="/api/jobs", tags=["Jobs & Matching"])


@router.post("/search")
async def search_and_match_jobs(
    payload: JobSearchQuery,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.execute_autonomous_workflow(
        workflow_type="discover_and_match",
        user_id=current_user.id,
        db=db,
        params={
            "keywords": payload.keywords,
            "location": payload.location,
            "job_type": payload.job_type,
        },
    )


@router.get("/{job_id}/analysis")
async def get_job_analysis(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    job = (await db.execute(select(Job).where(Job.id == job_id))).scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    req = (await db.execute(select(JobRequirement).where(JobRequirement.job_id == job_id))).scalar_one_or_none()
    if not req:
        req = await orchestrator.job_analysis_agent.analyze_job(job, current_user.id, "on-demand-analysis", db)

    match = (
        await db.execute(select(JobMatch).where(JobMatch.user_id == current_user.id, JobMatch.job_id == job_id))
    ).scalar_one_or_none()

    return {
        "job": {
            "id": job.id,
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "job_type": job.job_type,
            "salary_range": job.salary_range,
            "description": job.description,
            "apply_url": job.apply_url,
            "is_demo": job.is_demo,
        },
        "analysis": {
            "required_skills": req.required_skills,
            "preferred_skills": req.preferred_skills,
            "tools_frameworks": req.tools_frameworks,
            "keywords": req.keywords,
            "responsibilities": req.responsibilities,
            "simplified_summary": req.simplified_summary,
        },
        "match": {
            "compatibility_score": match.compatibility_score if match else 0,
            "skills_score": match.skills_score if match else 0,
            "education_score": match.education_score if match else 0,
            "experience_score": match.experience_score if match else 0,
            "location_score": match.location_score if match else 0,
            "matching_skills": match.matching_skills if match else [],
            "partial_skills": match.partial_skills if match else [],
            "missing_skills": match.missing_skills if match else [],
            "explanation": match.explanation if match else "",
        },
    }


@router.get("/skill-gaps/latest")
async def get_latest_skill_gaps(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    report = (
        await db.execute(
            select(SkillGapReport)
            .where(SkillGapReport.user_id == current_user.id)
            .order_by(SkillGapReport.created_at.desc())
        )
    ).scalars().first()
    if not report:
        return {"report": None}
    return {
        "report": {
            "target_role": report.target_role,
            "possessed_skills": report.possessed_skills,
            "improving_skills": report.improving_skills,
            "missing_skills": report.missing_skills,
            "roadmap_steps": report.roadmap_steps,
        }
    }
