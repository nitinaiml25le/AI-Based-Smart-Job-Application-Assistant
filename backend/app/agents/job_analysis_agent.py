import time
from typing import Any, Dict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.base import BaseAgent
from app.models import Job, JobRequirement
from app.services.ai_service import ai_service
from app.services.resume_parser import deterministic_skill_scan


class JobDescriptionAnalysisAgent(BaseAgent):
    name = "JobDescriptionAnalysisAgent"

    async def analyze_job(self, job: Job, user_id: int, workflow_id: str, db: AsyncSession) -> JobRequirement:
        t0 = time.perf_counter()
        existing_res = await db.execute(select(JobRequirement).where(JobRequirement.job_id == job.id))
        existing = existing_res.scalar_one_or_none()
        if existing and existing.required_skills:
            return existing

        scanned = deterministic_skill_scan(job.description) or ["Python", "SQL", "Git"]
        fallback = {
            "required_skills": scanned[:6],
            "preferred_skills": scanned[6:10],
            "tools_frameworks": scanned[:4],
            "keywords": scanned[:8],
            "responsibilities": [
                f"Develop and test software components for {job.title}",
                "Collaborate with engineering mentors and participate in code reviews",
            ],
            "simplified_summary": f"{job.company} is hiring for {job.title} ({job.job_type}) requiring {', '.join(scanned[:4])}.",
        }

        prompt = (
            f"Job Title: {job.title}\nCompany: {job.company}\nDescription:\n{job.description[:3500]}\n\n"
            "Extract JSON with keys: required_skills (list), preferred_skills (list), "
            "tools_frameworks (list), keywords (list), responsibilities (list), simplified_summary (string)."
        )
        parsed, is_live = await ai_service.generate_json(
            "You are Agent 3: Job Description Analysis Agent. Extract structured requirements accurately.",
            prompt,
            fallback,
        )

        if not existing:
            existing = JobRequirement(job_id=job.id)
            db.add(existing)

        existing.required_skills = parsed.get("required_skills") or fallback["required_skills"]
        existing.preferred_skills = parsed.get("preferred_skills") or fallback["preferred_skills"]
        existing.tools_frameworks = parsed.get("tools_frameworks") or fallback["tools_frameworks"]
        existing.keywords = parsed.get("keywords") or fallback["keywords"]
        existing.responsibilities = parsed.get("responsibilities") or fallback["responsibilities"]
        existing.simplified_summary = parsed.get("simplified_summary") or fallback["simplified_summary"]
        await db.commit()

        await self.log_execution(
            db, user_id, workflow_id,
            f"Extract structured requirements for '{job.title}'",
            "SUCCESS" if is_live else "FALLBACK",
            t0,
            f"Job ID {job.id}",
            f"Required: {', '.join(existing.required_skills[:5])}",
        )
        return existing

    async def run(self, context: Dict[str, Any], db: AsyncSession) -> Dict[str, Any]:
        jobs = context.get("jobs", [])
        analyzed = []
        for job in jobs:
            req = await self.analyze_job(job, context["user_id"], context["workflow_id"], db)
            analyzed.append((job, req))
        return {"analyzed_jobs": analyzed}
