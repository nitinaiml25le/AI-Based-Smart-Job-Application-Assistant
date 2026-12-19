"""Expanded Opportunity Discovery router."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import orchestrator
from app.database import get_db
from app.models import User
from app.security import get_current_user

router = APIRouter(prefix="/api/opportunities", tags=["Expanded Opportunity Discovery"])


@router.get("")
async def list_opportunities(
    category: str = Query("", max_length=60),
    q: str = Query("", max_length=120),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.opportunity_agent.discover(
        user_id=current_user.id,
        category=category,
        query=q,
        db=db,
    )


@router.post("/discover")
async def discover_opportunities(
    category: str = Query("", max_length=60),
    q: str = Query("", max_length=120),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await orchestrator.opportunity_agent.discover(
        user_id=current_user.id,
        category=category,
        query=q,
        db=db,
    )
