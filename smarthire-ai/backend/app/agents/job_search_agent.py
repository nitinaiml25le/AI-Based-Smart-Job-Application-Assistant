import time
from typing import Any, Dict, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.base import BaseAgent
from app.models import Job
from app.services.job_providers import job_provider


class IntelligentJobSearchAgent(BaseAgent):
    name = "IntelligentJobSearchAgent"

    async def run(self, context: Dict[str, Any], db: AsyncSession) -> Dict[str, Any]:
        t0 = time.perf_counter()
        user_id = context["user_id"]
        workflow_id = context["workflow_id"]
        profile = context.get("profile", {})

        keywords = context.get("keywords") or (profile.get("preferred_roles") or ["Software Engineer"])[0]
        location = context.get("location", "")
        job_type = context.get("job_type", "")

        raw_jobs, provider_label = await job_provider.search(keywords, location, job_type)
        saved_jobs: List[Job] = []

        for item in raw_jobs:
            res = await db.execute(select(Job).where(Job.external_id == item["external_id"]))
            existing = res.scalar_one_or_none()
            if not existing:
                existing = Job(**item)
                db.add(existing)
                await db.flush()
            saved_jobs.append(existing)

        await db.commit()

        await self.log_execution(
            db, user_id, workflow_id,
            f"Search & deduplicate jobs via {provider_label}",
            "SUCCESS",
            t0,
            f"keywords='{keywords}', location='{location}', type='{job_type}'",
            f"Retrieved & persisted {len(saved_jobs)} unique jobs",
        )
        return {"jobs": saved_jobs, "provider": provider_label}
