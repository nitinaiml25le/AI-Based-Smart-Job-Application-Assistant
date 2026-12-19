from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import orchestrator
from app.config import settings
from app.database import get_db
from app.models import (
    AIAgentExecutionLog,
    Application,
    CareerSimulation,
    CareerTwinSnapshot,
    InterviewResponse,
    Job,
    JobMatch,
    JobTrustReport,
    LearningSprint,
    LearningSprintTask,
    MarketSnapshot,
    Opportunity,
    Resume,
    Skill,
    SkillAssessmentSession,
    SkillEvidence,
    StudentProfile,
    User,
)
from app.schemas import AutonomousWorkflowRequest, ChatRequest
from app.security import get_current_user
from app.services.ai_service import ai_service
from app.services.matching_service import compute_placement_readiness

router = APIRouter(prefix="/api/agents", tags=["Multi-Agent Orchestrator"])


@router.get("/dashboard-summary")
async def dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    total_jobs = (await db.execute(select(func.count(Job.id)))).scalar() or 0
    matched_jobs = (
        await db.execute(select(func.count(JobMatch.id)).where(JobMatch.user_id == current_user.id))
    ).scalar() or 0
    apps = (await db.execute(select(Application).where(Application.user_id == current_user.id))).scalars().all()
    submitted_count = sum(1 for a in apps if a.status != "Saved")
    interview_count = sum(1 for a in apps if a.status == "Interview")

    avg_compat = (
        await db.execute(select(func.avg(JobMatch.compatibility_score)).where(JobMatch.user_id == current_user.id))
    ).scalar() or 0.0
    avg_int = (
        await db.execute(select(func.avg(InterviewResponse.score)).where(InterviewResponse.user_id == current_user.id))
    ).scalar() or 0.0

    prof = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))).scalar_one_or_none()
    skills = (await db.execute(select(Skill).where(Skill.user_id == current_user.id))).scalars().all()
    latest_resume = (
        await db.execute(select(Resume).where(Resume.user_id == current_user.id).order_by(Resume.created_at.desc()))
    ).scalars().first()

    readiness = compute_placement_readiness(
        skill_count=len(skills),
        has_resume=latest_resume is not None,
        ats_score=latest_resume.ats_score if latest_resume else 0.0,
        project_count=len(prof.projects) if prof and prof.projects else 0,
        cert_count=len(prof.certifications) if prof and prof.certifications else 0,
        avg_interview_score=float(avg_int),
        avg_job_compatibility=float(avg_compat),
    )

    logs = (
        await db.execute(
            select(AIAgentExecutionLog)
            .where(AIAgentExecutionLog.user_id == current_user.id)
            .order_by(AIAgentExecutionLog.created_at.desc())
            .limit(12)
        )
    ).scalars().all()

    # Next-gen career intelligence metrics (strictly from stored records)
    evidences = (await db.execute(select(SkillEvidence).where(SkillEvidence.user_id == current_user.id))).scalars().all()
    claimed_cnt = sum(1 for e in evidences if e.verification_status == "claimed")
    documented_cnt = sum(1 for e in evidences if e.verification_status == "documented")
    tested_cnt = sum(1 for e in evidences if e.verification_status == "tested")
    verified_cnt = sum(1 for e in evidences if e.verification_status == "verified")
    total_ev = max(len(evidences), 1)
    verified_skill_score = round((verified_cnt * 1.0 + tested_cnt * 0.7 + documented_cnt * 0.4) / total_ev * 100.0, 1) if evidences else 0.0

    trust_reports = (
        await db.execute(select(JobTrustReport).where(JobTrustReport.user_id == current_user.id).order_by(JobTrustReport.created_at.desc()).limit(10))
    ).scalars().all()
    trust_alerts = [
        {"id": t.id, "title": t.title, "company": t.company, "risk_level": t.risk_level, "trust_score": t.trust_score}
        for t in trust_reports if t.risk_level in {"Moderate", "Elevated"}
    ]

    latest_sim = (
        await db.execute(select(CareerSimulation).where(CareerSimulation.user_id == current_user.id).order_by(CareerSimulation.created_at.desc()))
    ).scalars().first()

    latest_sprint = (
        await db.execute(select(LearningSprint).where(LearningSprint.user_id == current_user.id).order_by(LearningSprint.created_at.desc()))
    ).scalars().first()
    sprint_pct = 0.0
    sprint_done = 0
    sprint_total = 0
    if latest_sprint:
        stasks = (await db.execute(select(LearningSprintTask).where(LearningSprintTask.sprint_id == latest_sprint.id))).scalars().all()
        sprint_total = len(stasks)
        sprint_done = sum(1 for t in stasks if t.is_completed)
        sprint_pct = round(sprint_done / sprint_total * 100.0, 1) if sprint_total else 0.0

    int_responses = (
        await db.execute(select(InterviewResponse).where(InterviewResponse.user_id == current_user.id).order_by(InterviewResponse.created_at.asc()).limit(10))
    ).scalars().all()
    interview_trend = [{"attempt": idx + 1, "score": r.score} for idx, r in enumerate(int_responses)]

    latest_market = (
        await db.execute(select(MarketSnapshot).where(MarketSnapshot.user_id == current_user.id).order_by(MarketSnapshot.created_at.desc()))
    ).scalars().first()

    latest_twin = (
        await db.execute(select(CareerTwinSnapshot).where(CareerTwinSnapshot.user_id == current_user.id).order_by(CareerTwinSnapshot.recorded_at.desc()))
    ).scalars().first()
    arena_sessions = (
        await db.execute(select(SkillAssessmentSession).where(SkillAssessmentSession.user_id == current_user.id))
    ).scalars().all()
    arena_avg = round(sum(a.overall_score for a in arena_sessions) / len(arena_sessions), 1) if arena_sessions else 0.0
    opp_count = (await db.execute(select(func.count(Opportunity.id)))).scalar() or 0

    return {
        "system_status": {
            "ai_mode": "Live Gemini API" if settings.is_ai_live else "Demo Fallback Mode",
            "jobs_mode": "Live Job API" if settings.is_jobs_live else "Demo Dataset Mode",
        },
        "metrics": {
            "total_jobs_discovered": total_jobs,
            "recommended_jobs": matched_jobs,
            "applications_submitted": submitted_count,
            "upcoming_interviews": interview_count,
            "avg_compatibility_score": round(float(avg_compat), 1),
            "skills_count": len(skills),
            "placement_readiness": readiness,
        },
        "intelligence": {
            "verified_skill_score": verified_skill_score,
            "evidence_coverage_pct": round((verified_cnt + tested_cnt + documented_cnt) / total_ev * 100.0, 1) if evidences else 0.0,
            "claimed_vs_verified": {
                "claimed": claimed_cnt,
                "documented": documented_cnt,
                "tested": tested_cnt,
                "verified": verified_cnt,
            },
            "digital_twin": {
                "target_role": latest_twin.target_role if latest_twin else (prof.preferred_roles[0] if prof and prof.preferred_roles else "AI / Machine Learning Engineer"),
                "readiness_score": latest_twin.readiness_score if latest_twin else readiness["total_score"],
                "verified_skill_score": latest_twin.verified_skill_score if latest_twin else verified_skill_score,
                "warnings_count": len(latest_twin.missing_evidence_warnings or []) if latest_twin else (1 if claimed_cnt else 0),
                "recommended_actions": (latest_twin.recommended_actions or [])[:2] if latest_twin else [],
            },
            "competency_arena": {
                "sessions_count": len(arena_sessions),
                "average_score": arena_avg,
            },
            "opportunities_count": opp_count,
            "outcome_conversion_rate": round(
                sum(1 for a in apps if a.status in ("Interview", "Selected")) / max(1, submitted_count) * 100.0, 1
            ) if submitted_count else 0.0,
            "trust_alerts": trust_alerts,
            "trust_reports_count": len(trust_reports),
            "latest_simulation": {
                "scenario_name": latest_sim.scenario_name,
                "target_role": latest_sim.target_role,
                "baseline_role_match": latest_sim.baseline_role_match,
                "simulated_role_match": latest_sim.simulated_role_match,
                "estimated_effort_hours": latest_sim.estimated_effort_hours,
            } if latest_sim else None,
            "learning_sprint": {
                "title": latest_sprint.title,
                "execution_state": getattr(latest_sprint, "execution_state", "active"),
                "progress_percentage": sprint_pct,
                "completed_tasks": sprint_done,
                "total_tasks": sprint_total,
            } if latest_sprint else None,
            "interview_trend": interview_trend,
            "market_top_skills": (latest_market.top_skills or [])[:5] if latest_market else [],
            "market_jobs_analyzed": latest_market.jobs_analyzed if latest_market else total_jobs,
        },
        "recent_agent_logs": [
            {
                "id": l.id,
                "workflow_id": l.workflow_id,
                "agent_name": l.agent_name,
                "action": l.action,
                "status": l.status,
                "latency_ms": l.latency_ms,
                "output_summary": l.output_summary,
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ],
    }


@router.post("/workflow")
async def trigger_workflow(
    payload: AutonomousWorkflowRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await orchestrator.execute_autonomous_workflow(
            workflow_type=payload.workflow_type,
            user_id=current_user.id,
            db=db,
            params={"query": payload.query, "job_id": payload.job_id},
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/chat")
async def career_chatbot(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    prof = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == current_user.id))).scalar_one_or_none()
    skills = [s.name for s in (await db.execute(select(Skill).where(Skill.user_id == current_user.id))).scalars().all()]
    matches = (
        await db.execute(
            select(JobMatch, Job)
            .join(Job, JobMatch.job_id == Job.id)
            .where(JobMatch.user_id == current_user.id)
            .order_by(JobMatch.compatibility_score.desc())
            .limit(3)
        )
    ).all()

    match_ctx = [
        f"{j.title} at {j.company} ({m.compatibility_score}% match, missing: {', '.join(m.missing_skills[:3])})"
        for m, j in matches
    ]

    fallback_reply = (
        f"Based on your profile ({prof.degree if prof else 'Student'}, skills: {', '.join(skills[:6]) or 'Python, SQL'}):\n\n"
        f"1. Top Matched Opportunities: {'; '.join(match_ctx) if match_ctx else 'Run Smart Job Search to discover matched roles.'}\n"
        "2. Immediate Priority: Focus on closing your top missing technical skill gap and practicing 1 mock interview round this week.\n"
        "3. Resume Tip: Highlight measurable project metrics aligned with your target role's required stack."
    )

    system_prompt = (
        "You are SmartHire AI Career Assistant, backed by a multi-agent placement system. "
        "Answer concisely, practically, and truthfully using the student's real context below. "
        "Never claim to have submitted external applications without explicit user confirmation."
    )
    user_prompt = (
        f"Student Name: {current_user.full_name}\n"
        f"Degree/Branch: {prof.degree if prof else ''} {prof.branch if prof else ''}\n"
        f"Current Skills: {skills}\n"
        f"Target Roles: {prof.preferred_roles if prof else []}\n"
        f"Top Job Matches: {match_ctx}\n\n"
        f"Student Question: {payload.message}"
    )

    reply, is_live = await ai_service.generate_text(system_prompt, user_prompt, fallback_reply)
    return {"reply": reply, "is_live_ai": is_live}
