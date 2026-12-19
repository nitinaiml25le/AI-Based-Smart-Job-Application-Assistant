import time
from typing import Any, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import AIAgentExecutionLog


class BaseAgent:
    name: str = "BaseAgent"

    async def log_execution(
        self,
        db: AsyncSession,
        user_id: int,
        workflow_id: str,
        action: str,
        status: str,
        start_time: float,
        input_summary: str,
        output_summary: str,
    ) -> None:
        latency_ms = int((time.perf_counter() - start_time) * 1000)
        entry = AIAgentExecutionLog(
            user_id=user_id,
            workflow_id=workflow_id,
            agent_name=self.name,
            action=action,
            status=status,
            latency_ms=latency_ms,
            input_summary=input_summary[:500],
            output_summary=output_summary[:500],
        )
        db.add(entry)
        await db.commit()

    async def run(self, context: Dict[str, Any], db: AsyncSession) -> Dict[str, Any]:
        raise NotImplementedError
