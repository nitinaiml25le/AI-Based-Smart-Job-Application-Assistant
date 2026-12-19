import time
from typing import Any, Dict
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.base import BaseAgent
from app.models import CareerRoadmap, InterviewResponse, JobMatch, Resume, Skill, StudentProfile
from app.services.ai_service import ai_service
from app.services.matching_service import compute_placement_readiness


class CareerAdvisorAgent(BaseAgent):
    name = "CareerAdvisorAgent"

    async def run(self, context: Dict[str, Any], db: AsyncSession) -> Dict[str, Any]:
        t0 = time.perf_counter()
        user_id = context["user_id"]
        workflow_id = context["workflow_id"]

        prof = (await db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))).scalar_one_or_none()
        skills = [s.name for s in (await db.execute(select(Skill).where(Skill.user_id == user_id))).scalars().all()]
        latest_resume = (
            await db.execute(select(Resume).where(Resume.user_id == user_id).order_by(Resume.created_at.desc()))
        ).scalars().first()
        avg_int = (
            await db.execute(select(func.avg(InterviewResponse.score)).where(InterviewResponse.user_id == user_id))
        ).scalar() or 0.0
        avg_match = (
            await db.execute(select(func.avg(JobMatch.compatibility_score)).where(JobMatch.user_id == user_id))
        ).scalar() or 0.0

        readiness = compute_placement_readiness(
            skill_count=len(skills),
            has_resume=latest_resume is not None,
            ats_score=latest_resume.ats_score if latest_resume else 0.0,
            project_count=len(prof.projects) if prof and prof.projects else 0,
            cert_count=len(prof.certifications) if prof and prof.certifications else 0,
            avg_interview_score=float(avg_int),
            avg_job_compatibility=float(avg_match),
        )

        target_role = (prof.preferred_roles[0] if prof and prof.preferred_roles else "Software & AI Engineer")
        fallback = {
            "plan_30_days": [
                "Master core DSA patterns (arrays, hashmaps, trees, dynamic programming) - 2 problems/day.",
                "Refactor top 2 GitHub projects with clean READMEs, architecture diagrams, and live demos.",
                "Upload and optimize resume to reach 80+ ATS compatibility.",
            ],
            "plan_60_days": [
                "Build 1 end-to-end full-stack or AI/ML capstone project solving a real workflow problem.",
                "Complete 6 AI mock interview rounds (4 Technical, 2 HR) and review weak areas.",
                "Apply to 15 high-compatibility internships/fresher roles with tailored resumes.",
            ],
            "plan_90_days": [
                "Contribute to open-source or complete a recognized cloud/AI certification.",
                "Conduct full timed placement simulations and refine system design fundamentals.",
                "Follow up on active applications and prepare company-specific behavioral stories.",
            ],
            "weekly_actions": [
                "Run Smart Job Search for your top target role and save 3 matches above 75%.",
                "Complete 1 Technical Mock Interview session in SmartHire AI.",
                "Close your #1 missing skill gap identified in Skill Gap Analysis.",
            ],
        }

        prompt = (
            f"Target Role: {target_role}, Skills: {skills}, Readiness: {readiness['total_score']}/100. "
            "Generate a 30/60/90-day career roadmap and 3 weekly actions. "
            "Return JSON with keys: plan_30_days (list), plan_60_days (list), plan_90_days (list), weekly_actions (list)."
        )
        parsed, is_live = await ai_service.generate_json(
            "You are Agent 8: Career Advisor Agent. Build concrete 30/60/90-day student placement roadmaps.",
            prompt,
            fallback,
        )

        roadmap = CareerRoadmap(
            user_id=user_id,
            target_role=target_role,
            readiness_score=readiness["total_score"],
            readiness_breakdown=readiness["breakdown"],
            plan_30_days=parsed.get("plan_30_days", fallback["plan_30_days"]),
            plan_60_days=parsed.get("plan_60_days", fallback["plan_60_days"]),
            plan_90_days=parsed.get("plan_90_days", fallback["plan_90_days"]),
            weekly_actions=parsed.get("weekly_actions", fallback["weekly_actions"]),
        )
        db.add(roadmap)
        await db.commit()

        await self.log_execution(
            db, user_id, workflow_id,
            "Compute placement readiness & 30/60/90-day roadmap",
            "SUCCESS" if is_live else "FALLBACK",
            t0,
            f"Target: {target_role}",
            f"Readiness Score: {readiness['total_score']}/100",
        )
        return {
            "target_role": target_role,
            "readiness": readiness,
            "plan_30_days": roadmap.plan_30_days,
            "plan_60_days": roadmap.plan_60_days,
            "plan_90_days": roadmap.plan_90_days,
            "weekly_actions": roadmap.weekly_actions,
        }
