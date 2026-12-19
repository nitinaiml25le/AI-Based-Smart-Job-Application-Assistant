import time
from typing import Any, Dict, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.base import BaseAgent
from app.models import JobMatch, SkillGapReport
from app.services.matching_service import compute_transparent_match


class AISkillMatchingAgent(BaseAgent):
    name = "AISkillMatchingAgent"

    async def run(self, context: Dict[str, Any], db: AsyncSession) -> Dict[str, Any]:
        t0 = time.perf_counter()
        user_id = context["user_id"]
        workflow_id = context["workflow_id"]
        profile = context.get("profile", {})
        analyzed_jobs = context.get("analyzed_jobs", [])

        ranked_results: List[Dict[str, Any]] = []

        for job, req in analyzed_jobs:
            match_data = compute_transparent_match(
                student_skills=profile.get("skills", []),
                preferred_locations=profile.get("preferred_locations", []),
                experience_level=profile.get("experience_level", "Fresher"),
                degree=profile.get("degree", ""),
                required_skills=req.required_skills or [],
                preferred_skills=req.preferred_skills or [],
                job_location=job.location,
                job_type=job.job_type,
            )

            existing_res = await db.execute(
                select(JobMatch).where(JobMatch.user_id == user_id, JobMatch.job_id == job.id)
            )
            jm = existing_res.scalar_one_or_none()
            if not jm:
                jm = JobMatch(user_id=user_id, job_id=job.id)
                db.add(jm)

            for k, v in match_data.items():
                setattr(jm, k, v)

            ranked_results.append({
                "job_id": job.id,
                "title": job.title,
                "company": job.company,
                "location": job.location,
                "job_type": job.job_type,
                "salary_range": job.salary_range,
                "apply_url": job.apply_url,
                "is_demo": job.is_demo,
                "simplified_summary": req.simplified_summary,
                **match_data,
            })

        ranked_results.sort(key=lambda x: x["compatibility_score"], reverse=True)

        if ranked_results:
            top = ranked_results[0]
            missing = top["missing_skills"]
            roadmap = [
                {
                    "skill": sk,
                    "priority": "High" if idx < 2 else "Medium",
                    "action": f"Complete core documentation, build 1 mini-project using {sk}, and add measurable metrics to resume.",
                }
                for idx, sk in enumerate(missing[:5])
            ]
            gap_report = SkillGapReport(
                user_id=user_id,
                job_id=top["job_id"],
                target_role=top["title"],
                possessed_skills=top["matching_skills"],
                improving_skills=top["partial_skills"],
                missing_skills=missing,
                roadmap_steps=roadmap,
            )
            db.add(gap_report)

        await db.commit()

        await self.log_execution(
            db, user_id, workflow_id,
            "Compute transparent compatibility scores & skill gaps",
            "SUCCESS",
            t0,
            f"Evaluated {len(analyzed_jobs)} jobs",
            f"Top match: {ranked_results[0]['title']} ({ranked_results[0]['compatibility_score']}%)" if ranked_results else "No jobs",
        )
        return {"ranked_matches": ranked_results}
