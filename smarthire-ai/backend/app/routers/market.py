"""Job Market Intelligence Radar router."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import orchestrator
from app.database import get_db
from app.models import MarketSnapshot, User
from app.security import get_current_user

router = APIRouter(prefix="/api/market", tags=["Market Intelligence Radar"])


@router.get("/radar")
async def get_market_radar(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.market_intel_agent.analyze_market(user_id=current_user.id, db=db)


@router.get("/history")
async def get_market_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(MarketSnapshot)
            .where(MarketSnapshot.user_id == current_user.id)
            .order_by(MarketSnapshot.created_at.desc())
            .limit(10)
        )
    ).scalars().all()
    return {
        "snapshots": [
            {
                "id": s.id,
                "jobs_analyzed": s.jobs_analyzed,
                "top_skills": s.top_skills,
                "created_at": s.created_at.isoformat(),
            }
            for s in rows
        ]
    }
