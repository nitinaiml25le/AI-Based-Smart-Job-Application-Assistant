import time
from typing import Any, Dict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.base import BaseAgent
from app.models import Skill, StudentProfile
from app.services.ai_service import ai_service


class CareerProfileAgent(BaseAgent):
    name = "CareerProfileAgent"

    async def run(self, context: Dict[str, Any], db: AsyncSession) -> Dict[str, Any]:
        t0 = time.perf_counter()
        user_id = context["user_id"]
        workflow_id = context["workflow_id"]

        prof_res = await db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))
        profile = prof_res.scalar_one_or_none()
        skill_res = await db.execute(select(Skill).where(Skill.user_id == user_id))
        skills = [s.name for s in skill_res.scalars().all()]

        all_skills = list(dict.fromkeys(skills + (profile.programming_languages if profile else [])))
        roles = (profile.preferred_roles if profile else []) or ["Software Engineer", "AI/ML Intern"]
        locations = (profile.preferred_locations if profile else []) or ["Bengaluru", "Remote"]

        fallback = {
            "summary": f"{profile.degree if profile else 'Engineering'} student skilled in {', '.join(all_skills[:6]) or 'Python, SQL'}.",
            "recommended_paths": roles[:3],
            "extracted_skills": all_skills,
        }

        prompt = (
            f"Analyze student profile: Degree={profile.degree if profile else ''}, "
            f"Branch={profile.branch if profile else ''}, Skills={all_skills}, "
            f"Projects={profile.projects if profile else []}, Interests={profile.career_interests if profile else []}. "
            "Return JSON with keys: summary (string), recommended_paths (list of 3 strings), extracted_skills (list)."
        )
        data, is_live = await ai_service.generate_json(
            "You are Agent 1: Career Profile Agent. Build a structured career profile without inventing facts.",
            prompt,
            fallback,
        )

        if profile:
            profile.ai_career_summary = data.get("summary", fallback["summary"])
            await db.commit()

        structured_profile = {
            "degree": profile.degree if profile else "",
            "branch": profile.branch if profile else "",
            "skills": all_skills,
            "preferred_roles": roles,
            "preferred_locations": locations,
            "experience_level": profile.experience_level if profile else "Fresher",
            "summary": data.get("summary", fallback["summary"]),
            "recommended_paths": data.get("recommended_paths", roles),
        }

        await self.log_execution(
            db, user_id, workflow_id,
            "Analyze & structure student career profile",
            "SUCCESS" if is_live else "FALLBACK",
            t0,
            f"Skills count: {len(all_skills)}",
            structured_profile["summary"],
        )
        return structured_profile
