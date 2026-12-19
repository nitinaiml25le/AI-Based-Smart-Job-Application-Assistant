import time
from typing import Any, Dict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.agents.base import BaseAgent
from app.models import Application, Notification


class ApplicationManagementAgent(BaseAgent):
    name = "ApplicationManagementAgent"

    async def run(self, context: Dict[str, Any], db: AsyncSession) -> Dict[str, Any]:
        t0 = time.perf_counter()
        user_id = context["user_id"]
        workflow_id = context["workflow_id"]

        res = await db.execute(select(Application).where(Application.user_id == user_id))
        apps = res.scalars().all()
        counts: Dict[str, int] = {}
        for a in apps:
            counts[a.status] = counts.get(a.status, 0) + 1

        if apps:
            note = Notification(
                user_id=user_id,
                title="Application Pipeline Summary",
                message=f"Tracking {len(apps)} applications: {counts}. Keep follow-ups active on Applied roles.",
                category="AI_INSIGHT",
            )
            db.add(note)
            await db.commit()

        await self.log_execution(
            db, user_id, workflow_id,
            "Audit application tracker & generate reminders",
            "SUCCESS",
            t0,
            f"Total applications: {len(apps)}",
            str(counts),
        )
        return {"total_applications": len(apps), "by_status": counts}
